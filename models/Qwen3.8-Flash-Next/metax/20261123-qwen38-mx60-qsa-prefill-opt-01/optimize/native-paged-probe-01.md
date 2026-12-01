<!-- 本地同步自远端 /public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-002/native-probe/native-probe.md (md5 c70eee4f122c6f3a255cac48d55f5286) -->

# Native paged attention 可行性探针（QSA 主 attention）— C550 / vLLM 0.32 栈

- 日期：2026-11-23 22:0x（40 分钟单卡探针）
- 环境：host mx-60，容器 `qwen3.8-flash-opt-20261123`（host network），GPU0 与服务共用（服务 idle，剩余 16.4 GB），**未 stop 任何容器/服务**，未改 /opt/vllm 与 plugin 工作树
- 栈：flash_attn 2.6.3+metax（`/opt/conda/lib/python3.12/site-packages/flash_attn`）、flash_attn_interface（FA3/FA4 风格接口）、flashinfer 0.2.6+metax、torch 2.10.0+metax3.9.0.8、MACA 3.9.0.31
- 形状：q `[2048,1,3,256]`（每行 1 个 query token、3 个 Q head）、KV `kv_heads=1, head_dim=256`、每行选择 2051 token、物理页 400 token、虚拟页 4 token

## 1. API 能力核实（结论先说：page_size=4 可用）

| API | 签名要点 | page_size=4 | 每行独立页表（变长） | 数值 |
|---|---|---|---|---|
| `flash_attn.flash_attn_with_kvcache`（FA2，metax 版） | `(q, k_cache, v_cache, ..., cache_seqlens, block_table, causal, s_aux=...)`；q `[B,Sq,H,D]`；k_cache `[num_blocks, page_block_size, Hkv, D]` | **OK（4/8/16/256 全部通过）** | **OK**：`block_table [B, max_blocks]`（int32, CUDA）+ `cache_seqlens [B]` int32 | max_abs 2.5e-4~5.2e-4（bf16 量级） |
| `flash_attn_interface.flash_attn_with_kvcache`（FA4 风格） | `(q,k_cache,v_cache, page_table=, cache_seqlens=, cu_seqlens_q=, ...)` | **OK（1/2/4/16/64）** | **OK**：`page_table [B,max_pages]` | max_abs 2.4e-4~4.0e-4 |
| `flash_attn.flash_attn_varlen_func(..., block_table=)` | docstring 说 `k: (num_blocks, page_block_size, Hkv, D)`、`block_table [batch, num_blocks_per_seq]` | 未走通（本 probe 传的 block_table 行数=batch_size 不匹配，报 `block_table must have shape (batch_size, max_num_blocks_per_seq)`；**未继续验证**，因为 kvcache 路径已满足需求） | 设计上支持 | — |
| `flashinfer.BatchPrefillWithPagedKVCacheWrapper` | `plan(qo_indptr, paged_kv_indptr, paged_kv_indices, paged_kv_last_page_len, num_qo_heads, num_kv_heads, head_dim_qk, **page_size**, ...)`，`run(q, (k_cache,v_cache))` | Python 层把 page_size 直接透传给 JIT module（源码 `flashinfer/prefill.py:1357`），未见 page_size 断言；**本次未做数值/性能验证（时间原因）** | 原生支持（indptr/indices/last_page_len 即"每行 compact 页表"） | 未测 |

**关键点**

1. **page_size=4 被运行时接受**：虽然 FA2 docstring 仍写 "`page_block_size` must be a multiple of 256"（已过时/与 metax 移植不符），实测 4/8/16/256 都能跑且数值正确。这是本路线可行的前提。
2. **布局与视图无损**：现网 `k_cache/v_cache` = `[nblk, 400, 1, 256]` bf16，stride `(102400, 256, 256, 1)`；`400 % 4 == 0`，故
   `k_view = k_cache.reshape(nblk, 100, 4, 1, 256).reshape(nblk*100, 4, 1, 256)`，stride `(1024, 256, 256, 1)`，`is_contiguous()==True`、`numel` 一致（实测打印见日志）。**无需拷贝**，虚拟页 `vpid = blk*100 + off//4`。
3. **"每行 compact 页表" 是原生能力**：`block_table` 每行就是该行"本次应读的虚拟页列表"，行内页数由 `cache_seqlens` 决定（`ceil(csl/4)` 个页），**行长可变**已验证（csl 在 2035~2051 随机，batch=2048，数值正确）。页表内页顺序任意（升序/降序/随机都验证过）。
4. 结论：**native paged 路线在本栈上 API 层可行**，不需要"先把选中 token gather 成连续 K/V"。

## 2. 最小数值 probe（合成数据，单卡）

- 构造：物理页 256 个 × 400 token（102400 token 池，25 600 个虚拟页）；每行 512 个 4-token 微块 + 1 个 3-token 尾页（csl=2051）；页块顺序按"top-k 排名型"混合升序/降序（每 3 行翻转一次），每行页表互不相同。
- 参考：fp32 gather + softmax（逐行 gather `[2051,1,256]` K/V）。

| 版本 | max_abs | mean_abs | 参考 absmax |
|---|---|---|---|
| FA2 kvcache, ps=4, batch=1 | 2.9e-4 | 5.4e-5 | 0.12 |
| FA2 kvcache, ps=4, batch=64 | 4.5e-4 | — | 0.15 |
| FA2 kvcache, ps=4, batch=512 | 4.5e-4 | — | 0.15 |
| **FA2 kvcache, ps=4, batch=2048** | **5.2e-4** | — | 0.14 |
| FA4 interface, ps=4, batch=2048 | 2.9e-4 | — | 0.14 |
| FA2, ps=4, 每行 csl 变长 2035~2051 | 3.0e-4~5.2e-4 | — | — |

→ **bf16 量级一致，精度可接受**；与 op-001 的 Triton kernel 同量级。

## 3. 性能（单卡，GPU0，服务 idle）

| 项 | ms（2048-token chunk，每行 2051 token，HQ=3/KVH=1/D=256） |
|---|---|
| **当前 op-001 Triton `_qsa_sparse_paged_gqa_splitk_kernel`（BLOCK_N=16）** | **6.34**（既有实测，op-001 结论） |
| FA2 `flash_attn_with_kvcache` ps=4，batch=2048（run 部分） | **2.52** |
| FA4 `flash_attn_interface.flash_attn_with_kvcache` ps=4 | 2.96 |
| 页表准备：aligned 4-token 块 id 直接 copy → `block_table` | 0.073 |
| 页表准备：token ids → `vpid` 算术 + compact | 0.179 |
| 页表准备：非对齐选择（每行 sort+unique_consecutive） | 4.79（**必须避免**） |
| 兜底 gather：把选中 K/V 收成连续 `[2048,2051,1,256]`（4.0 GB ×2） | 15.7（**该兜底路线已死**） |
| **native 合计（2.52 + 0.18）** | **≈ 2.70 ms** |

- 有效 KV 带宽：2048×2051×2×256×2 B = 4.01 GB / 2.52 ms ≈ **1.59 TB/s**（≈ HBM 上限级别）；op-001 同口径 ≈ 0.63 TB/s。
- batch 扫描（fresh process）：R=8 0.038 / 64 0.110 / 512 0.674 / 2048 2.519 ms — 线性，无异常开销。

**结论：natively 快 2.35×（含准备成本），2.52×（不含）。** 上界基本就是 HBM 带宽：即"每行读 2051 token 的 KV"这件事的物理成本，native kernel 已经打满；**不可能再有量级收益**，除非减少选择 token 数。

## 4. 数值/稳定性风险（重要，必须写进门禁）

- ✅ 在**独立进程**里，各种 batch（1/2/4/8/16/2048）、batch 先小后大、先大后小、pad 到 2048，全部数值正确。
- ⚠️ 在**同一个长进程**里连续跑多种 batch 形状时，曾出现 batch≥8 结果错误（mean_abs 3.5e-2，等效随机），换 3 个独立进程均无法复现。怀疑 metax 侧 paged/splitkv kernel 的 JIT 特化缓存按不完全的 key 复用。**接入前必须按真实"变长 batch 序列"做一次回归**（同一进程里跑 1,2,4,...,2048 交错）。
- ⚠️ 页表里出现越界 page id 是**非法访存直接崩溃**（实测 `Xnack Error / ATU Fault`，不是静默错误）→ 生产上页表必须由 kernel 侧严格 clamp，且 `nblk*100` 上界要算准。
- 首轮 probe 中自己造数据时把 page id 溢出到 `nblk*100` 之外就崩了一次，属于 probe 侧 bug，已修正。

## 5. 接入可行性（若要立项，需要改什么）

只动 `forward_qsa`/prefill 路径的 attention 调用，不动 /opt/vllm：

1. **视图与页表**：`k_cache/v_cache` 各 `[nblk,400,1,256]` → `[nblk*100,4,1,256]`（`reshape`，零拷贝，需 cache 连续）。每行把"选择集"折算成 `block_table[r, :npages]`（`vpid = blk*100 + off//4`），`cache_seqlens[r] = 选中 token 数`（含 ≤3 尾 token）。
2. **选择集必须是 4-token 块对齐**：现网 QSA 选择本来就是 4-token 微块 + ≤3 尾 token（与文档 §6.2 一致），所以页表准备 = 0.07~0.18 ms 的 copy/算术；**若选择集回退成任意 token 级散点，就必须 sort+unique（4.8 ms）→ 收益全丢**，这是硬约束。
3. **调用**：`flash_attn_with_kvcache(q.view(rows,1,H,256), k_view, v_view, cache_seqlens=csl, block_table=bt, softmax_scale=..., causal=False, s_aux=<sink 可选>)`，输出 `[rows,1,H,256]` → `view(rows,H,256)`。
4. **CUDA graph**：`block_table`/`cache_seqlens` 预分配固定 buffer（2048×513 int32 = 4.2 MB，csl 8 KB），每步 **in-place copy_ 保持地址不变**；该 API 无 plan/host-sync（不像 flashinfer 的 plan 会 `.to("cpu")`），可被 graph 捕获。graph 里不能重新分配页表。
5. **尾块 / 变长**：`cache_seqlens` 非 4 倍数 + 最后一页即尾 token，已验证；行间变长已验证。
6. **数值门禁**：与 fp32 gather 参考 `max_abs < 2e-3`；并在同进程内做"变长 batch 序列"回归（见 §4）。
7. **最可能踩的坑**
   - 每行变长 + 同进程多形状的 kernel 特化缓存问题（§4，最危险）；
   - 页表越界 → 直接崩（不是静默错），生产侧必须 clamp；
   - `head 数 3 / KV head 1`：FA2 GQA 要求 `HQ % KVH == 0`（3%1=0 ✓），但 **q tile 只有 3 行×1 token**，算力利用率低，收益全靠批 2048 撑；若将来 TP 切分改变 head 数需重测；
   - page_size 约束：本栈 ps=4 可用（docstring 声称要 256 的倍数，实测不成立），但**这是移植实现的行为，升级镜像要重验**；
   - fp8 KV：现网 bf16；若要 fp8，镜像里有 `flash_attn_with_kvcache_dequant(k_scale,v_scale,...)`，但 page_size=4 组合未验证；
   - `s_aux`（attention sink）签名存在，可透传，但需确认与 QSA 的 sink 语义对齐。

## 6. 一句话结论

**可行**：本栈 flash_attn 2.6.3+metax 的 `flash_attn_with_kvcache` 真的支持 `page_size=4` + 每行独立 compact 页表（变长、乱序页），数值 bf16 级正确；**含页表准备 ≈2.70 ms vs op-001 6.34 ms，快 2.35×**（纯 kernel 2.52 ms，已到 1.59 TB/s ≈ HBM 上限）。**值得立项**，但只值得一个 1–2 天的接入 PoC（收益上界明确、风险集中在工程：graph 页表地址、变长 batch 特化缓存回归、页表 clamp），且必须保住"4-token 块对齐的选择集"这个前提，否则准备成本会吞掉全部收益。

## 附：脚本清单

- `api_probe.py`（A：API 签名/docstring）
- `probe_api_pagesize.py`（FA2 kvcache / FA2 varlen+block_table / FA4 page_table 的 page_size 扫描）
- `probe_numerics.py`（ps=4 连续/散列页表、单行/多行、fp32 参考对比）
- `probe_batch_sweep.py`（batch 1..2048 + FA2/FA4 计时）
- `probe_prep_cost.py`（页表准备/gather 成本）
- `probe_varlen.py`（每行变长 csl）
- `probe_stability.py`（同进程多形状污染测试 + pad 兜底）
- `run_logs.txt`（全部原始输出）
