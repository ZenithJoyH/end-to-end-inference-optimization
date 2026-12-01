# 参考文档《Qwen3.8 Flash Next 优化文档》要点与当前栈（vLLM 0.32）映射

来源：`/Users/baai/Downloads/Qwen3.8 Flash Next 优化文档.md`（vLLM 0.24 栈，单机 8×C550、TP8，最终 1K/4K/16K/64K 输入
输出吞吐 1491.53 / 1144.36 / 579.09 / 153.18 tok/s，配置 max-num-seqs 64、MBT 8192、async-scheduling、gpu-mem-util 0.92、MTP off）。
本表结论来自 `refdoc-gap-analysis-01.md`（逐条源码核对，只读）。

## 1. 文档的 7 组优化点 vs 当前栈

| # | 文档优化点 | 文档效果 | 当前 vLLM 0.32 栈 | 差距/动作 |
|---|---|---|---|---|
| ① | 大词表采样：完整 radix 排序 → 分块 Top20 + 并列重建；融合 ratio/argmax | 过滤链 4.249→1.072 ms；含抽样 4.901→1.456 ms（3.36×） | **未融合**：`topk_topp_sampler.py:539-552` 仍 `q.exponential_()` → `probs.div_(q)` → `argmax` 三趟全尺寸 [B,248320]；0.32 无 radix/整数排序对应物（N/A）；top-p 语义也略有不同 | **可做**：融合尾部三趟（改 FlagGems-vllm）；我们实测 sampler 718 µs/step，理论上限 ~0.5 ms/step（c8≈1.1%），batch 提到 64 后放大 |
| ② | CPU 派活：logger 去重、MetaX `index_select` 无效断言 | 索引算子 CPU 1.775→0.031 ms；1K 输出 247.45→307.13 tok/s | **不存在**：torch 2.10 已无该实现；日志过滤位置亦不同 | 无动作 |
| ③ | 元数据/清零：GDN 公共元数据复用、QSA 元数据融合、索引展开融合、mask 清零 | QSA 元数据 CPU 136→8–10 ms；展开 5–6.5→0.064 ms；307→637 tok/s | **已具备**：`common/qsa_cache.py:197 _build_qsa_metadata_kernel`、`nvidia/ops/qsa_indexer.py:222 _expand_qsa_indices_kernel`；QSA 路径内无 zero_/fill_（完整写覆盖） | 无动作（可抽查运行时 CPU 时间是否落在这两个 kernel） |
| ④ | PLE：CPU 哈希批量化、GPU 保存历史、异步调度、UVA 主机映射大表 | 哈希 6.78→0.143 ms；异步 +42% 吞吐；UVA 联合后 939→1124 tok/s | **哈希/历史已 GPU 化**：`common/ops/ple.py:26 _ple_ngram_ids_kernel`（单 kernel 完成请求归属+16 head 哈希+EOS+取模），`ngram_context` GPU 双缓冲。**UVA 形态不同**：现走 pinned host embedding（每 rank 一份表、`_lookup_ple_embedding_from_pinned_kernel`），非文档的"共享表 + 按 M 选 broadcast/all-gather" | 迁 UVA 共享表是**中期候选**；先量 PLE 每步成本再决定 |
| ⑤ | 跨层：GDN→WY 元数据透传、MoE 输出缓冲 alias、HC/GR+QSA 小链融合、单 split 直写、RoPE+store 合并 | GDN 主机 0.966→0.215 ms；MoE 每层 2 次回拷→0；4K+16K 组合 977.80→1003.47 tok/s | **部分具备**：QSA 单 split 直写、RoPE+cache store 融合（`ops/qsa_prepare.py`）、HC 融合（`ops/hc.py`）、GDN 吃 `chunk_indices`（`qwen_gdn_linear_attn.py:321`）。**缺口**：无 `silu_and_mul_out`（全仓 0 命中），MetaX fused_moe 无 `out=`；`qwen_gdn_linear_attn.py:1327 core_attn_out.zero_()` 预清零；无 `chunk_skew_bucket` 分档 | **可做**：MoE out alias + 去预清零（改 plugin/FlagGems-vllm）；我们 prefill profile 里 MoE 清零是第二大项（1.0445 ms×48×16 chunk≈802 ms） |
| ⑥ | 长序列：MBT 覆盖补齐；**QSA 主 attention 接厂商 native paged attention（4-token 虚拟小页表）** | 16K 409.77→579.09（+41.3%）、64K 90.63→153.18（+69.0%） | **未接**：`nvidia/qsa.py:188-190` 注释明写 "does not use FA4 paged attention"，走自有 Triton splitk；接入点存在：flash_attn 2.6.3(metax) 已绑、`flash_attn_interface.py:211/227` 支持 block_table；flashinfer 0.2.6+metax 有 paged prefill wrapper。400-token 物理页 → 4-token 虚拟页为无损 view（400/4=100） | **最大收益、最大成本**：先做 30 min 单卡可行性探针（C550 是否支持 page_size=4 + per-row block_table），再决定立项 |
| ⑦ | MTP off、最终配置（69632/seqs64/MBT8192/async/0.92/SSM FP32） | 全局 | 当前 65536/seqs32/MBT2048、无 async、KV 10 GiB 固定 | **纯配置可做**（cfg-align 实验中） |

## 2. 与我们已做实验的关系

- **op-001（已保留）**：QSA prefill splitk 的 BLOCK_N 16（smem 24576→2 blocks/AP）。属于文档未覆盖的补充优化，
  与 ⑥ 不冲突：⑥ 若接入 native paged attention，op-001 会被替换/绕过，需重测。
- **op-002（未进服务）**：手写 packed kernel（TG=4 时 1.44×，chunk1 逐层 bit-exact，chunk2+ 稀疏离群 max 0.31）尝试与 ⑥ 同一目标。
  文档路径上限更高（16K +41%/64K +69%），但风险在尾块与页表映射、数值不可 bit-exact。
  **建议**：先修 op-002 的顺序假设（块号 bitmap，已实现到"bit-exact on chunk1、chunk2 稀疏离群"待定位），
  把它作为 native 路径的数值参照物；长序列专项另立 native 路径。

## 3. 优先级（结合我们自己的 profiling）

1. **配置对齐**（零代码）：async-scheduling（文档同源码 +42% 吞吐、空隙 33.15→8.16 ms/step，正对我们"45.1 ms/step 里 GPU 事件只占一部分"）、
   max-num-seqs 32→64、MBT 2048→8192、max-model-len→69632。→ cfg-align 实验中。
2. **采样尾部融合**：718 µs/step 固定成本，随 batch 放大；改动局限在 FlagGems-vllm sampler。
3. **MoE out alias + 去预清零**：prefill 清零 802 ms/chunk-batch 量级；decode 96 次/step。
4. **QSA native paged attention**：长序列最大杠杆，先做单卡可行性探针。
5. op-002 修复收尾（作为参照/备选），以及 PLE UVA 共享表（中期）。

## 4. 文档口径与我们的差异（避免误用数字）

- 文档用 1024/4096/16384/65536 输入、输出 1024、C64/N128、MBT8192；我们目前用 S1/S2/S3（8192/8 c2 n4、4096/8 c8 n8、1024/1024 c8 n8）。
  两套数字**不可直接比**；对齐配置后需按文档场景补测才能对照。
- 文档的收益数字均来自 vLLM 0.24 栈；本栈 ④⑤ 多项已由上游以不同实现达成，故不能把文档的累计收益直接外推到当前栈。
