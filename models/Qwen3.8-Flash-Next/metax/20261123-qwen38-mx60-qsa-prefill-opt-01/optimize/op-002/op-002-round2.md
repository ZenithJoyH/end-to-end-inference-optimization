# op-002 round2：崩溃定位 + 边界守卫 + TG 重扫（2026-11-23 18:30）

## 1. 崩溃复现结论

round1 的 A/B 崩溃（`Worker_TP2: CUDA error: an illegal memory access`，S1 warmup 的 chunk2 步）**在加入边界守卫后不再复现**：

| 场景（graph 模式，packed TG=8/BN16，守卫版） | 结果 |
|---|---|
| S2（4096/8 c8 n8） | completed 正常、health=200、无 fault、packed 全程生效（2400 条 TRACE） |
| S1（8192/8 c2 n4） | 正常、health=200、无 fault |
| S3（1024/1024 c8 n8） | 正常、health=200、无 fault |

即 round1 的越界最可能来自**未做 clamp 的索引/计数路径**（padding 行的 count 列或 token 垃圾值把 block id / 位图 word 推到缓冲外），
加守卫后该路径被夹住。TRACE 记录的批型（8 个 rank 全部）：

```
rows=2048 groups=256 tg=8 max_union=4104 nb_words=525 req_runs=1 run_sizes[min/max]=2048/2048 gs_tail=[2024,2032,2040] gz_tail=[8,8,8]
union_len min/max/mean = 2/512/257 (bound 4104)   # chunk1
```

## 2. 新增守卫与 fail-safe

1. `_row_meta` 里对 `valid_count` 夹到 `[0, NB_MAX*R + R-1]`，`nb` 夹到 `[0, NB_MAX]`，`tail_count` 夹到 `[0, R-1]`，`tail_block` 夹到 `[0, NB_WORDS*32-1]`；
2. prep 里每个 `block id` 再夹一次到 `[0, NB_WORDS*32-1]`（位图索引绝不越界）；
3. union 追加时 `mask = is_new & (slot < MAX_UNION)`，即使上界估错也不会写出 `union_blocks`；
4. scratch 缓冲改为**按形状缓存复用**（`_SCRATCH`，每次只 `zero_()` 需要的三个小张量），不再每调用新建 4.3 MB 大块，消除异步 alloc/free 抖动；
5. 新增 `VLLM_FL_QSA_PACKED_TRACE=N`：前 N 次调用打印批型（rows/groups/tg/max_union/nb_words/req_runs/run 尺寸/gs/gz 尾部）与 `union_len min/max/mean`，用于崩溃定位不依赖 profiler。

## 3. TG / BLOCK_N 重扫（真实 chunk2 索引，rows=2048，生产形状；与 op-001 同 run 对比）

| 配置 | median | 相对 op-001 |
|---|---|---|
| op-001 BM16/BN16/warps2 | 6.007 ms | 1.00× |
| **TG=4 / BN=16 / warps=2** | **4.178 ms** | **1.44×** |
| TG=8 / BN=16 / warps=2 | 4.252 ms | 1.41× |
| TG=16 / BN=16 / warps=4 | 4.449 ms | 1.35× |
| TG=4 / BN=16 / warps=4 | 4.462 ms | 1.35× |
| TG=2 / BN=16 / warps=2 | 6.037 ms | 1.00× |
| 所有 BN=32 组合 | 7.0–46.2 ms | 0.13–0.86×（smem 8192+2×16384=40960 B → 1 block/AP） |

结论：BN=16 是硬性前提（BN=32 全部退化），**TG=4 最优（1.44×）**、TG=8 紧随（1.41×）；TG=2 因 M=6→16 浪费而无收益。
波数：TG=4 时 2048 行 → 512 program / 104 AP ≈ 5 波；TG=8 → 256 program ≈ 2.5 波（尾组风险更高），与实测 TG=4 略优一致。## 4. 数值与稳定性门禁

### 4.1 稳定性（graph 模式，守卫版 TG=8）

| 场景 | 结果 |
|---|---|
| S2（4096/8 c8 n8） | completed 正常、health=200、无 fault、packed 全程生效 |
| S1（8192/8 c2 n4） | 正常、health=200、无 fault |
| S3（1024/1024 c8 n8） | 正常、health=200、无 fault |

### 4.2 逐 call CHECK 全表（TG=4/BN16，真实权重，S1+S2）

- 覆盖：**2304 条 = 8 rank × 288 call**，call 0…287 全在表里（S1: 2 请求 × 4 chunk × 12 层 = 96；S2: 8 请求 × 2 chunk × 12 层 = 192），**无缺失、无崩溃**。
- chunk1（call 0–11）：**max_abs = 0、bit-exact（12/12 层）**。
- chunk2+（call 12–287）：max_abs 中位 ≈ 7.8e-3；聚合相对误差 `mean/ref` 最大 **5.7e-4（0.057%）**；
  但 **91/288 call 的 max_abs > 2e-2**、8/288 > 0.1，最坏 **0.31（call=229）** —— 即极少数元素存在真实偏差（不是 bf16 舍入级）。

→ **数值门禁未通过（max_abs 超 2e-2）**，因此**不进入服务 A/B**，本轮不把 packed 留作候选。

## 5. 结论：保留守卫、回退 op-001、不进入服务

1. **崩溃已解决**：守卫版在 graph 模式的 S1/S2/S3 全部稳定，health 保持 200；round1 的 illegal memory access 不再出现。
2. **剩余问题**：chunk2+ 少数元素 max_abs 最大 0.31（聚合相对误差仅 1e-4，说明是稀疏的个别行/head 偏差），
   需要按 (call, row, head) 定位是哪类行（候选：tail_block 边界行、valid_count 恰为 4 的倍数行、组内某行 union 缺块）。
   定位方法已具备：`VLLM_FL_QSA_PACKED_CHECK=1` 逐 call 记录 + `dbg_fixed.py` 可对单 call 逐行打印误差。
3. **TG 最优 = 4**（1.44×；TG=8 1.41×；BN=32 全部退化）。

## 6. 当前状态（收尾）

- 服务 18080 = **op-001（BLOCK_N=16）**，health=200、graph 7/7、显存与基线一致、推理正常；
- 容器 patch 目录已恢复 `__init__.py.pre-op002.bak`，packed 模块已从容器移除（副本在 `analysis/op-002/`）；
- 未进服务：packed 数值门禁未过（见 §4.2）。

## 7. 未关闭项 / 下一步

1. 定位 chunk2+ 的稀疏离群元素（建议：CHECK 里额外打印 per-row max 的 top-3 行号 + 这些行的 valid_count/tail_block/是否组内唯一行，1 小时内可定位）；
2. enforce_eager 模式未单独验证（本轮稳定性只在 graph 模式）；下次可加 `--enforce-eager` 复跑 S1/S2；
3. 修好数值后按 TG=4/BN16 做 CHECK 全量 → A/B（S1/S2/S3 + S3 TPOT 守护）。
## 8. 补充定位（18:55，离线，不改服务）

1. **多请求混合批**（模拟 S2 的 8 请求 × 256 行、chunk2 score-ranked；以及 2×1024 chunk3、1×2048 chunk2）：max_abs ≤ 8.7e-4、mean_abs ≤ 2.7e-5，**未复现 0.31 级离群**。
2. **union 重复项检查**（真实 chunk2 索引，TG=4，直接 launch prep kernel）：`groups_with_dups = 0/512, total_dups = 0`；union_len min/max/mean = 513/855/675.8。→ 排除“跨行 atomic 竞争导致 union 重复项”假设。
3. 因此 0.31 级离群**不是** union 构建错误，而是极稀疏（单元素级）数值偏差；下一步：CHECK 里对 ref/packed 直接 `argmax` 出 (row, head, dim) 与 `valid_count/tail_block`，再用 `dbg_fixed.py` 对同 call 重算，判断是掩码边界行还是 fp32 累积顺序放大。
