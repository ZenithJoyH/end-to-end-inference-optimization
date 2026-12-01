# QSA prefill kernel 源码分析与实验设计（case 01 / 分析-01）

状态：analysis_done（只读源码分析 + microbench 设计；**未**跑 GPU、**未**改远端文件）。
父记录：`../README.md`。上游证据：`../../20261120-qwen38-mx118-noprefix-profile-01/optimize/20261120-profiling-01.md`。
取证方式：全部经 `ssh mx-60 'docker exec qwen3.8-flash ...'` 只读执行（cat / grep / sed / 读 Triton 编译缓存 / 读历史服务日志）。

标记约定：
- `[src]`：直接来自源码或编译产物/日志，给出文件:行号；
- `[derived]`：由源码 + 本次算例参数推导出的算术结论（本文给出算式）；
- `[trace]`：来自上一轮 profiling trace（mx-118，同栈同权重）；
- `[unknown]`：源码无法确定，列出缺口与判别方法。

---

## 0. 结论摘要

1. **调用链已定位**：prefill 侧 QSA 主注意力 = `Qwen4ExpQSAFlashAttentionImpl.forward_qsa()` → `ops.qsa.qsa_sparse_paged_attention()` → **`_qsa_sparse_paged_gqa_splitk_kernel`**（单次 launch，`num_splits=1` 时**不**进 merge kernel）。**indexer 是另一路**（`QSAIndexer.forward` → `qsa_select_paged_prefill` + `expand_qsa_block_indices`），只负责产出 top-k 选择缓冲；33.5 ms 热点是前者，不是 indexer。`[src: qsa.py:264-331, qsa.py:584-618, ops/qsa.py:594-758, indexer_qsa.py:234-475]`
2. **上一轮记录里有若干 shape/参数需要更正**（本文用编译产物 + TTIR 常量实证，见 §1.7）：

| 项 | 上一轮记录 | 本轮实证 | 证据 |
|---|---|---|---|
| GQA group / BLOCK_M | group=24、BLOCK_M=32 | **group=3、BLOCK_M=16** | TP8 下 `num_heads=24/8=3`、`num_kv_heads=max(1,2//8)=1`；TTIR 里 `c3_i32`、Q tile = `tensor<16x256xbf16>` |
| 实际 BLOCK_N | 64 | **32**（plugin 强制） | patch `min(32, block_n)`；TTIR `c32_i32` + K tile `tensor<256x32xbf16>` |
| warps / block | 未对上（block=128 但表里 warps=2） | **num_warps=2，warp_size=64 → block=128** | `triton/backends/metax/compiler.py:120 warp_size=64`、`driver.py:267 mcModuleLaunchKernel(..., 64*num_warps, ...)`、kernel 元数据 `num_warps=2` |
| TOPK | 2048 | **2051**（= `indexer_budget 2048 + compress_ratio 4 - 1`） | `indexer_qsa.py:186`；TTIR `c2051_i32` |
| PAGE_SIZE / block table 宽 | 未记录（默认假设 16） | **PAGE_SIZE=400、PAGE_TABLE_WIDTH=168** | 服务日志 `[interface.py:1096] Setting attention block size to 400 tokens...`；TTIR `dense<400>`、`dense<167>`、`dense<168>` |
| 每 program tile 数 | 32 | **65**（= ⌈2051/32⌉） | `[derived]` §1.6 |

3. **33.5 ms 无法用 padded FLOPs 或 HBM 带宽解释**（§2）：padded MMA 只有 6.98e10 FLOP/次/rank（≈2.08 TFLOP/s @33.5 ms），K/V 若全走 HBM 也只有 131 GB/s。两者都远离任何合理上限。反推**每 32-token tile 的成本 ≈ 25 µs**，比"访存延迟 + MMA 串行"的量级估算高 **20–40×**。所以本轮最重要的产出不是"换哪个 constexpr"，而是**先把这个 25 µs/tile 的成因测出来**：microbench 里用"tile 数扫描（valid_count = 0/1/2/4/…/65）取斜率"直接量这个边际成本。
4. **候选变体**按机制分 5 类（§3）：V1 num_warps（2→4/8，纯 plugin 侧 kwargs 覆盖，最便宜）；V2 BLOCK_N 32→16（smem 24576 B → 2 blocks/SM，翻倍 occupancy）；V3 num_splits>1（必须 host 级包装，成本低但**收益预期弱**，理由是 grid 已有 ~20 波，split 主要治负载不均而非 occupancy）；V4（结构级）把 M 维从"3 个 Q head"换成"多 token × 3 head"共享同一 K/V tile + 逐 query 选择掩码，M 利用率 18.75%→75%，KV 读取摊薄 8–16×；V5 为兜底/诊断项。
5. **microbenchmark 已写好**：`optimize/qsa_microbench.py`（单卡、无整模、`torch.cuda.Event` 50–100 次取中位数、含 fp32 数值 oracle 与 tile 数斜率扫描）。**本轮未执行**（GPU 被占）。运行方式见 §4.3。

---

## 1. 源码事实

### 1.1 prefill 走哪个 kernel / 函数

**A. 主注意力（热点）**

| 步骤 | 位置 | 内容 |
|---|---|---|
| 1 | `qsa.py:620-655` `Qwen4ExpQSAAttention.forward` | `qkv_proj` → 拆出 `projected_qk`（indexer 用）与主 q/k/v |
| 2 | `qsa.py:553-618` `_run_qsa` | 先跑 indexer 拿到 `selected`（选择缓冲），再 `impl.forward_qsa(...)`；`use_prefill_config = main_metadata.max_query_len > (1 + num_speculative_tokens)` → **prefill chunk 下恒为 True**（`qsa.py:616`） |
| 3 | `qsa.py:264-331` `forward_qsa` | `output.zero_()`；`key_cache, value_cache = kv_cache.transpose(1,2).split(head_size, -1)`；`from .ops.qsa import qsa_sparse_paged_attention`（**函数内 import → monkeypatch 模块属性即可换实现**）；调用参数：`query[:n]`、paged K/V、`logical_indices=topk_buffer[:n]`、`block_table`、`token_to_req`、`use_prefill_config`、`output_gate[:n]` |
| 4 | `ops/qsa.py:594-758` `qsa_sparse_paged_attention` | 参数校验 → `_select_config` → 视 `num_splits` 决定 partial buffer → launch splitk kernel（`:694-737`）→ `num_splits>1` 时再 launch merge（`:741-757`） |

kernel 本体：`ops/qsa.py:31-233` `_qsa_sparse_paged_gqa_splitk_kernel`，语义（每 program = 1 个 query token × 1 个 kv head × 1 个 split）：
- `row=pid(0)`、`kv_head=pid(1)`、`split_id=pid(2)`（`:74-76`）；
- `valid_count = indices[row, TOPK]`（**尾列计数**，`:84`）→ `tile_end = min(NUM_TILES, cdiv(min(valid_count, TOPK), BLOCK_N))`（`:107`）；
- `for tile in range(split_id, tile_end, NUM_SPLITS)`：载入 `BLOCK_N` 个"逻辑 token id"→ `logical_page = tok // PAGE_SIZE`、`page_offset = tok % PAGE_SIZE` → 查 `block_table[req, logical_page]` 得物理页 → 从 paged cache gather K（`[HEAD_DIM, BLOCK_N]`）、V（`[BLOCK_N, HEAD_DIM]`）→ `tl.dot(query, keys)` → online softmax（exp2）→ `tl.dot(probs, values, acc=acc*alpha)`（`:109-179`）；
- 收尾：`num_splits==1` 时**直接写 out**（并做 `bf16 舍入 → fp32 × sigmoid(gate)`，`:193-213`）；否则写 fp32 partial + partial_lse（`:214-233`）。

**B. indexer（另一路，非本热点）**：`indexer_qsa.py:234-475` → `qsa_select_paged_prefill`（`ops/qsa_indexer.py:578`，打分核为 `_qsa_mqa_paged_prefill_kernel` `:110-218`，被 plugin 的 `_metax_prefill_logits` 整体替换）+ `expand_qsa_block_indices`（`:442` → `_expand_qsa_indices_kernel` `:222-276`，把"压缩块索引"展开成"4-token 微块 + 因果尾巴"的选择串，并写尾列计数）。

> 关键结构事实：**选择索引是"升序、每 4 个 token 连续"**（`expanded = block*4 + offset`，`ops/qsa_indexer.py:254`），且 `OUTPUT_WIDTH = BLOCK_TOPK*COMPRESS_RATIO + COMPRESS_RATIO - 1 = 512*4+3 = 2051`（`:235`）。这决定了主 kernel 的 gather 是"每 4 个连续 token 一段"，page 内是 4 个连续 512 B 段。

### 1.2 `_select_config` 的完整分支

签名：`_select_config(num_rows, num_kv_heads, use_prefill_config, num_columns, is_fp8=False) -> (block_n, num_warps, num_tiles, num_splits)`，`ops/qsa.py:546-591`。`[src]`

    base_programs = num_rows * num_kv_heads                                  # :561
    if _is_sm120():  _select_sm120_config(bp, use_prefill_config, is_fp8)    # :562-565  (RTX PRO 6000)
    elif _is_sm90(): _select_sm90_config(...)                                # :566-569  (H20/H100)
    elif bp > 2048:  (32, 1, 1) if use_prefill_config else (64, 1, 2)        # :570-573
    elif bp <= 24:   32, 64, 4
    elif bp <= 32:   32, 16, 1
    elif bp <= 64:   32,  8, 1
    elif bp <= 128:  32,  4, 1
    elif bp <= 256:  32,  8, 1
    elif bp <= 512:  64,  4, 2
    else:            64,  1, 2                                               # :586-587  ← 本 case 落这里
    num_tiles  = cdiv(num_columns, BLOCK_N)                                  # :588
    num_splits = min(target_splits, num_tiles)                               # :590

sm120 表（`:479-516`）与 sm90 表（`:519-543`）都**没有**在 MetaX 上生效：`_is_sm120()/_is_sm90()` 用 `current_platform.get_device_capability()` 判定（`:19-28`），而 MetaX 的 capability 走 maca 后端（编译缓存里 `target={backend: maca, arch: 80, warp_size: 64}`，`arch="sm80"`），既不等于 (12,0) 也不等于 (9,0)。
**反证**：sm90/sm120 表在 bf16、bp=2048 这一格返回 `(BLOCK_N=32, target_splits=4, warps=1)` → `num_splits=min(4,65)=4` → grid 会是 `[2048,1,4]`；而 trace 实测 grid `[2048,1,1]` `[trace]`，与默认表 `else` 分支的 `target_splits=1` 唯一吻合。`[derived]`

**本例落点**（`num_rows=2048`、`num_kv_heads=1`、`use_prefill_config=True`、`num_columns=selection_width=2051`、`is_fp8=False`）`[derived]`：
- `bp = 2048*1 = 2048`，**不满足 >2048**（边界差 1！）→ 落到 `else` → `(BLOCK_N=64, target_splits=1, num_warps=2)`；
- `num_tiles = cdiv(2051, 64) = 33`；`num_splits = min(1, 33) = 1`；
- 随后 plugin 把 `BLOCK_N` 改为 32、`BLOCK_M` 提到 16、`num_stages=1`，并**重算** `NUM_TILES`（§1.5）→ 编译期 `NUM_TILES=2100`；
- 运行时每 program 的 tile 循环上界由**数据**决定：`min(2100, cdiv(min(valid_count,2051), 32))` ≤ **65**。

> 边界提示：若把 `max-num-batched-tokens` 提到 2048 以上（例如 4096），`bp>2048` 会命中 `(32,1,1)` 分支 → `num_warps=1`（64 线程），这在此硬件上大概率**更慢**；做服务侧对照时不要把 chunk 大小与 kernel 参数混在一起当单变量。`[derived]`
### 1.3 split 部分：partial 怎么写、怎么 reduce

`ops/qsa.py:677-757` `[src]`：
- `num_splits == 1`：`partial_output = out`、`partial_lse = out`（**占位**，kernel 侧 `if NUM_SPLITS == 1` 整段编译掉，`:193-213`）→ 无 workspace、无 merge、无 fp32 partial。
- `num_splits > 1`：
  - `partial_output = torch.empty((num_splits, *q.shape), dtype=torch.float32)`（`:684-686`）
  - `partial_lse = torch.empty((num_splits, rows, heads), dtype=torch.float32)`（`:687-691`）
  - **每次调用都新分配**（非缓存 workspace）→ split>1 会引入 `num_splits × rows × heads × (256+1) × 4 B` 的分配 + 写读。本 case 规模（见 §3 V3）约 `4×2048×3×257×4 ≈ 25 MB`/次。
  - kernel 侧写出：`partial_row = split_id * num_rows + row`；`partial_output[(partial_row * NUM_QUERY_HEADS + first_head + m) * HEAD_DIM + d] = normalized_output`，`partial_lse[partial_row * NUM_QUERY_HEADS + first_head + m] = max + log2(normalizer)`（`:215-233`）。即布局是 **`[split][row][head][dim]`（split 最外层）**。
  - 归约：`partial_grid = (rows, kv_heads, num_splits)`（`:693`）；merge kernel `_qsa_merge_splitk_kernel`（`:236-290`）grid `(rows, heads)`、`BLOCK_SPLITS=next_pow2(num_splits)`、`num_warps=2`、`num_stages=1`（`:741-757`）——按 fp32 LSE 做 log2 域加权（`exp2(lse - lse_max)`），再 `merged.to(bf16)` → `× sigmoid(gate)`。
- **数值影响（供 §3 风险表用）**：split=1 是"单次 online-softmax（按 tile 从左到右）→ bf16 舍入"；split>1 是"每 split 独立 online-softmax → fp32 partial → log2 加权合并 → bf16 舍入"。舍入点与求和顺序都变了，期望差 ~1e-3 量级（bf16 输出），**必须**用逐层 oracle 而不是只看最终 logprob。

### 1.4 KV cache 的 paged 布局与 block table 语义

- `Qwen4ExpQSAFlashAttentionBackend.get_supported_kernel_block_sizes()` 返回 `[MultipleOf(16)]`（`qsa.py:187-190`）；`get_kv_cache_spec()` 用 `vllm_config.cache_config.block_size` 建 `FullAttentionSpec`（`qsa.py:543-551`）→ block_size **不是** 16，而是被 `_align_hybrid_block_size` 抬到 **400**：日志 `[interface.py:1096] Setting attention block size to 400 tokens to ensure that attention page size is >= mamba page size`（`/public-flash/jinghao/qwen3.8-flash/08-profiling-noprefix-20261120/logs/service-graph-18080-20261120T080652Z.log:536`，8 个 rank 全有）。`[src]`；代码在 `vllm/platforms/interface.py:939 / 1046 / 1086-1099`，默认值 `vllm/config/cache.py:72 DEFAULT_BLOCK_SIZE=16` 被覆盖。
- 主 cache 张量布局 `[num_blocks, num_kv_heads, block_size, 2*head_size]`（`vllm/v1/attention/backends/flash_attn.py:1197`）；`forward_qsa` 与父类 `do_kv_cache_update` 都用同一句话拆 K/V：`kv_cache.transpose(1,2).split(head_size, dim=-1)`（`qsa.py:297`、`flash_attn.py:1449-1452`）→ `key_cache/value_cache` 形状 `[num_blocks, block_size, num_kv_heads, head_dim]`。
- 本 case（TP8）数值：`num_kv_heads=1`（`qsa.py:396` `max(1, 2//8)`）、`block_size=400`、`head_dim=256` →
  `kv_cache = [n_blocks, 1, 400, 512]` bf16；`k_cache = [n_blocks, 400, 1, 256]`，步长 `stride(0)=400*512=204800`、`stride(1)=512`、`stride(2)=512`（kv_heads=1 时 token/head 步长相同）→ **同一 token 的 K、V 相邻（各 512 B），合计 1 KB 连续**。`[derived]`
- block table：`[max_num_reqs=32, max_num_blocks_per_req]` int32（`v1/worker/block_table.py:78-82`），宽 = `cdiv(max_model_len, block_size)` 再向上对齐；编译期常量实测为 **168**（TTIR `dense<168>` 与 `min(page, 167)`）：`cdiv(65536,400)=164` → 对齐到 168。`[derived]`
- kernel 语义：索引是**请求内逻辑 token 位置**（不是物理槽位）→ `logical_page = token // PAGE_SIZE`、`page_offset = token % PAGE_SIZE`、`physical_page = block_table[request, logical_page]`；`valid = physical_page ∈ [0, num_cache_blocks)`；`logical_page` 先被 `min(·, PAGE_TABLE_WIDTH-1)` 夹住（`ops/qsa.py:116-134`）。`num_cache_blocks = k_cache.shape[0]`、`num_requests = block_table.shape[0]`（`:721-726`）。

### 1.5 plugin patch 的注入点与强制项

文件：`/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qwen4_exp_qsa_metax.py`（219 行；`patches/__init__.py` 的 `_DEFERRED_PATCH_MODULES` 延迟安装，`ensure_patches()` 触发模块级 `apply()`）。`[src]`

| 注入点 | 做法 | 强制/覆盖 | 动机（patch 自述 + 本次算术校验） |
|---|---|---|---|
| `qsa_indexer._prefill_logits` | 整体替换为 `_metax_prefill_logits`（`:39-99`） | `TILE_R=16`、`STAGES=1`、`num_warps=4`、`BLOCK_N=64`、`K_TILES=16`，按新 TILE_R 重算 grid | vLLM 原值 `TILE_R=64, STAGES=2` → smem 102400 B > C550 的 65536 B |
| `qsa_indexer._qsa_mqa_paged_uniform_kernel` | `_StagesOneKernel` 包装 launch + `warmup`（`:102-121`） | 追加 `STAGES=1` | 同上 smem |
| 同上 kernel 源码 | `_pad_uniform_kernel_heads`（`:162-182`）用 `_unsafe_update_src` 改 `NUM_HEADS_PADDED = max(16, next_pow2(NUM_HEADS))` | N 维 ≥16 | MACA MMA 拒绝 N=4（`tm/tn and tk not meet condition`）；靠已有 head mask + reshape-sum 保持 logits 不变 |
| **`qsa_attn._qsa_sparse_paged_gqa_splitk_kernel`** | `_PadBlockMKernel` 包装 **launch 与 warmup**（`:123-159`、`:204-206`） | `BLOCK_M = max(16, BLOCK_M)`、`BLOCK_N = min(32, BLOCK_N)`、`num_stages=1`、**并重算 `NUM_TILES = cdiv(PAGE_TABLE_WIDTH*PAGE_SIZE, 新BLOCK_N)`** | ① `BLOCK_M = next_pow2(GROUP_SIZE) = next_pow2(3) = 4` → MMA M=4 非法，必须 ≥16；② smem 上限 64 KiB：`BM=16, BN=64, HD=256` 需 72 KiB（patch 注释原话），故 BN 封顶 32 |

**注意**：`NUM_TILES` 的重算是 patch 的正确性关键——kernel 的 tile 循环上界写成 `min(NUM_TILES, ...)`，若不重算，BN 从 64 降到 32 后只剩一半列被处理（会静默算错）。patch 用 `PAGE_TABLE_WIDTH*PAGE_SIZE`（= 168×400 = 67200）作上界，比真实 `TOPK=2051` 大得多，因此**永远不截断**，只影响编译期常量（2100）。`[src + derived]`

### 1.6 为什么 prefill（q_len=2048）落到 `num_splits=1`

三层原因，全部来自公式而非经验 `[derived]`：
1. `target_splits` 由 `base_programs = num_rows × num_kv_heads` 查表：本例 `2048×1=2048`，落 `else` 分支 → `target_splits=1`。表里给大 split 的格子都在 `bp ≤ 512`（以及 sm120/sm90 表），而 2048-token chunk 的 `bp` 至少 2048。**换言之以本部署（tp 后每 rank 1 个 kv head）而言，chunk ≥ 513 token 时 prefill 永远 split=1。**
2. `num_splits = min(target_splits, num_tiles)`，`num_tiles=33` 不构成限制。
3. decode 侧用同一公式交叉验证：`num_rows=4` → `bp=4 ≤ 24` → `(BN=32, target_splits=64, warps=4)`、`num_tiles=cdiv(2051,32)=65`、`num_splits=min(64,65)=64` → **grid `[4,1,64]`**，与 trace 完全一致 `[trace]`。这条交叉验证同时确认了 `selection_width=2051`、`kv_heads=1`、以及"走默认分支（非 sm90/sm120 表）"三个关键假设。

### 1.7 smem / 寄存器 / occupancy 的预算来源（含编译产物实证）

Triton 编译缓存（`/root/.triton/cache`，来自 11-20 的 profiling 运行）里 `_qsa_sparse_paged_gqa_splitk_kernel` 有 20 个变体。prefill 命中的那个（目录 `K7M7LZAF…`）元数据：`num_warps=2, num_stages=1, shared=40960, warp_size=64, target={backend:maca, arch:80}`。`[src]`

**(a) smem = 40960 B 的构成**（`[derived]`，与 ttgir 的 `local_alloc` 一一对应）：

    Q  tile  tensor<16x256xbf16>  = 16*256*2   =  8192 B   (ttgir: ttg.local_alloc %query)
    K  tile  tensor<256x32xbf16>  = 256*32*2   = 16384 B   (ttgir: %keys)
    V  tile  tensor<32x256xbf16>  = 32*256*2   = 16384 B   (ttgir: %values)
                                        total = 40960 B   ✔ 与 kernel 元数据 shared 完全一致

patch 注释里的 72 KiB 也对得上：`BM=16, BN=64, stages=1` → `8192 + 2*(64*256*2) = 73728 B = 72 KiB > 65536`（这就是 BN 必须 ≤32 的硬约束；`BN=32, stages=2` 同样 73728 B 越界 → stages 必须 1）。`[derived]`

**(b) 256 reg/thread 的来源**（`[trace]` 报 256；下面的分解是 `[derived]` 算术）：

    acc      16x256 fp32 = 4096 floats → 4096/128 = 32 reg/thread
    K tile   256x32 bf16 = 8192 halves → 4096 words/128 = 32
    V tile   32x256 bf16 = 8192 halves → 32
    scores/P 16x32 fp32  = 512          →  4
    数据寄存器合计 ≈ 104/thread，其余为地址/掩码/流水临时量

128 线程 × 256 reg = 32768 reg/块；LLIR 里 `alloca` 只有 1 处（未见大面积 spill farm），所以 256 更像**打满寄存器上限**而非溢出。`[derived；spill 结论待编译器报告/microbench 确认]`

**(c) occupancy 6% 的来源**（`[derived]`）：

    smem 上限 65536 B / 每次占用 40960 B = 1 块/AP   ← 决定性约束（2 块要 81920 B）
    线程/块 = num_warps(2) × warp_size(64) = 128
    若 maxThreads/AP = 2048 → 128/2048 = 6.25%  ≈ trace 的 6%

配套证据：trace 的 `block [128,1,1]` 与 `num_warps=2 × warp_size=64` 完全一致（`driver.py:267` 用 `64*num_warps` 作 blockDim）。**结论：kernel 被 smem 限死为"1 块/SM + 128 线程"，SM 上同时只有 2 个 warp，任何同步/长延迟都没有第二个块可填。** `[unknown: maxThreads/AP 与 AP 数（C550 规格/设备属性）本轮未取；容器与宿主都没有 mc-smi，也不允许起 GPU 上下文；上一轮记录里的"104 SM"无出处，本文按参数化处理]`
---

## 2. 瓶颈机制判断（可证伪）

### 2.1 先用算术排除两个常见解释

单次调用（1 个 QSA 层、1 个 rank、2048-token chunk、valid_count≈2051）`[derived]`：

| 量 | 算式 | 值 |
|---|---|---|
| program 数 | `rows × kv_heads × splits` = 2048×1×1 | 2048 |
| 每 program tile 数 | `⌈2051/32⌉` | 65 |
| 每 tile MMA | `2 × (16×32×256)` | 524288 FLOP |
| **padded** FLOP/次 | `2048×65×524288` | **6.98e10** |
| 有效 FLOP/次（3/16 行有用） | `2048×65×2×(3×32×256)×2` | 1.31e10 |
| **padded 吞吐 @33.5 ms** | `6.98e10/33.5 ms` | **2.08 TFLOP/s** |
| 有效吞吐 @33.5 ms | | 0.39 TFLOP/s |
| 每 tile K+V 字节 | `2×256×32×2` | 32768 B |
| 每 program 字节 | `65×33024` | 2.15 MB |
| 每 call 字节 | `2048×2.15 MB` | **4.40 GB** |
| 唯一 KV（8192 前缀，K+V，1 kv head） | `8192×256×2×2` | 8.39 MB |
| 逻辑冗余度 | 4.40 GB / 8.39 MB | **≈524×** |
| 若全走 HBM 的等效带宽 | `4.40 GB / 33.5 ms` | **131 GB/s** |

→ **既不是 MMA 峰值问题（2 TFLOPS ≪ 峰值），也不是 HBM 带宽问题（131 GB/s ≪ 峰值）**。这是"延迟/占用/指令效率"型瓶颈，而不是"算力/带宽"型。

### 2.2 五个可证伪假设

**H1（occupancy/延迟暴露，主假设）**：smem 限死 1 块/AP、仅 2 warp/AP，`num_stages=1` 使 K/V 载入与 `tl.dot` 之间只能靠 barrier 串行；每 tile 的三级指针链（`logical_token` → `block_table[req,page]` → `k_cache[page,off,d]`）是**依赖链**，无法跨迭代预取。
- 可推导量：每 tile 依赖链 ≈ 3 次全局访存（各 ~600–1000 cycle）+ 2 次 smem 往返 + 2 次 MMA ≈ **2000–4000 cycle ≈ 1.3–2.7 µs**（按 1.5 GHz）。
- 预测：`time ≈ programs_per_AP × tiles × 1.3–2.7 µs` → 1280 tile/AP × 2 µs ≈ **2.6 ms**（比 33.5 ms 低一个数量级）。
- 判别：microbench 的 **tile 斜率**。若实测斜率 ≈1–3 µs/tile → H1 成立而 33.5 ms 属 trace 归因问题（H3）；若 ≈25 µs/tile → H1 被推翻，转 H2/H4。

**H2（每 tile 有效成本异常，最需要解释的现象）**：把 33.5 ms 摊到 tile 上 = `33.5 ms / (2048×65/AP)`；即使按 AP=104 也是 **≈25 µs / 32-token tile**（≈40k cycle），比 H1 的理论链长高 **20–40×**。可能成因（均可被 microbench 分离）：
 (a) 2-byte/标量化的 gather 降级（K tile 的连续轴在 dim-0；若 layout 选择不佳会退化成大量窄访存）；
 (b) 每迭代的 `convert_layout`/smem 往返 + barrier 在"只有 1 块 + 2 warp"下无重叠；
 (c) exp2/`tl.where` 掩码在 fp32 上的长依赖；
 (d) 寄存器打满导致指令级并行被压到极低（无 spill 但调度窗口被占满）。
- 判别：`valid_count` 扫描（0/1/2/4/8/16/32/65）+ 变体扫描。**若"1 tile/程序"的成本 ≈ "65 tile/程序"的成本，则瓶颈是每 program 的固定开销（启动/prologue），结论完全反转**：应优先减少 program 数、增大每 program 工作量（V4）。

**H3（trace 归因伪影）**：`median 31.6–33.5 ms` 而 `p95 67.8 / max 68.0 ≈ 2× median`，呈明显 2 倍结构；且 trace 里该 kernel 记为 360 次/rank，结构上应为 `12 层 × 16 chunk = 192` 次/rank。二者都提示**可能有调用被计成两段、或不同 specialization 被合并统计**。若成立，"72.1% 设备时间"这一前提需重测。
- 判别：microbench 复现（H3 成立则 production 配置给出 ≪33.5 ms，如 1–3 ms）；以及在服务里用 `torch.cuda.Event` 包 12 层 QSA 调用做端到端计时（不走 profiler）。

**H4（M 维 5.33× 浪费 → 结构性上限）**：`BLOCK_M=16` 而 `GROUP_SIZE=3`，`warpsPerCTA=[2,1]` 把 16 行劈给 2 个 warp → **warp0 承担 head0-2（有效）+5 行填充，warp1 承担 8–15 行（全填充、纯废算）**。即使 H1/H2 修好，这条把 MMA 效率锁在 3/16 = 18.75%。
- 可推导量：编译产物 `#mma = #ttg.maca_mma<{versionMajor=2, warpsPerCTA=[2,1], elementsMNK=[1,1,4]}>`、`#blocked1 = sizePerThread=[8,1], threadsPerWarp=[32,2]`。
- 判别：把 `GROUP_SIZE` 人为改成 16 跑一次 microbench（数值不等价，仅测效率天花板）→ 若时间基本不变，说明瓶颈不在 MMA/M 维（H4 不是当前主因，但仍是修好 H1/H2 之后的下道墙）。

**H5（负载不均/尾部）**：行间 `valid_count` 从 `min(pos+1, 2051)` 到 2051 变化（chunk 1 三角、chunk 2+ 近似满额）；1 块/AP 时尾部一块 ≈65 tile。grid 有 2048/AP≈20 波，均值化较好，**预期次要**；只有在 V4 把 program 数降到 128–256 后才变成主要风险。

### 2.3 结论式判断（供 §5 决策）

- 优先级：**先证伪 H3（trace 归因）与 H2（每 tile 成本），再谈 H1/H4**。若 microbench 复现不出 33.5 ms，"72% 热点"这个前提本身要重写；若复现了，§2.2 的斜率/扫描会直接指出该往 V1/V2（占用与流）还是 V4（结构）走。
- 唯一能从源码确定的结构性事实：**prefill 每 program 只有 3 个有效 M 行、每 AP 只有 1 块 2 warp、且 `num_stages=1` 无法流水**。三点合起来足以解释"效率极低"，但不足以定量解释 33.5 ms。

---

## 3. 候选变体（按机制区分）

> 约束：vLLM 源码只读；所有改动落在 plugin 侧（包装 launch / 包装 host 函数 / 新增 plugin 内 Triton 核）。
> 硬约束：smem ≤ **65536 B**；MACA MMA 要求 `M ≥ 16` 且 `N ≥ 16`；`BLOCK_M=16` 已由 patch 固定；`num_stages=1` 是 smem 逼出来的（BN=32/stages=2 也要 73728 B）。

### V1 — `num_warps` 2 → 4 / 8（最便宜，先做）
- **精确改动点**：`qwen4_exp_qsa_metax.py` 的 `_PadBlockMKernel._patched()` 里加 `kwargs["num_warps"] = N`（`num_warps` 是 launch kwarg 而非 kernel 参数；launch 与 `warmup` 两条路径都覆盖，`:129-159`）。
- **机制**：不改变 smem（仍 1 块/AP），但每 AP 常驻 warp 数 2 → 4/8（occupancy 6.25% → 12.5%/25%），在 `tl.dot`/barrier/长延迟期间有别的 warp 可调度；同时每线程数据寄存器需求按 1/warps 下降（acc 32 → 16 → 8 reg/thread），缓解 H2(d)。
- **风险**：`warpsPerCTA` 会变成 `[4,1]/[8,1]` → 16 行分给 4/8 个 warp（每 warp 4/2 行），若 MACA MMA 指令要求单 warp 覆盖 M≥16 会编译失败或退化为重复计算；softmax 的 `tl.max(axis=1)`（沿 BLOCK_N）不需要跨 warp 归约（每 warp 独占整行），不会引入新的 reduce。数值期望**逐位一致**（tile 顺序与舍入点不变）。
- **decode 影响**：decode 走 `bp≤24` 分支（`num_warps=4`）；无条件强制会改到 decode。必须按 `NUM_SPLITS==1` 或 `num_rows > 阈值` 条件化。
- **验证**：microbench（V1 列）→ 数值 vs oracle ≤2e-2、vs current ≤1e-3（或逐位）→ 服务 S1/S2 → decode TPOT 守护。

### V2 — `BLOCK_N` 32 → 16（唯一能提高 blocks/SM 的旋钮）
- **精确改动点**：`_PadBlockMKernel._patched()` 里 `new_bn = min(16, block_n)`（同时把 `NUM_TILES` 重算成 `cdiv(168*400,16)=4200`，仍远大于真实上界 129，不截断）。
- **机制**：smem `8192 + 2*(16*256*2) = 24576 B` → **2 块/AP**（49152 ≤ 65536）→ occupancy 6.25% → 12.5%，第二块能与第一块交错填延迟；tile 数 65 → 129，每 tile K/V 字节减半（16 KB），单次依赖链等待变短。
- **风险**：tile 数翻倍 → index/block-table 载入翻倍（每 tile 2×16×4 B，可忽略）；`N=16` 是 MACA 最小合法 N，若后端拆成两次 N=8 得不偿失；online-softmax 的求和顺序随 tile 边界改变 → 与 current 差 ~1e-3（**必须**用 oracle，不能逐位比）。
- **decode 影响**：decode 本就 `BLOCK_N=32`，条件化后不受影响。
- **验证**：同 V1；另用 `--sweep-tiles` 看斜率是否随 BN 变化（判别 H2(a)）。

### V3 — `num_splits` 1 → 2/4/8（**必须 host 级包装**，预期收益弱但成本低）
- **精确改动点**：不能只包 kernel（`num_splits==1` 时 host 传的是 `partial_output=out` 占位，kernel 里 `NUM_SPLITS==1` 分支整段编译掉，`ops/qsa.py:677-691`）。需在 plugin 里**复制一份 `qsa_sparse_paged_attention`**（`:594-758`）并 monkeypatch `vllm.models.qwen4_exp.nvidia.ops.qsa.qsa_sparse_paged_attention`——`forward_qsa` 是函数内 `from .ops.qsa import ...`（`qsa.py:316`），替换模块属性即生效，无需改 vLLM。
- **机制**：把每 program 的 65 个 tile 串行链切成 `num_splits` 段；grid 2048 → 8192/16384。**注意：AP 内仍是 1 块（smem 不变），occupancy 不提高**，收益只能来自（i）负载不均/尾部（H5）与（ii）更短依赖链让调度器更易交错相邻块。按 §2.1 算术预期 **≤10–20%**，除非 H2 主因确实是"单块内 65 次串行依赖"。
- **风险**：多分配 `num_splits×2048×3×257×4 B`（split=4 时 ≈25 MB）的 fp32 workspace（**每次调用新分配**，allocator 抖动）+ 一次 merge launch（grid 2048×3，几乎免费）；数值：log2 域加权合并 + bf16 舍入点变化 → 期望 ~1e-3，**必须逐层 oracle**。
- **验证**：microbench 里直接手写 split 路径（脚本已含 partial 分配 + merge 调用）；服务 A/B 只在与 V1/V2 组合后再试。

### V4 —（结构级）把 M 维从"3 个 Q head"换成"多 token × 3 head"，共享 K/V tile + 逐 query 选择掩码
- **精确改动点**：**新增 plugin 内 Triton kernel**（新文件 `patches/qsa_prefill_pack.py`），在包装后的 `qsa_sparse_paged_attention` 的 prefill 分支（`num_splits==1 and rows ≥ 512`）替换实现。program 轴改为 `(token_group, kv_head)`，`TG`（每程序 token 数，取 8/16）→ `M = TG × 3`（补到 32/64）；K/V tile 取该组 token 的**选择并集**（相邻 token 的 4-token 微块集合高度重叠），逐 query 用位图（每 query 512 bit 覆盖 512 个压缩块）生成 `(M, BLOCK_N)` 合法性掩码，再走现有 online softmax + gate。
- **机制**：M 利用率 3/16 = 18.75% → 24/32 = 75%（TG=8）或 48/64 = 75%（TG=16）；K/V 载入摊薄 TG 倍 → 4.40 GB/次 → ~0.55 GB（TG=8）。同时压掉 H4 与 H2 的访存侧。
- **风险**：① 需**证明**"并集 ⊇ 每个 query 的选择集"（天然成立）+ 掩码/因果正确（易错，必须 oracle）；② grid 缩到 2048/TG = 128–256 program，若 AP 数接近 100 则只有 1–2.5 波，**尾部风险大增**（需 CTAs 分层或 TG 自适应）；③ 位图构造多一个 kernel（2048×64 B = 128 KB，可忽略）；④ 选择串是"块升序 + 因果尾"，尾 3 个 token 不在位图里 → 需单独处理 `COMPRESS_RATIO-1` 列；⑤ 工作量最大（估 1–2 天 + 精度门禁）。
- **decode 影响**：不碰（按 `rows` 条件化）。
- **验证**：先 microbench 版（不等价于生产选择器，只验证吞吐/数值），再整模逐层 oracle（attention 输出 → logprob ≤0.02 口径），最后 S1/S2/S3。

### V5 — 兜底/诊断项（不作为主方案）
- **V5a `BLOCK_M=32`**：验证"更大 M 是否让 MMA 更省"（有效行仍 3，纯废算翻倍）→ 判别 H4 是否已成主因（预期变慢 2×；若几乎不变说明完全被延迟掩盖）。
- **V5b `num_warps=1`**（64 线程）：验证"跨 warp 竞争 vs 占用"取舍（预期变慢，作为斜率对照点）。
- **V5c 稠密核分支**：chunk 1（`seq ≤ 2048`，budget 不 binding，选择集 ≈ 全因果前缀）可用稠密 flash-attention 式核（MMA 全满）；但只覆盖 8192-token prompt 的 1/4 chunk，**收益上限 = 25% × QSA 份额**，属"顺手做"，需边界判定（`visible_blocks*4 ≥ 2048`）。

### 变体汇总表

| # | 机制 | 改动面 | 预期 | 主要风险 | 影响 decode | 数值口径 |
|---|---|---|---|---|---|---|
| V1 | occupancy 2→4/8 warp | plugin kwargs | 中（若 H1/H2d 主因） | MMA warp 布局 M/warp<16 | 需条件化 | 期望逐位一致 |
| V2 | blocks/SM 1→2（smem 减半） | plugin kwargs | 中高 | N=16 被拆、求和顺序变 | 需条件化 | oracle，~1e-3 |
| V3 | 切串行链 + 负载均衡 | host 包装 + workspace | 低（≤20%） | 分配抖动、fp32 归约顺序 | 需条件化 | oracle，~1e-3 |
| V4 | M 维打包 token，共享 KV | 新 kernel | 高（若 H2 内存侧主因） | 掩码正确性、波数不足 | 不碰 | oracle + 逐层 |
| V5 | 诊断/稠密分支 | 同上 | 诊断 or ≤25% | — | 不碰 | 同 V1 |
---

## 4. microbenchmark 设计

产物：`optimize/qsa_microbench.py`（本次只写脚本，**未执行**；已本地 `compile()` 语法检查通过，620 行。脚本在模块层 `import torch`，所以 `--help` 也需要在容器内跑）。

### 4.1 与真实调用的对齐（逐项来自源码）

| 输入 | 构造 | 依据 |
|---|---|---|
| `q` | `[2048, 3, 256]` bf16 | TP8：`num_heads = 24//8 = 3`（`qsa.py:384`）、`head_dim=256`（config） |
| `kv_cache` | `[n_blocks, 1, 400, 512]` bf16 → `transpose(1,2).split(256,-1)` 得 `[n,400,1,256]` | `k_cache.shape[2]=num_kv_heads=1`（`qsa.py:396`）、`block_size=400`（日志 `interface.py:1096`）、布局 `flash_attn.py:1197`、拆分语句 `qsa.py:297` |
| `logical_indices` | `[2048, 2052]` int32，前 2051 列为 token id（升序、每 4 个连续），尾列 = valid_count | `packed_output_width = 2051+1`（`indexer_qsa.py:186-196`）、展开结构（`ops/qsa_indexer.py:245-276`） |
| `block_table` | `[1, 168]` int32，恒等映射；`>= n_blocks` 处填 -1 | 宽 168（TTIR `dense<168>`）、语义（`ops/qsa.py:116-134`） |
| `token_to_req` | `[2048]` int32 全 0 | `forward_qsa` 传 `side_metadata.token_to_req` |
| `output_gate` | `[2048, 3, 256]` bf16 | `qsa.py:329`（gate 恒存在） |
| 选择模式 | `block`（默认，chunk 2+：512 个压缩块散在 `[0,pos]`，每块 4 token）/ `dense`（chunk 1：连续前缀）/ `ramp`（三角） | `expand` 语义 |

kernel 契约标量（与生产完全一致）：`TOPK=2051`、`PAGE_SIZE=400`、`PAGE_TABLE_WIDTH=168`、`GROUP_SIZE=3`、`HEAD_DIM=256`、`NUM_QUERY_HEADS=3`、`BLOCK_M=16`、`BLOCK_N=32`、`NUM_SPLITS=1`、`num_warps=2`、`num_stages=1`、`NUM_TILES=cdiv(168*400,32)=2100`。

### 4.2 脚本要回答的 6 个问题

1. **复现性（判 H3）**：`--mode current` 走真实 host 路径 `ops.qsa_sparse_paged_attention()`（含 plugin patch），中位数是否 ≈33.5 ms？若 ≪，则 trace 归因有伪影。
2. **每 tile 边际成本（判 H1/H2）**：`--sweep-tiles`，把 `valid_count` 设为 `0,1,2,4,8,16,32,65`，对"tile 数 vs 时间"做线性拟合 → **斜率 = 每 tile 成本**，截距 = 每 program 固定开销。这是本设计最关键的一项。
3. **单变量扫描（喂 §5）**：`num_warps ∈ {1,2,4,8}` × `BLOCK_N ∈ {16,32}` × `num_stages ∈ {1,2}`（超 65536 B 的组合直接跳过并打印理由）× `num_splits ∈ {1,2,4}`（split>1 时脚本自己分配 fp32 partial + 调 merge）。
4. **数值对照**：每种配置输出 `max_abs_diff / mean_abs_diff`（对 fp32 gather oracle），并单独输出 `vs current` 的差；gate 前的 bf16 舍入差异会被 oracle 吸收。
5. **decode 回归探针**：`--decode` 跑 `rows=4, splits=64, BN=32, warps=4`，与 trace 的 0.19 ms 对照，确保任何 knob 不误伤 decode。
6. **稳定性**：`--iters/--warmup`（默认 100/20），先热身；报告 median/p95/max，建议 3 次重复。

### 4.3 容器内运行方式（GPU 空闲时；**本轮未跑**）

    # 0) 拷进容器（只写容器内 /tmp，不动 /opt）
    docker cp qsa_microbench.py qwen3.8-flash:/tmp/qsa_microbench.py

    # 1) 冒烟：只建张量 + 打印 dispatch 与 smem 预算，不做计时
    docker exec -e CUDA_VISIBLE_DEVICES=0 qwen3.8-flash \
      python /tmp/qsa_microbench.py --dry-run

    # 2) 生产配置复现（判 H3）+ tile 斜率（判 H1/H2）
    docker exec -e CUDA_VISIBLE_DEVICES=0 qwen3.8-flash \
      python /tmp/qsa_microbench.py --mode current --sweep-tiles

    # 3) 单变量扫描（约 10–15 min；每配置 100 iter）
    docker exec -e CUDA_VISIBLE_DEVICES=0 qwen3.8-flash \
      python /tmp/qsa_microbench.py --mode sweep --iters 100

    # 4) decode 探针
    docker exec -e CUDA_VISIBLE_DEVICES=0 qwen3.8-flash \
      python /tmp/qsa_microbench.py --decode

前置条件：单卡空闲（容器内无 mc-smi，用"无 vLLM 进程 + 无其他容器占卡"判断）。脚本自身会调 `ensure_patches()` 安装 metax patch（否则 `BLOCK_M=4` 直接编译失败），并在 `--dry-run` 里断言 `_select_config(2048,1,True,2051,False) == (64, 2, 33, 1)`——一旦 vLLM 升级导致派发表变动会立刻报错，而不是给出误导数据。

---

## 5. 实验顺序、停止条件与回退点

**Step 0（先做，半天内可出结论）— 复现与归因**
- 跑 `--mode current --sweep-tiles`。
- 判据 A：若 production 配置中位数 **≤ 5 ms** → H3（trace 归因伪影）成立，"72.1%"前提作废 → **停止 kernel 侧调参**，改为在服务内用 Event 计时重建 prefill 预算（并回写 README 证据链）。回退点：不改任何代码。
- 判据 B：若复现出 **20–40 ms** → 用斜率把 H1 vs H2 分开：斜率 ≈1–3 µs/tile 说明主要是"每 program 固定/软件开销"（转 V1/V2）；斜率 ≥10 µs/tile 说明是每 tile 的真实病态（V2/V4 优先，并抓一次 `mcfatbin` 反汇编确认 gather 是否被降级）。

**Step 1 — microbench 单变量（半天）**
- 顺序：`num_warps`（V1）→ `BLOCK_N=16`（V2）→ `num_splits`（V3，仅当前两者组合仍有余量时）。
- **接受条件**：中位数改进 ≥10% 且 p95 不恶化；`max_abs_diff`(vs oracle) ≤2e-2 且 (vs current) ≤1e-2；无编译失败/无 smem 越界。
- **停止条件**：连续两个旋钮改进 <5% → 停止参数级，转 V4 立项评估（单独写 op 记录）。
- **回退点**：每旋钮独立环境变量开关（如 `VLLM_FL_QSA_PREFILL_WARPS=4`、`..._BLOCK_N=16`、`..._SPLITS=4`），默认关闭；服务侧回退 = 清环境变量重启，不改代码。

**Step 2 — 服务内 A/B（S1 为主，S2 复核）**
- 配置同冻结契约（TP8、`--no-enable-prefix-caching`、`max-num-batched-tokens 2048`、FULL_DECODE_ONLY、端口 18080），baseline/candidate 各 3 轮取中位数，**不挂 profiler**。
- **接受条件**：S1 TTFT mean 改进 ≥5%（若 kernel 真降 2×，按 72% 份额应带来 ≈+40% prefill 吞吐，TTFT 改进应显著 >5%）；S2 不退化 >2%。
- **停止条件**：microbench 有改进但服务无改进（<2%）连续 2 轮 → 说明 prefill 真实瓶颈不在该 kernel（回到 Step 0 判据 A 路线），撤下候选。
- **回退点**：`start-model.sh` 不动，开关走环境变量；回退 = unset + 重启（<3 min）。

**Step 3 — mixed/decode 守护（S3）**
- 守护指标：S3 TTFT/TPOT/output 吞吐、decode-only TPOT、每卡显存、同 prompt 输出一致性 / logprob 差 ≤0.02。
- **接受/回退**：任一守护指标退化 >2% 或 logprob 越界 → 立即回退候选并记录到 `op-*.md`；decode（`bp≤24` 分支）必须逐位不受影响（V1/V2 都要按 `num_rows` 条件化）。

**Step 4 — 只有 Step 1–3 全绿且仍有 ≥20% 余量，才立项 V4**（新 kernel，独立 op 记录 + 逐层 oracle + 波数/尾部评估）。

---

## 6. 缺口（unknown）与建议补测

1. **AP 数 与 maxThreads/AP**：容器与宿主都没有 `mc-smi`；上一轮"104 SM"无出处。影响 §2 的波数/斜率换算（结论对 AP∈[64,128] 不敏感，已参数化）。补测：空闲卡上 `torch.cuda.get_device_properties(0)`（一次，无需整模）。
2. **33.5 ms 的可复现性**：见 Step 0 判据 A。
3. **trace 里 360 次/rank vs 结构上的 192 次/rank**：需重数一次 trace（profiler 重复归因？不同 specialization 合并？）。这直接影响"72.1%"的分母。
4. **`num_stages` 在 MACA 后端是否真作软件流水**：patch 强制 1 只是为 smem；kernel 元数据里有 `"pipeline": "basic"` 字段，stages=1 时等价关闭流水，需 microbench 的 BN=16/stages=2 组合验证。
5. **是否存在寄存器 spill**：编译缓存 LLIR 里 `alloca` 仅 1 处，但缺 `n_regs/n_spills` 字段；建议后续在容器内对 `mcfatbin` 跑一次 `mc-objdump`/编译器报告（只读文件，不占 GPU）。
6. **`valid_count` 的真实分布**：由 indexer top-k 决定，属数据相关；microbench 用 `block/dense/ramp` 三种模式覆盖，真实分布需 dump 一次 prefill 的 `topk_indices_buffer[:,-1]`（需一次 GPU 运行，本轮未做）。
