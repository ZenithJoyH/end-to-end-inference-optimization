# 参考文档 vs 当前 vLLM 0.32 栈 差距分析（refdoc-gap-analysis-01）

- 生成时间：2026-11-23 19:45（Asia/Shanghai）
- 参考文档：`/Users/baai/Downloads/Qwen3.8 Flash Next 优化文档.md`（412 行，vLLM **0.24.0** + MACA 3.8.1.3 + torch 2.10 栈，最终 1K/4K/16K/64K 输出 1491.53 / 1144.36 / 579.09 / 153.18 tok/s）
- 本栈：vLLM **0.32.0**（`/opt/vllm`，HEAD `5df63a72` clean）+ vllm-plugin-FL（`154bded` + metax patches）+ FlagGems 5.5.0.dev0 / FlagGems-vllm 0.3.0.dev1 / FlagTree(triton) 3.6 / MACA 3.9.0.31 / torch 2.10.0+metax3.9.0.8 / mcoplib 0.4.14 / flash_attn 2.6.3 / flashinfer 0.2.6+metax
- 当前服务（容器 `qwen3.8-flash-opt-20261123`，端口 18080，来自 `ps` 与 `logs/server-op001-round3-final.log`）：
  TP8 / max-model-len 65536 / max-num-seqs 32 / MBT 2048 / `--kv-cache-memory-bytes 10737418240` / `--mamba-cache-mode align`（日志：禁用 prefix caching 时实际生效 `none`）/ `--no-enable-prefix-caching` / `cudagraph_mode=FULL_DECODE_ONLY` / `compilation mode=0` / **未开 async-scheduling** / QSA prefill `VLLM_FL_QSA_SPLITK_PREFILL_BN=16`（op-001 现状）。
- 方法：只读静态核查（容器内 `grep/sed` + 现场日志），未起 GPU 进程、未改任何文件。凡未能直接核实的一律标 **unknown** 并写清"需要什么才能确认"。

---

## 0. 一句话结论

参考文档的 7 组优化点中，**有 4 组（③②的一部分、④的哈希与 UVA 主干、⑤的 GDN/HC/QSA-prepare 融合）在 vLLM 0.32 上游已经以"更彻底的不同实现"存在**，我们不需要迁移，只需要**确认真跑在该路径上**；
真正的差距集中在 4 处：**(a) 采样尾部 `probs/noise→argmax` 未融合**、**(b) MoE 输出缓冲 alias / 清零类回拷**、**(c) QSA 主 attention 仍是自研 Triton 稀疏 kernel、没有接厂商 paged attention（§6.2 小页表）**、**(d) 纯配置项（async-scheduling / MBT / max-num-seqs）没跟上文档终态**。其中 (d) 是零风险高收益，文档里"同源码同步→异步"一项就值 +42% 吞吐。

---

## 1. 逐项差距表

列说明：「是否具备」取值 = 已具备（且语义等价）/ 部分具备 / 不具备 / N/A（该问题在本栈不存在）。"预期收益"一列**只抄文档数字**，不臆造；所有引用的文件行号均为本次在容器内 `sed -n`/`grep -n` 实测。

### ① 大词表采样（文档 §2）

| 优化点 | 文档效果 | 当前 0.32 栈是否已具备 | 证据（文件:行号/函数/配置/日志） | 与文档的差异 | 迁移成本 | 是否改数值 | 预期收益（文档数字） |
|---|---|---|---|---|---|---|---|
| ①-1 完整 radix 排序调参（int32 直方图、位数/bin/launch） | B64 完整排序 30.859→9.757 ms（3.16×）；TopK20/TopP 过滤 35.615→14.520 ms（2.45×） | **N/A**（本栈没有 radix 排序路径可调） | `vllm/v1/sample/ops/topk_topp_sampler.py:460-470` `apply_top_k_top_p()`：`HAS_TRITON` 时直接走 `apply_top_k_top_p_triton`；torch 排序实现 `apply_top_k_top_p_pytorch:473-515` 仅在无 Triton 时兜底。容器内 FlagGems-vllm 亦无 radix sort 采样实现（`src/flaggems_vllm/ops` 只有 `topk_softmax/topk_sigmoid/grouped_topk/persistent_topk` 等 MoE 类） | 文档优化的是 0.24 里"整行排序"的 C++ kernel；0.32 已换成 Triton 单 kernel 阈值搜索，**没有排序这一步**，所以这一项无对应物 | — | 否 | （不适用） |
| ①-2 保持浮点位序的整数排序 + 融合 mask/稀疏回写 | 完整过滤 14.773→4.428 ms（3.33×，eager） | **N/A**（同上，无整数排序） | 同 ①-1 | 同上 | — | 否 | （不适用） |
| ①-3 分块 Top20 选择 + **阈值并列重建**（61×4096 块 → 1220 候选 → 全局 20；再扫原 logits 重建"负无穷前缀＋有序尾部"） | B64 完整过滤 Graph 4.249→1.072 ms（3.96×） | **部分具备**：有"分块/分段 + 阈值收敛 + 离群值压缩"的单 kernel 选择，但**没有**并列重建 / 有序尾部语义 | `vllm/v1/sample/ops/topk_topp_triton.py:107` `_topk_topp_kernel`（`BLOCK_SIZE=8192, BLOCK_SIZE_TRUNC=4096`，见 `:934-939`）、`_update_min_larger_stats:84`（min-larger 统计 + 二分/pivot 收敛）、`apply_top_k_top_p_triton:1613-1624` docstring 明说 "Top-k is applied first (by logit value), then top-p is applied **to the remaining k values**" | **语义差异（关键）**：doc 是"全词表 softmax+cumsum 上做 top-p，top-k 只是把尾部置 -inf"，所以我们复现的是"top-p 在全词表分布上"；0.32 是"先 top-k 截断再在 k 个值内做 top-p"。k=20 且 top_p=0.95 时两者结果高度重合（截断尾部概率质量 <5%），但**临界样例不等价**。若要 1:1 对齐文档数值口径，只能自己写 kernel | **大**（要重写采样过滤 kernel，且在 FlagGems-vllm 里做） | **是**（尾部 token 选择口径） | 4.249→1.072 ms（B64/Graph）——我们 B≤32 且 sampler 仅 718 µs/step，收益上限远小于此 |
| ①-4 抽样尾段：融合 ratio 除法与 argmax（避免整张 `probs/noise` 写回再读） | 过滤+softmax+RNG+抽样 4.901→1.456 ms（3.36×，B64 eager）；B1 持平，B8 2.49×，B32 3.97× | **不具备** | `topk_topp_sampler.py:539-552`：`empty_exponential_noise_like()` → `q.exponential_()`（`:565-577`）→ `sample_with_exponential_noise()` 里 `scores = probs.div_(q)` 然后 `scores.argmax(-1)`：**三趟独立的 [B,248320] 全尺寸读写**。融合版本仅在 CPU 路径存在（`:351 torch.ops._C.fused_gumbel_argmax`，`forward_cpu` 专用；`:453-457 compiled_random_sample` 也是 div+argmax 两步） | 与文档 §2.3 描述的原链路**逐字一致**（`scores = probs / noise; token = argmax(scores)`），即这一项在 0.32 上游仍未做 → 是**真实可迁移收益** | **中**（FlagGems-vllm 增一个 `reduce_ratio_by_block` + 归并的两段 Triton kernel；保留概率归一化与累加顺序以满足文档 §2.3 结尾的 FP32 临界样例约束） | **否**（可做成与 `div`+`argmax` 位序一致：按块内 max 归并，最后单块 argmax 取 tie-break 与原实现相同的下标） | 4.901→1.456 ms（B64，3.36×）；我们实测 sampler 718 µs/step（step 45.1 ms）→ 即便拿到文档的 3× 也只有 ~0.5 ms/step（≈1.1%） |

### ② 减少 CPU 派活（文档 §3.1–3.2）

| 优化点 | 文档效果 | 当前 0.32 栈是否已具备 | 证据 | 与文档的差异 | 迁移成本 | 是否改数值 | 预期收益（文档数字） |
|---|---|---|---|---|---|---|---|
| ②-1 logger：在入口处关闭重复的算子 debug 记录（避免 LogRecord 构造后才做"每位置一次"过滤） | 与 ②-2 合并：固定 1K 输出 247.45→307.13 tok/s | **已具备** | 0.32 已有入口级去重 API：`topk_topp_sampler.py:300` 使用 `logger.debug_once(...)`（而非 `logger.debug` + 事后过滤）；`vllm/logger.py` 提供 `debug_once/warning_once/info_once`，默认按"首次"短路，不做 LogRecord 构造 | 文档改的是 0.24 的自定义 logger；0.32 已是入口短路 | **小**（纯配置：用 `init_logger` 等级/`VLLM_LOGGING_LEVEL`，或确认无 hot-path `logger.debug`） | 否 | 与 ②-2 合计 +59.68 tok/s（1K 输出） |
| ②-2 MetaX `index_select` 的**无效生成器断言**（`assert ((i >= 0 and i < inp.size(dim)) for i in index)`，判的是 generator，仍会建最外层迭代器触发 unbind） | 索引长度 2048 的单算子 CPU 提交中位数 1.775→0.031 ms | **N/A（该 bug 在本栈不存在）** | 容器内 torch 2.10.0+metax3.9.0.8 的 `torch/nn/functional.py` **已无** `index_select`（`grep "def index_select"` 无命中、`hasattr(torch.nn.functional,'index_select')` 为 False）→ 那个 Python 层封装连入口都没了，断言不可能被走到 | QSA 请求位置映射确实仍用 `index_select`，但走的是 aten 直通：`vllm/models/qwen4_exp/common/qsa_cache.py:70-73`（`arange - query_start_loc.index_select(0, requests)` 等）、`:144`、`:499` | **小**（若要进一步压 CPU，可把这些小 ATen 换成已有的 Triton 元数据 kernel `_build_qsa_metadata_kernel`，但那属于 ③-2 已覆盖范围） | 否 | 文档：1.775→0.031 ms/次 |
| ②-3 GDN 公共元数据复用（36 组只完整构造一次，其余只更新 block table） | 每步 36 次完整构造 → 1 次 + 35 次组地址更新 | **部分具备** | `vllm/v1/attention/backends/gdn_attn.py:76-77`（metadata 里预置 `chunk_indices/chunk_offsets`）、`:244-253`（用 `prepare_chunk_indices(prefill_query_start_loc_cpu, FLA_CHUNK_SIZE)`，**CPU 侧算，注释明写避免 `prepare_chunk_indices` 内 GPU→CPU 同步**）、`:499`、`:610`（每层从同一 metadata 取）；`vllm/model_executor/layers/mamba/gdn/qwen_gdn_linear_attn.py:1613-1614` 直接透传 | 0.32 的做法是"一次算进 metadata，36 层共享"，比文档的"1 次构造 + 35 次 update_block_table"更省；但**每层各自的 block table/state 地址仍逐层拼装**（未做 group 级共享结构），是否等价"公共信息只构建一次"——**unknown**，需要 `nsys`/`torch.profiler` 里数 `_build_gdn*` 或 `GDNAttentionMetadata` 构造次数（容器内未起 profiling，未验证） | 小（若确认有重复构造，属 plugin 层改动） | 否 | 文档未单独给这一项数字 |
| ②-4 QSA 元数据融合（几十个小 ATen → 1 个融合实现） | CPU 调用约 136 ms → 8–10 ms | **已具备** | `vllm/models/qwen4_exp/common/qsa_cache.py:197-207` `@triton.jit(...) _build_qsa_metadata_kernel`；`:389` `build_qsa_metadata_triton()`（Triton 主路径）；`:467` `_build_qsa_metadata_torch()` 仅兜底 | 0.32 上游即是单 kernel 融合（含 circular/compressed slot mapping `:108/:161`）。我们**已在这条路径上**，无需迁移 | — | 否 | 136 ms → 8–10 ms（文档口径，我们未测） |
| ②-5 QSA 选中 block → token 索引导出融合 | 单次 CPU 调用 5–6.5 ms → 0.064 ms | **已具备** | `vllm/models/qwen4_exp/nvidia/ops/qsa_indexer.py:222` `_expand_qsa_indices_kernel`（Triton，一次展开 512 个 4-token 微块 + 尾块，`:239-275`：`complete_blocks*COMPRESS_RATIO`、`expanded = block*COMPRESS_RATIO + offset`、尾块 `tail_start+tail_offset`、最后一列写 valid 计数）；导出入口 `:385-393` | 已融合；**但**op-002 的坑就出在这里：展开顺序是 **top-k 打分排名**而非 token 升序（见第 3 节），这是"融合"的副作用，文档 0.24 版本没有这个语义 | — | 是（见 ③-2 风险） | 5–6.5 ms → 0.064 ms |
| ②-6 状态 mask 清零（GPU 按 mask 直接写 0，不先生成动态行号） | 准备路径组合 307.13→637.42 tok/s、TPOT 197.08→93.33 ms（组合效果） | **unknown** | GDN/state 清零：`gdn_attn.py` 内 `grep "zero_()|masked_fill|reset"` **无命中**；`qwen_gdn_linear_attn.py:1327` 只有 `core_attn_out.zero_()`（输出缓冲清零，不是状态 mask 清零）；metax `patches/chunk_delta_h.py:96-155` 是 `tl.zeros` 累加 + `tl.store(..., mask=m_h*)`（写回按 mask，但**没有** `reset_flags` 语义） | 文档的 `reset = tl.load(reset_flags+request); tl.store(state+offsets, 0.0, mask=valid&reset)` 在本栈没有对应代码；是否被别的机制替代（如完整写覆盖 + mamba_cache_mode 对齐重算）**需确认**：要 `grep -rn "reset" /opt/vllm/vllm/model_executor/layers/mamba/` 全量 + 跑一次 prefill profile 看是否有 `aten::index`/`masked_fill` 出现在 state 路径 | 小~中 | 否 | 无独立数字 |

### ③ PLE / n-gram 查表（文档 §4）

| 优化点 | 文档效果 | 当前 0.32 栈是否已具备 | 证据 | 与文档的差异 | 迁移成本 | 是否改数值 | 预期收益（文档数字） |
|---|---|---|---|---|---|---|---|
| ③-1 CPU 哈希批量化（一次确定 packed token 归属，批量算 16 个 head 哈希） | 64 路 decode CPU 哈希 6.780→0.143 ms；含 1988 prefill token 的 2048-token 步 6.780→0.391 ms | **已具备，且实现更彻底（全 GPU）** | `vllm/models/qwen4_exp/common/ops/ple.py:26` `@triton.jit _ple_ngram_ids_kernel`：单 kernel 内做 ①请求归属（`binary_search_iters` 二分 `qsl`，`:59-70`）②前 2 个 token 的 `xor` 哈希（`shift in static_range(1, NGRAM_CONTEXT_LEN+1)`，`:88-110`）③EOS 截断（`crossed = crossed | (candidate==eos)`，`:112`）④`%sizes + offsets` 映射到表行号（`:117-122`）⑤写 `[M,16]`；doc 里"CPU 批量算 int64 乘/异或/取模"整段被搬进 kernel | 文档只把"逐请求循环"改成"CPU 批量化"；0.32 直接做到了 GPU 上，CPU 完全不参与。**我们不需要迁移**，需要的是确认它没被 fallback 掉（日志里无相关 warning 即可） | — | 否 | 6.780→0.143 ms（我们连 CPU 那一段都没有） |
| ③-2 GPU 保存历史 token（避免 async 下 CPU 历史里是 `-1` 占位） | 同步 661.62 → 异步 939.81 tok/s（+42.05%），TPOT 89.46→60.90 ms；GPU 事件集 44.62→44.49 ms，事件间空隙 33.15→8.16 ms | **已具备** | 同一 kernel 的 `ctx_ptr`（`ngram_context`）就是 GPU 上的历史缓冲：`:96-108` 跨 chunk 边界时从 `ctx_ptr + req*NGRAM_CONTEXT_LEN + ctx_col` 读旧后缀，chunk 内从本步 `input_ids_ptr` 读；PLE 侧还有 `supports_prefetch`（`common/ngram_embedding.py:414`）与 `_prefetch_stream`（`:447`）、`start_prefetch/finalize_prefetch`（`:158-164`） | 0.32 的 `ngram_context` 由 runner 维护在 GPU（`input_ids` 也是 GPU 张量），与文档"previous/following 双缓冲"等价但**没有双缓冲轮换**：需要确认 batch 行换位（`prior_row`）时是否会读错行 → 见 `common/ngram_embedding.py:114-144`（`_get_dp_gather_slot/_gather_dp_ids`）。**unknown**：async scheduling 下该路径是否被验证过（我们从未开 async） | 小（配置 + 一次正确性验证） | 否 | **+42.05% 吞吐**（661.62→939.81） |
| ③-3 UVA：95.37 GiB N-gram 表驻留 CPU 共享内存，`mcHostRegister`+`mcHostGetDevicePointer` 建设备视图，GPU 哈希后直接读行 | 64 token：0.958→0.229 ms；2048 token：3.623→0.393 ms（分片 all-gather） | **部分具备（UVA 已开，但共享/分片策略不是文档那套）** | 运行时日志 `logs/server-op001-round3-final.log:32` `Resolved Engram configuration: EngramConfig(cpu_offload=True, embedding_across_dp=False, dp_shared_memory=False, use_thp=False)`；`:330` `Initialized PLE embedding ... weight_dtype=torch.bfloat16, **weight_device=cpu, pinned=True**` → 已实例化 `Qwen4ExpPLEPinnedHostEmbedding`（`common/ngram_embedding.py:411-444`，`_uva_weight = get_accelerator_view_from_cpu_tensor(self.weight)`，走 `vllm/utils/torch_utils.py:920-944` → `torch.ops._C.get_cuda_view_from_cpu_tensor`）；查表 kernel `:377 _lookup_ple_embedding_from_pinned_kernel`（"Copy TP-owned PLE rows as raw bytes from a CUDA view of pinned host memory"）；prefetch 分支 `:530-570` | **两处实质差异**：(1) `dp_shared_memory=False` → 8 个 rank **各自持有一份**表（文档是"CPU 大表只加载一份，rank0 注册整表，其他 rank 注册各自 head 范围"）；(2) 我们没有"按 M 选 broadcast / all-gather"的分发策略，而是 TP 分片 + `reduce_scatter/all_gather`（`:220-224` `use_reduce_scatter = use_sequence_parallel and etp_world==tp_world`）。另外 MACA 的 `mcHostRegister/mcHostGetDevicePointer` 本身可用（torch pinned + UVA 已跑通，日志可证），所以**能力不是问题，策略才是** | 中（要 `dp_shared_memory=True` + 每 rank 只注册 head 范围 + 新增按 M 分流逻辑，属于改上游/config） | 否 | 2048 token 步 3.623→0.393 ms；与 HC 小链联合接入 939.81→1124.61 tok/s、TTFT 7.14→5.14 s、TPOT 60.90→51.69 ms |
| ③-4 按本步 M 选择 "rank0 集中查表+broadcast" / "8 rank 按 head 分片+all-gather" | M≤512 集中更优；M>512 分片更优（1024/2048 两行分片胜） | **不具备** | 同 ③-3：只有单一 TP 分片路径，没有 M 阈值分流点（`grep "512" common/ngram_embedding.py` 无阈值逻辑；`_get_dp_gather_slot` 只按 dp 语义分配 slot） | 需要专门的 dispatch 分支 + 两份 collective 实现 | 大 | 否 | 表见文档 §4.3（64:0.229 / 1024:0.364 / 2048:0.393） |

### ④ 跨层/框架-算子重复工作（文档 §5）

| 优化点 | 文档效果 | 当前 0.32 栈是否已具备 | 证据 | 与文档的差异 | 迁移成本 | 是否改数值 | 预期收益（文档数字） |
|---|---|---|---|---|---|---|---|
| ④-1 GDN→WY 元数据透传，去掉隐藏设备同步（+ chunk 长度分档由 CPU 边界算） | 完整 GDN 链路 1.417→0.771 ms；主机提交段 0.966→0.215 ms；4K 整模 GDN 主机范围 258.87→88.98 ms/步 | **已具备（透传）+ 缺调参分档** | `qwen_gdn_linear_attn.py:321-322/354-355/385-386/400-401/429-430` 全线接受 `chunk_indices/chunk_offsets`；`:1215-1241` 只在 cutedsl 分支才 `prepare_metadata_cutedsl` 现算，`:1613-1614` 正常路径直接用 `attn_metadata.chunk_indices`；`gdn_attn.py:244-253` 在 CPU 用 `prefill_query_start_loc_cpu` 算 `prepare_chunk_indices`（注释：避免 GPU→CPU 同步）；metax `patches/gdn_linear_attn.py:16-40` 只桥接 `MacaChunkGatedDeltaRule.forward_native`，不改语义 | 文档还有第二半："chunk 长度分布的分档由 CPU 请求边界计算（`skew_bucket`）再传入 GDN/fwd_h" —— 本栈 **没有** `chunk_skew_bucket` 形参（`grep chunk_skew` 全仓无命中），MetaX 的调参分档如果仍读 GPU 上的 max/sum 统计，那段慢 H2D 依旧存在 | 小~中（需 FGV/plugin 侧加参数，参考文档 FGV #1056） | 否 | 1.417→0.771 ms（组件）；**unknown** 我们是否有同款慢 H2D |
| ④-2 MoE 输出缓冲 alias（激活走 `silu_and_mul_out`，专家输出直接写 `final_output`，finalize 复用） | 每层回拷 2→0；M8192/top10/TP8 中间维 80 时，48 层每卡每步省 ~600 MiB 激活拷贝 + 1920 MiB 输出拷贝 | **不具备（MetaX 路径）** | 0.32 上游有输出缓冲概念：`vllm/model_executor/layers/fused_moe/moe_output.py:43 finalized_output`、`:148 shared_output`、`modular_kernel.py:129 output: torch.Tensor|None`、`topk_weight_and_reduce.py:31/53/88/136 output`；但**没有** `silu_and_mul_out`（`grep silu_and_mul_out` 全仓 0 命中，只有 `silu_and_mul_per_block_quant` 等）。MetaX 实际走 plugin 的 inplace Triton 路径：`metax/impl/fused_moe.py:22 invoke_fused_moe_triton_kernel_maca`（签名里无 `out=`/`output=`），即文档描述的"provider 先生成临时结果再拷回"**在本栈仍然成立** | 文档改的是 provider 接口；我们要在 `invoke_fused_moe_triton_kernel_maca` 基础上开放 buffer alias，并让 `silu_and_mul` 支持 `out`（FlagGems-vllm 侧新增 `silu_and_mul_out`） | **中~大**（改 plugin + FlagGems-vllm 两个仓） | 否（纯搬运消除） | 每层 2→0 次回拷；600+1920 MiB/卡/步（M8192）；组合效果见 ④-5 |
| ④-3 HC/GR 小链融合（分组归一化 + 门控归约 + 残差注入在 kernel 内完成 FP32） | HC M2048 代表形状：归一化/门控归约/残差注入 7.80× / 2.17× / 2.10×；每步 dtype 转换 639→339 | **已具备（结构上）** | `vllm/models/qwen4_exp/nvidia/ops/hc.py`：`_grouped_gemma_rmsnorm_kernel:13`、`_hc_silu_kernel:82`、`_hc_gate_mix_kernel:126`（门控归约融合）、`_hc_combine_kernel:189`、`_hc_combine_norm_kernel:273`（combine+归一化融合）、导出 `:455-490` | 0.32 已把"归一化/门控/combine"融合成 Triton kernel（且 combine+norm 进一步合并成 `hc_combine_norm`）。**unknown**：是否还有 dtype 转换热点/是否 N=2048 形状被覆盖 —— 需 `torch.profiler` 看 `aten::to` 次数（本次未起 GPU，未测） | — | 否 | 7.80/2.17/2.10×（组件）；639→339 次 dtype 转换 |
| ④-4 QSA 单 split 直接写最终输出（省中间统计 + 归并） | 两个 kernel 变一个 | **已具备** | 主 kernel `nvidia/ops/qsa.py`：`:82` 注释 "written by the expand kernel. It is never a token index — the tile loop…"，`:617` 同处；metax patch `qwen4_exp_qsa_metax.py:60-66` 说明"knob only affects `NUM_SPLITS == 1` (prefill / verify single-split path)" → 单 split 是既有分支。我们 op-001/op-002 也确认 `NUM_SPLITS==1` 直写输出（见 `op-002-qsa-prefill-packed.md`） | 同源，无差距 | — | 否 | 无独立数字（"两个 kernel 变一个"） |
| ④-5 RoPE 与 cache store 合并 | 与 ④-3/④-4 合计：4K MBT8192 输出 977.80→1003.47 tok/s；launch 4343→3874 次/步；主机范围 757.39→505.22 ms/步 | **已具备** | `nvidia/ops/qsa_prepare.py`：`_norm_rope:11`（Gemma RMSNorm + 分轴 NeoX/MRoPE）、`_store_rotated:94`、`_qsa_prepare_kernel:112` —— 单 kernel 里 norm→rope→写 cache（`_store_rotated(dst, y, o1, o2, scale)`，`qsa_prepare:504` 入口） | 已合并 | — | 否 | 977.80→1003.47 tok/s（组合） |
| ④-6 免预清零（完整写覆盖的输出省掉预清零） | 同 ④-5 组合 | **部分具备** | QSA 路径内无 `zero_()`/`fill_(0)`（`grep "zero_()|fill_(0)|reset_mask|reset_flags" qsa.py qsa_prepare.py qsa_cache.py` **0 命中**）→ 靠完整写覆盖；但 **GDN 有 `qwen_gdn_linear_attn.py:1327 core_attn_out.zero_()`**（输出缓冲预清零仍在），MoE 清零在我们自己的 prefill profile 里被记为第二大头（`qsa-prefill-analysis-01.md`） | 我们 prefill 的 `MoE 清零` 属文档"免预清零"同类问题，**尚未消除** | 中 | 否 | 无独立数字 |

### ⑤ 长序列 / 配置（文档 §6.1、§1.2、§7）

| 优化点 | 文档效果 | 当前 0.32 栈是否已具备 | 证据 | 与文档的差异 | 迁移成本 | 是否改数值 | 预期收益（文档数字） |
|---|---|---|---|---|---|---|---|
| ⑤-1 MBT 2048→4096→8192 并补齐形状覆盖 | 4K：仅改 MBT 636.50→741.68（+16.5%）；补齐 4096 行覆盖 → 893.35；16K：MBT4096 349.02→371.39，MBT8192 398.95 | **不具备**（当前 MBT=2048） | `ps` cmdline `--max-num-batched-tokens 2048`；日志 `non-default args: {... 'max_num_batched_tokens': 2048 ...}` | 我们是文档"第一步"之前的状态。风险：我们的 QSA prefill kernel 只按 M=2048 调过（op-001 的 BN16 是针对 chunk 2048；`qwen4_exp_qsa_warmup.py:85` 日志显示 warmup 的是 `(32,1,1),(32,4,1),(32,8,1),(32,16,1),(32,64,4),(64,1,2),(64,4,2)` 等 decode/mixed tile 组合，**prefill M=4096/8192 无实测**） | **小**（纯配置），但需显存重算（KV 10 GiB / mamba state） | 否 | 636.50→741.68 tok/s（4K，仅改 MBT） |
| ⑤-2 max-num-seqs 32→64 | 文档终态 64；§8.2 全部结果均在 B=64 客户端并发下 | **不具备**（当前 32） | `ps`：`--max-num-seqs 32` | 我们 decode 45.1 ms/step 中 AllReduce 12.0 ms 与 linear 13.9 ms 都是**随 batch 摊薄**的；B 翻倍是提升 MFU 最直接的手段，但 KV 10 GiB 是否够 64×65536 需算（当前 47 666 MiB/卡，见 op-002 记录） | 小（配置）+ 显存核算 | 否 | 文档无"仅改 B"的单项数字，只有终态整模 |
| ⑤-3 async-scheduling on | 同步→异步：661.62→939.81 tok/s（+42.05%），TPOT 89.46→60.90 | **框架层可用，本栈未开且未验证** | 上游校验逻辑 `vllm/config/vllm.py:1553-1650`：显式开启时只在 ①ROCm DeepEP DBO ②不支持的投机方法 ③`disable_padded_drafter_batch` ④executor 不支持 时硬失败；我们是 PP1、无投机（MTP off）、`multiproc_executor.supports_async_scheduling()→True`（`vllm/v1/executor/multiproc_executor.py:565-566`）→ **静态上不会硬失败**。PLE 侧已支持 prefetch（`common/ngram_embedding.py:414/447/530-570`） | 真风险在 Qwen4Exp+MetaX 组合：①我们所有 prefill/mixed 是 eager，async 会让"上一步采样 token"晚一拍到 CPU，任何读 CPU token 的路径（`ngram_context` 播种、位置计算）都可能读到占位值——文档 §4.2 就是为了修这个；②FULL_DECODE_ONLY graph + async 的交互在 MetaX 未验证。**必须做正确性 A/B**（同 prompt 贪心 vs 采样逐 token 对比） | **小**（纯命令行） | 否 | **+42.05%**（文档最强单项之一） |
| ⑤-4 其余终态配置：max-model-len 69632、gpu-mem-util 0.92、mamba-cache-mode none、SSM cache FP32、cudagraph_capture_sizes [1..64]、MTP off | 见文档 §1.2 | **部分具备** | 我们：max-model-len 65536（差 4096）；mem 用 `--kv-cache-memory-bytes 10 GiB` 而非 0.92 比例；`--mamba-cache-mode align`（日志 `:16` WARNING 实际生效 `none`，因为 `--no-enable-prefix-caching`）；FULL_DECODE_ONLY ✔；MTP off ✔（`speculative_config=None`，日志 `:60`）；`cudagraph_capture_sizes` 未显式给（默认） | 差异都是配置/显存口径；`capture_sizes` 需与 `max-num-seqs` 一起改才有意义 | 小 | 否 | 无单项数字 |
| ⑤-5 MTP 关闭 | K1 接受率 70.49% → 输出 171.43 vs off 231.93 tok/s | **已具备**（当前 off） | 日志 `core.py:133 ... speculative_config=None` | 无 | — | 否 | 文档：off 更快（231.93 vs 171.43） |

### ⑥ QSA 主 attention 换厂商 native paged attention（文档 §6.2，重点）

| 优化点 | 文档效果 | 当前 0.32 栈是否已具备 | 证据 | 与文档的差异 | 迁移成本 | 是否改数值 | 预期收益（文档数字） |
|---|---|---|---|---|---|---|---|
| ⑥-1 把原 400-token 物理页解释为 4-token 虚拟页，只生成"本次该读哪些虚拟页"的小页表；K/V 用原存储视图；native paged attention 在 prefill/mixed/decode 全接 | indexer+主 attention 更新后整模：1K 1427.00→1491.53；4K 1013.95→1144.36（+12.9%）；16K 409.77→579.09（+41.3%）；64K 90.63→153.18（**+69.0%**）；64K TTFT 247.67 s | **不具备（QSA 明确不走 paged attention）** | 直接证据：`vllm/models/qwen4_exp/nvidia/qsa.py:188-190` `get_supported_kernel_block_sizes()` 返回 `[MultipleOf(16)]`，注释 **"QSA consumes manager pages directly and does not use FA4 paged attention."**；QSA 主 attention 是自研 Triton：`_qsa_sparse_paged_gqa_splitk_kernel`（metax patch `qwen4_exp_qsa_metax.py:46-56` 描述其 `BLOCK_M/BLOCK_N/num_stages`），indexer 是 `_qsa_mqa_paged_prefill_kernel/_qsa_mqa_paged_uniform_kernel`（同文件 `:26-45`） | 但**接入点是存在的**：(a) `flash_attn 2.6.3`(metax) 已装且被 plugin 绑定（`metax/patches/fa_utils_compat.py`，日志 "`MetaX fa_utils compat: bound flash_attn 2.6.3 flash_attn_varlen_func and vllm._custom_ops.reshape_and_cache_flash`"），其 `flash_attn_with_kvcache` 支持 `block_table`（`site-packages/flash_attn/flash_attn_interface.py:211/227/263/269 "paged_kv = block_table is not None"`）；(b) `flashinfer 0.2.6+metax` 提供 `BatchPrefillWithPagedKVCacheWrapper / BatchDecodeWithPagedKVCacheWrapper / BatchMLAPagedAttentionWrapper`；(c) vLLM 自己的 `metax/impl/attention/ops/triton_unified_attention.py` 也是 paged 形态 | **"4-token 虚拟页"能否落地**：物理页 400 token（父级给出的当前 `block_size`；容器内 `CacheConfig.DEFAULT_BLOCK_SIZE=16`（`config/cache.py:72`），QSA 约束是 `MultipleOf(16)`（400 满足），但**服务日志没有直接打印 block_size**，见 unknown 清单）→ 400/4=100，K cache 的 `[pages,400,kv_heads,256]` 可无损 view 成 `[pages*100,4,kv_heads,256]`（400 整除 4），虚拟页号 = `physical_page*100 + offset//4`，与文档公式 `virtual_page = physical_page * pages_per_physical_span + offset_in_page // 4` 一致 → **可行**。真正的工作量在"每行一张小页表"要映射成厂商 kernel 的 batch 维（M 行 = M 个 length-1 请求，各带自己的 page_table + seqlen），以及尾块短页长度处理 | **大**（新 kernel 生成小页表 + 新 attention 调用点 + Graph 捕获引用 + 数值容差验收；且要确认 C550 flash_attn paged 分支对 page_size=4 / per-... (line truncated to 2000 chars)
| ⑥-2 FP8 indexer K cache（试过、最终保留 BF16） | 16K 组件 3.518→4.058 ms、64K 9.054→12.286 ms（更慢） | **不具备（也不该做）** | 容器内 QSA indexer cache 为 BF16 通路（`qsa_indexer.py` 的 `k_cache` 直接 tl.load） | 文档结论就是"不采用" | — | 是 | 反例，不采纳 |

---

## 2. 可按性价比排序的候选清单（Top 6）

> 收益估计一律以"文档数字 + 我们已测 profile（decode 45.1 ms/step：linear 520×/13.9 ms、TP8 AllReduce 96×/12.0 ms、MoE 96×/4.9 ms、sampler 1×/0.718 ms）"为锚，不外推我们没有的数字。

| # | 候选 | 类型/改动面 | 预期收益来源 | 风险 | 验证方式 | 建议顺序 |
|---|---|---|---|---|---|---|
| **1** | **开 `--async-scheduling`（并顺手把 `--max-num-seqs 32→64`、MBT 2048→4096 分开各做一次 A/B）** | **纯框架配置，零代码** | 文档最强单项：同源码同步→异步 661.62→939.81 tok/s（+42.05%），TPOT 89.46→60.90；profile 上"事件间空隙 33.15→8.16 ms"正是我们 decode 45.1 ms 里 GPU 事件只占一部分的同一个病 | 中：①MetaX 上从未跑过 async；②Qwen4Exp 的 `ngram_context`/位置计算若读 CPU token 会读到占位值（文档 §4.2 的原病）；③native graph + async 交互未验证。静态校验不会硬失败（PP1、无投机、multiproc executor 支持，`config/vllm.py:1553-1650` / `multiproc_executor.py:565`） | 同 seed 固定 prompt：贪心 32 token 逐字对比（async on/off 必须完全一致）+ 采样 128 token 的 top-1 一致率；再跑 S1/S2/S3 benchmark；回退 = 去掉 flag | **第 1**（最先做，1 天内可出结论） |
| **2** | **max-num-seqs 32→64 + KV 显存重算** | **纯配置** | 我们 decode 是 AllReduce(12.0 ms)+linear(13.9 ms) 主导，都是随 batch 摊薄的固定成本；文档终态 B=64。B 翻倍 → 每 step 多摊一倍的 token，理论上 decode 吞吐接近线性 | 中：KV 10 GiB 下 64×65536 是否放得下；`cudagraph_capture_sizes` 需含 64；QSA decode kernel warmup 只覆盖到 `(64,1,2)`（`qwen4_exp_qsa_warmup.py:85`）→ B>64 或新 tile 组合会 JIT 掉出 graph | 先算 KV 容量（block_size×层数×kv_heads×256×2 bytes），再 S2/S3；看日志有无 JIT/fallback warning | 第 2（与 1 并行，配置独立） |
| **3** | **MBT 2048→4096（→8192）+ 补形状覆盖** | 配置 + 少量 kernel 覆盖验证 | 文档：4K 输入仅改 MBT 636.50→741.68（+16.5%）；我们 prefill 侧 op-001 已把 QSA kernel 打到 6.34 ms/chunk，MBT 翻倍 = 每步 chunk 数减半，launch/元数据开销摊薄 | 中：prefill M=4096/8192 的 QSA(tile 组合)、HC、MoE 形状未实测；显存（activations + KV）需重算 | 4K/16K 场景 S2/S3，先只改 MBT 不动代码，看是否出现 fallback/naive kernel | 第 3（在 1/2 之后，因为 MBT 与 B 会争显存） |
| **4** | **采样尾部 `probs/noise→argmax` 融合**（FlagGems-vllm 新 kernel） | 改 FlagGems-vllm（1~2 个 Triton kernel）+ plugin 注册 | 文档：B64 eager 4.901→1.456 ms（3.36×）；我们是 718 µs/step 的**固定**成本，融合后上限 ~0.5 ms/step（≈1.1% of 45.1 ms）。B 提到 64 后这部分会变贵（∝B×V），收益随之放大 | 低（数值可控）：只要保留"块内比值 + 全局归并"的 argmax 语义与归一化，可与原实现位序一致；风险在 tie-break 下标 | microbench 对齐 `probs.div(q).argmax()` 的 token（构造 FP32 临界样例，文档 §2.3 明确提到这个坑）；再服务内 A/B | 第 4（B 提高后做，收益 ∝ B） |
| **5** | **MoE 输出缓冲 alias + 免预清零**（④-2/④-6） | 改 plugin（`invoke_fused_moe_triton_kernel_maca` 开放 out）+ FlagGems-vllm（`silu_and_mul_out`） | 文档：每层 2→0 次回拷，M8192/top10/TP8 中间维 80 时 48 层省 ~600 MiB 激活 + 1920 MiB 输出拷贝/卡/步。**我们自己的 prefill profile 已把"MoE 清零"列为 prefill 第二大项** | 中：需要逐层核对 finalize 是否真的复用同一 buffer（alias 错了会静默串层）；MoE 是我们唯一"数值必须不变"的热点 | 逐层 hook 对比 MoE 输出张量 `data_ptr`（应出现复用）+ 输出 bit-exact；prefill profile 看 `memcpy`/`copy_` 次数 | 第 5（prefill 侧，等 op-002 收敛后再动，避免同时改两处 MoE/attention 邻域） |
| **6** | **QSA 接厂商 native paged attention + 4-token 小页表**（⑥-1，与 op-002 二选一/互补，见第 3 节） | 改 plugin（+ 可能改 vLLM，默认不做） | 文档：16K +41.3%、64K **+69.0%**（我们最弱的两档就是长序列）；我们 op-002 手写 packed 只拿到 kernel 级 1.77×（6.223→3.514 ms/chunk） | 大：数值通路变了（不能 bit-exact，要容差验收）；"每行一张页表"要映射成厂商 kernel 的 batch 维；C550 flash_attn paged 分支对 page_size=4/per-row table 的支持需厂商确认 | 分三步：①先用 `flash_attn_with_kvcache`/flashinfer paged 做**离线数值对照**（同一 Q/K/V、同一选择集，与 op-001 kernel 比 max_abs/相对误差）②Graph 外跑通 prefill/mixed/decode 三态 ③服务内 S1/S2/S3 + 长序列 TTFT/TPOT | **第 6（放在 op-002 修完之后，作为长序列专项）** |

**明确分类**：
- 纯框架配置（零风险，立刻可做）：#1 async-scheduling、#2 max-num-seqs、#3 MBT、`max-model-len 65536→69632`、显式 `cudagraph_capture_sizes`。
- 改 plugin / FlagGems-vllm（中等）：#4 采样融合、#5 MoE out alias + `silu_and_mul_out`、④-1 的 `chunk_skew_bucket`、③-4 的按 M 分流。
- 要动 vLLM（默认不做）：③-3 的 `dp_shared_memory/THP` 共享表（上游有 feature，需 config + 验证 UVA 在多 rank 注册 head 范围）、⑥-1 的新 attention 调用点（可只在 plugin 里以 env 门控方式接管，不改 `/opt/vllm`，与 op-001/op-002 的做法一致）。

---

## 3. 与 op-001 / op-002 的关系：native paged attention（文档 §6.2） vs 手写 packed kernel（op-002）

### 3.1 两条路径的共同目标

文档 §6.2 的原话是"QSA 选择的是最多 512 个完整的 4-token 微块，加上尚未完成的尾块。直接整理成连续 K/V 再调用厂商 attention，会额外搬运大量数据" —— 目标 = **不搬运 K/V，就让 attention 只读被选中的那 512×4 个 token**。op-002 是同一目标的另一条实现：**在 Triton 里对角色的选择集做块级 union，一次载入共享，再按掩码逐 query 计算**。

### 3.2 三维对比

| 维度 | 文档 §6.2：native paged attention + 4-token 虚拟页表 | 我们 op-002：packed prefill kernel（TG=8 块级 union + 掩码） |
|---|---|---|
| **正确性风险** | **中**：语义上"小页表 + 实际选中 token 数"是稀疏选择的直接表达，不存在"选择集顺序假设"；风险集中在 ①尾块短页的 `selected_length` 计算 ②每行页表映射到厂商 kernel batch 维 ③数值（online softmax 归约顺序/bf16 舍入点变化 → 只能容差验收） | **已暴露**：op-002 现场实测"call 0–11（chunk1，12 个 QSA 层）max_abs 全 0（bit-exact），call 12+（chunk2 及之后）1.4–16.6（失败）"，根因是 `_expand_qsa_indices_kernel` 的展开顺序是 **top-k 打分排名**、不是 token 升序（`qsa_indexer.py:222-275` 只按"完整块×COMPRESS_RATIO + 尾块"生成，未保证升序），而 packed kernel 用升序二分做成员判定 → chunk1 因为"选择集恰是前缀"看起来升序。修法明确（块号 bitmap 或线性查找，主 kernel 不用改），**但这是"顺序假设"类 bug，属可枚举、可测试收敛的风险** |
| **性能上界** | **高得多**：文档整模 16K 409.77→579.09 tok/s（+41.3%）、64K 90.63→153.18（**+69.0%**）。因为主 attention 全部交给厂商高度优化的 paged kernel（含 C550 的 MMA/smem 调优），我们只付"生成小页表"的代价（每步一次小 kernel） | **有硬上限**：microbench 6.223→3.514 ms（1.77×，2048-token chunk，单卡，与 8 卡服务共卡）。省下 ~2.7 ms/chunk 的 prefill，但因为仍是自研 Triton（smem 32 768 B、num_stages=1、BLOCK_M=32/BN=16），达不到厂商 kernel 的利用率；且只能覆盖 **单 split prefill/verify**，decode 仍回落原 kernel（`op-002-packed-kernel-status.md` §2） |
| **实现成本** | **大**：新"小页表生成"kernel（`compact_valid_pages + count_actual_selected_tokens` 的等价物）、K/V view 与 Graph 引用管理、prefill/mixed/decode 三态接入、厂商支持确认（`flash_attn_with_kvcache` 的 per-row block_table/page_size=4 是否可用，或 flashinfer `BatchPrefillWithPagedKVCacheWrapper`）、容差验收体系 | **小**（已基本做完）：kernel 已实现、Phase A 门槛 PASS（TG=8：union/自身 1.012、掩码覆盖率 0.990）、真实 chunk1 数据 bit-exact；**只剩成员判定顺序这一处修复 + chunk2+ 真实数据补测**，作者自评"预计 ≤1 小时" |

### 3.3 判断：下一步走哪条

**结论：短期（本轮）先修 op-002；中期（长序列专项）转向文档 §6.2 的 native paged attention，且允许数值容差、不再追求 bit-exact。**

理由（按权重）：
1. **op-002 的收尾成本极低、且已在手上**：一个顺序假设错误 + ≤1 小时修复 + 现成的 `VLLM_FL_QSA_PACKED_CHECK=1` 校验通道（12 层 × 4 chunk 逐层比对）。它给的是 **chunk 级 1.77×（6.223→3.514 ms）**，直接落在我们"prefill 主要是 QSA"这个已确认的瓶颈上，风险-收益比最好。
2. **但 op-002 的天花板明确**：只覆盖单 split → decode 零收益、上限锁定在自研 Triton 的算力利用率；而文档证明真正的长序列收益来自"换 kernel 供应商"（16K +41%、64K +69%，且 64K 的 TTFT 从 247.67 s 这个量级改善）。我们 64K 场景现在是 `max-model-len 65536` + MBT 2048，恰恰是文档收益最大的档位。
3. **两条路径不冲突，可串行**：op-002 修好后是"任何情况下都比现状快 1.77×"的保底；native 路径是"接上以后上限高一个量级"的攻坚。建议 op-002 修完先上服务拿 S1/S2/S3 数据（含 TPOT ≤+2% 守护），**然后把 op-002 当作 native 路径的数值参照物**（同一选择集下对比 max_abs/相对误差），这样 native 路径的容差验收就有了现成基线。
4. **必须先问厂商/实测的一件事**：C550 的 `flash_attn 2.6.3` 的 `flash_attn_with_kvcache` 能否接受 ①`page_block_size=4` 的 K/V view ②batch 维 = M 行、每行独立 `block_table` + `seqused_k`。这决定 §6.2 是"中等改动"还是"不可行"。**在动 op-002 之前先花 30 分钟做这个离线小实验**（单卡、纯 kernel、不占服务），因为它会决定第 6 项候选要不要立项。

---

## 4. unknown 清单（查不到，写明需要什么）

| 项 | 状态 | 需要什么才能确认 |
|---|---|---|
| 当前 `block_size` 的运行时真实值（文档说 400；容器内 `DEFAULT_BLOCK_SIZE=16`，QSA 约束 `MultipleOf(16)`，400 满足但日志未打印） | unknown | 容器内跑一次 `python -c` 构造 `VllmConfig` 打印 `cache_config.block_size`（需加载模型 config，CPU 即可，约 30 s）；或服务日志开 `VLLM_LOGGING_LEVEL=DEBUG` 看 "block_size" |
| GDN 36 组元数据是否真的"只完整构造一次"（0.32 是"一次算进 metadata、逐层共享"，但每层 block table/state 地址仍逐层拼） | unknown | `torch.profiler` 或 `nsys` 数 `GDNAttentionMetadata`/相关 `aten` 调用次数 per step；或直接读 `gdn_attn.py:460-610` 的 builder 循环 |
| 状态 mask 清零（文档 §3.3 的 `reset_flags` 写法）在本栈的等价物 | unknown | `grep -rn "reset" /opt/vllm/vllm/model_executor/layers/mamba/` 全量 + prefill profile 看 state 路径是否有 `masked_fill/aten::index` |
| HC 是否还有 `aten::to` 热点（文档 639→339 次 dtype 转换） | unknown | `torch.profiler` 数 `aten::to`/`aten::copy_` per step（未起 GPU 进程，本次不做） |
| 我们是否存在文档 §5.1 那个"4 字节 H2D 主机驻留 162 ms"的慢同步 | unknown | 4K 整模 profile 里找 `Memcpy HtoD` 小尺寸长驻留事件（需 nsys） |
| `flash_attn 2.6.3`(metax) 的 `flash_attn_with_kvcache` 是否支持 page_size=4 + per-row block_table | unknown | 单卡离线小实验（构造 4-token 页的 K/V + 每行独立 block_table，与 dense 参考对比）；或问厂商 |
| async-scheduling 在 Qwen4Exp+MetaX 上是否数值正确 | unknown | 见候选 #1 的验证方式（贪心逐 token 对比） |
| `mcHostRegister/mcHostGetDevicePointer` 是否被 vLLM 的 `get_cuda_view_from_cpu_tensor` 走到 | **基本可确认可用**：服务已 `weight_device=cpu, pinned=True` 且正常推理（`logs/server-op001-round3-final.log:330`），说明 M 系列 UVA 通路已通 | 若要 100% 确认，看 `vllm/_C` 的 `get_cuda_view_from_cpu_tensor` 实现里用的是 `cudaHostGetDevicePointer` 还是 `cuMemHostGetDevicePointer`（MACA 的 cuda 兼容层） |

## 5. 附：本次核查用到的关键落点（便于复核）

```
/opt/vllm/vllm/v1/sample/ops/topk_topp_sampler.py:263-284   forward_native（apply_top_k_top_p → softmax → random_sample）
/opt/vllm/vllm/v1/sample/ops/topk_topp_sampler.py:460-470   apply_top_k_top_p（HAS_TRITON 分支）
/opt/vllm/vllm/v1/sample/ops/topk_topp_sampler.py:539-577   exponential noise + div_ + argmax（未融合 = ①-4 差距）
/opt/vllm/vllm/v1/sample/ops/topk_topp_triton.py:107/934-939 _topk_topp_kernel + BLOCK_SIZE 选择
/opt/vllm/vllm/v1/sample/ops/topk_topp_triton.py:1613-1640 apply_top_k_top_p_triton（top-k 先于 top-p，语义差异）
/opt/vllm/vllm/models/qwen4_exp/common/qsa_cache.py:197-207,389  QSA 元数据融合（已具备）
/opt/vllm/vllm/models/qwen4_exp/nvidia/ops/qsa_indexer.py:222-275   _expand_qsa_indices_kernel（op-002 顺序坑的源头）
/opt/vllm/vllm/models/qwen4_exp/nvidia/ops/qsa_prepare.py:11/94/112  norm+RoPE+store 融合（已具备）
/opt/vllm/vllm/models/qwen4_exp/nvidia/ops/hc.py:13/126/189/273     HC 小链融合（已具备）
/opt/vllm/vllm/models/qwen4_exp/nvidia/qsa.py:188-190              "does not use FA4 paged attention"（⑥-1 差距的直接证据）
/opt/vllm/vllm/models/qwen4_exp/common/ops/ple.py:26               _ple_ngram_ids_kernel（GPU 哈希，已具备）
/opt/vllm/vllm/models/qwen4_exp/common/ngram_embedding.py:377/411/444/530-570  pinned-host UVA PLE（部分具备）
/opt/vllm/vllm/v1/attention/backends/gdn_attn.py:76/244-253/499/610  GDN 元数据预算 + 无 GPU→CPU 同步
/opt/vllm/vllm/model_executor/layers/mamba/gdn/qwen_gdn_linear_attn.py:321-430/1613-1614  chunk_indices 透传（已具备）
/opt/vllm/vllm/model_executor/layers/mamba/gdn/qwen_gdn_linear_attn.py:1327  core_attn_out.zero_()（④-6 残留）
/opt/vllm/vllm/config/vllm.py:1553-1650                             async scheduling 硬失败条件（我们均不触发）
/opt/vllm/vllm/v1/executor/multiproc_executor.py:565-566            supports_async_scheduling → True
/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/impl/fused_moe.py:13/22  MoE 无 out=（④-2 差距）
/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qwen4_exp_qsa_metax.py:26-56  QSA kernel 调参现状
/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/fa_utils_compat.py  flash_attn 2.6.3 绑定（⑥-1 接入点）
/opt/conda/lib/python3.12/site-packages/flash_attn/flash_attn_interface.py:211/227/263/269  block_table 支持
日志：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/logs/server-op001-round3-final.log:32/330/16
```
