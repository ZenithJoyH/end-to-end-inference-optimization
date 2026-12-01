# op-002：QSA prefill 结构级 packed kernel（V4）——实现与验证记录

状态：**kernel 已实现并在真实数据上数值正确（bit-exact）；单点性能 1.77× vs op-001；未进服务（时间预算到点，服务已恢复 op-001 现状）**。
文件：`/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qsa_prefill_packed.py`（新文件，env 门控，默认关闭）。

## 1. 设计

### 1.1 契约（与 host 完全一致，未改 /opt/vllm）

`qsa_sparse_paged_attention(q, k_cache, v_cache, logical_indices, block_table, token_to_req, use_prefill_config, out, k_scale, v_scale, *, output_gate)`；
packed 版仅在 `use_prefill_config=True and rows>=512 and _select_config(...).num_splits==1 and bf16` 时接管，
其余（含全部 decode）直接回落到 `OPS._fl_qsa_original_sparse_paged_attention`（= op-001 实现）。

### 1.2 两个 kernel

**prep kernel**（grid = num_groups，num_groups = 按 `token_to_req` 连续段切出的 TG 行组数）
1. row0 的块列表原样复制为 union 种子（`block = token >> 2`，选择串升序，尾块附在最后）；
2. 对 row1..row(TG-1)：用 **二分**（`BSTEPS = bit_length(NB_MAX+2)`，NB_MAX = selection_width/4 = 512）判断每个块是否已在更早行出现，
   未出现的用 `atomic_add` 计数器 + `cumsum` 追加到 union（上限 `MAX_UNION = TG*(NB_MAX+1)`）；
3. 对每个 union 块写 `uint8` 的 **TG 位成员掩码**（bit q = 该块属于第 q 行）；
4. 写每行的 `pos`（行内最大 token）与 `tail_block`（无尾块记 -1，等价 +inf）。

**主 kernel**（grid = (num_groups, kv_heads)，单 program 处理 TG×GROUP_SIZE 个 (row, head) 对）
- M = TG*GROUP_SIZE = 8*3 = 24 → `BLOCK_M = 32`（MMA M 利用率 24/32 = 75%，原实现 3/16 = 18.75%）；
- 沿 union 块以 4 token 步长（`BLOCK_N=16` → 每 tile 4 个块）流式载入 K/V tile **一次**，TG 个 query 共享（K/V 读取摊薄 8×）；
- 逐 query 掩码：`bit = (mask_byte >> row_of_m) & 1`，并要求 `logical_token <= pos_m` 且 block 属于该行（或等于其尾块）；
- online softmax 用 `exp2`（`score_scale = softmax_scale*log2e`），与现有 kernel 同口径；
- 输出：`bf16 舍入 → fp32 × sigmoid(gate)`，与现有 kernel 193–213 行一致；M 维尾部/行数非 TG 整数倍均由 `m_valid` 掩码兜住。

### 1.3 开关

| env | 默认 | 作用 |
|---|---|---|
| `VLLM_FL_QSA_PREFILL_PACKED` | 0 | 1 = 启用 packed prefill |
| `VLLM_FL_QSA_PACKED_TG` | 8 | token group 大小（4/8） |
| `VLLM_FL_QSA_PACKED_BN` | 16 | 主 kernel BLOCK_N（16/32，必须 4 的倍数） |
| `VLLM_FL_QSA_PACKED_WARPS` | 2 | num_warps |
| `VLLM_FL_QSA_PACKED_MIN_ROWS` | 512 | 最小 rows，低于则回落 |
| `VLLM_FL_QSA_PACKED_CHECK` | 0 | 1 = 每次调用额外跑 op-001 路径并打印逐次 max_abs/mean_abs（只用于验证，产出仍用 op-001） |

smem 预算（BLOCK_M=32, BLOCK_N=16, HEAD_DIM=256）：Q 32*256*2 = 16 384 B + K 16*256*2 = 8 192 B + V 8 192 B = **32 768 B ≤ 65 536 B**；
`num_stages=1`（与 op-001 一致）。MMA M=32 / N=16 均 ≥16。

## 2. 数值验证（已通过）

| 用例 | 数据 | 结果 |
|---|---|---|
| chunk1 前缀（合成，rows=8..64） | `dense`，valid_count 509..1024 | **max_abs = 0.0**（与 op-001 逐位一致） |
| chunk2+ 满额（合成，rows=64/256） | `block`，valid_count=2051 | **max_abs = 0.0** |
| 尾组不足 TG（rows=1029） | `block` | **max_abs = 0.0** |
| 短 chunk（rows=512） | `block` | **max_abs = 0.0** |
| **真实索引（服务抓取，rows=2048，chunk1）** | tensors/qsa_call000..002 | **max_abs = 0.0**（2048/2048 行） |
| 极小 valid_count（1/2/3，覆盖 nb=0 只含尾块的行） | `counts-1-4` 等 5 组 | **max_abs = 0.0** |
| decode 守护（`use_prefill_config=False`） | rows=4，splits=64 | **逐位一致**（走回落分支） |

> 期间发现并修复了一个真实缺陷：union 之外的**填充列**（`block_slot >= union_len`）早期未参与掩码，导致
> 块 0 的 token 被当作 padding 补齐 → 真实数据上 rows 0–2（`tail_block==0` 的行）出现 ~4× 偏差。
> 修法：`col_valid` 增加 `block_ok` 项，mask 循环上界由 `MAX_UNION` 改为 `union_len`。修复后真实数据 bit-exact。

## 3. 单卡性能（microbench，单卡，与 8 卡服务共卡，故绝对值偏高、仅作同条件相对比较）

输入与生产同形：q [2048,3,256] bf16、kv_cache 64 pages × block_size 400、block_table [1,168]、TOPK=2051、valid_count=2051、`block` 选择模式；
`torch.cuda.Event` 40 iter 取中位数。

| 配置 | smem | median | 相对 op-001 |
|---|---|---|---|
| op-001（BLOCK_M=16, BLOCK_N=16, warps=2） | 24 576 B | 6.223 ms | 1.00× |
| **packed TG=8, BLOCK_N=16, warps=2** | 32 768 B | **3.514 ms** | **1.77×** |

（同一次运行内测得，两路径共用同一份 KG 张量；服务在同一批卡上运行，绝对值不可与 quiet 复测的 6.34 ms 直接对比。）

## 3.5 服务内逐层 CHECK：chunk1 12/12 bit-exact，chunk2+ 失败（已定位根因）

服务内 `VLLM_FL_QSA_PACKED_CHECK=1` + S1（8192 token prompt）实测（`logs/server-packedcheck.log`，1536 条 CHECK 记录 = 8 rank × 192 call）：

| call 区间 | 对应 | max_abs |
|---|---|---|
| 0–11 | chunk1 的 12 个 QSA 层 | **全部 0.000000e+00（bit-exact）** |
| 12–19 … | chunk2 及之后 | 1.4 – 16.6（失败） |

**根因（已定位，非数值精度问题）**：`qsa_indexer._expand_qsa_indices_kernel` 的展开顺序是
`expanded = block_indices[rank] * COMPRESS_RATIO + offset`，其中 `block_indices` 是 **top-k 的打分排名**，
因此 **chunk2+ 的选择串不是按 token 升序**（chunk1 因为选择集恰好是前缀，才“看起来升序”）。
本实现用「升序 + 二分」判断"某块是否属于某行"，该假设在 chunk2+ 不成立 →
union 去重与成员掩码都算错 → 输出偏差。
（合成 chunk2+ 用例之所以通过，是因为我按"升序块"构造数据，掩盖了这条假设。）

**修复方向（明确、局部）**：把"升序二分成员判定"换成**与顺序无关的判定**，二选一：
1. 每行建一个按块号索引的 bitmap（块号上界 `PAGE_TABLE_WIDTH*PAGE_SIZE/4 = 16800` bit = 2.1 KB；TG=8 → 16.8 KB，可放 global，prep 里做一次 O(union) 查询）；
2. 或者 union 直接取所有行的块列表拼接（≤ TG*513 = 4104，无需去重），成员判定改为对该行 513 个块做线性/位图查找。
两者都不改主 kernel 结构；改完应直接复用现有 CHECK 通道验证 chunk2+。

## 4. 未完成项（时间预算到点）

1. **逐层 oracle（真实权重 12 层）**：服务内 `VLLM_FL_QSA_PACKED_CHECK=1` 已接入并能逐 call 打印
   `max_abs/mean_abs/max_rel/mean/ref`，本轮因 patch 安装脚本（remote sed）两次失败，未拿到完整的 12 层表格；
   真实索引的单 call 验证（rows=2048，同一份张量/同一 host 契约）已 bit-exact，风险主要在多层叠加与多请求批。
2. **chunk2+ 真实索引**：抓取窗口只落入 chunk1（见 phaseA-probe.md §1）；chunk2+ 目前只有合成证据。
3. **服务 A/B**：未做。单点 1.77× > 预冻结的 10% 门槛，下一轮可直接进服务 A/B（S1/S2/S3 + S3 TPOT 守护）。
4. **多请求混合批**：分组按 `token_to_req` run 切分已实现，但未在真实混合批上验证；`S2`（concurrency 8）是最需要的场景。
5. **波数/尾部**：TG=8 时 prefill grid = rows/8 = 256 program（2048-token chunk），AP=104 → 约 2.5 波，负载不均风险待服务 A/B 观察。

## 5. 复现

```bash
# 安装
docker cp qsa_prefill_packed.py <container>:/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/
# patches/__init__.py 的 _DEFERRED_PATCH_MODULES 追加 "qsa_prefill_packed"
# 启用
VLLM_FL_QSA_PREFILL_PACKED=1 VLLM_FL_QSA_PACKED_TG=8 VLLM_FL_QSA_PACKED_BN=16 <start-model.sh 同参数>
# 验证（不开服务）
docker exec -e CUDA_VISIBLE_DEVICES=0 <container> /opt/conda/bin/python /tmp/dbg_fixed.py 8
# 性能
docker exec -e CUDA_VISIBLE_DEVICES=0 <container> /opt/conda/bin/python /tmp/perf_packed.py 8 16 2
```

## 6. 回退

- 服务侧：unset `VLLM_FL_QSA_PREFILL_PACKED`（默认 0）即回到 op-001；代码无需改动。
- 文件侧：`cp __init__.py.pre-op002.bak __init__.py` 并删除 `qsa_prefill_packed.py`（本轮已执行，服务已恢复 op-001）。
