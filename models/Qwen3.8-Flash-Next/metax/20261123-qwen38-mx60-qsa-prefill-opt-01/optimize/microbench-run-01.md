# QSA microbench 执行记录（2026-11-23，host mx-60）

- 容器: `qwen3.8-flash-opt-20261123`（服务 18080 保持运行、全程未发请求；GPU0 仅本 microbench 上下文 746 MiB）
- GPU: MetaX C550 #0，host network；跑前 48454/65536 MiB used（其余 7 卡为服务 worker）
- 栈: vLLM 0.32.0 / torch 2.10.0+metax3.9.0.8 / triton 3.6.0 / MACA 3.9.0.31；plugin metax patches 由 `ensure_patches()` 安装
- 脚本 sha256: `9caec1c071354fe182db7cf839bf2c03cf9337fba2ba99a509c7d0ee279aa1cf`（620 行）
- oracle 修复副本 sha256: `83949a9bc7bfdbc2966f946a4239d989041942147e5db4c735c5a9b81ce66199`（仅把 `reference()` 里 `k_cache[ph,po,:,:]` / `v_cache[...]` 加 `.squeeze(2)`，原脚本 einsum 3/4 维不匹配无法跑 oracle；计时逻辑未改）

## 1. dry-run
- `real _select_config(2048, 1, True, 2051, False) = (64, 2, 33, 1)` → **断言通过**，与真实派发表一致。
- shapes 全部符合预期: q (2048,3,256) bf16；kv_cache (128,1,400,512)；indices (2048,2052) int32；block_table (1,168)；valid_count=2051。
- smoke call OK out absmax=3.677e-3。
- smem 预算: BM=16/BN=16/st1=24576 B (2 blocks/AP)，BN=16/st2=40960 (1)，BN=32/st1=40960 (1)，BN=32/st2=73728 OVER。

## 2. 判据 A：production 配置复现
| 项 | 值 |
|---|---|
| current median | **65.999 / 66.006 ms**（两次独立进程，100 iter，warmup 20） |
| current p95 | 66.100 ms |
| 上一轮 trace | 33.5 ms（p95 67.8 / max 68.0） |
| 比值 | **1.97×**（microbench 是本 trace 中位数的 2.0 倍；与本 trace 的 p95 67.8 ms 几乎相等） |

结论：**不满足判据 A 的“≤5 ms”**；kernel 在“2048 token 全满 valid_count=2051”下真实成本 ~66 ms，不存在“trace 把 1–3 ms 记成 33.5 ms”的强伪影。但 66 ms ≈ 2×33.5 ms，且 trace p95≈2×median，仍提示 trace 侧存在 2 倍计数/半工作量口径问题（H3 弱形式），建议服务内 Event 计时复核。

## 3. 每 tile 边际成本（--sweep-tiles，BN=32 生产配置）
| valid_count | tiles | median_ms | p95_ms |
|---|---|---|---|
| 0 | 0 | 0.284 | 0.286 |
| 1 | 1 | 1.437 | 1.445 |
| 2 | 1 | 1.437 | 1.446 |
| 4 | 1 | 1.438 | 1.447 |
| 8 | 1 | 1.440 | 1.448 |
| 16 | 1 | 1.441 | 1.450 |
| 32 | 1 | 1.447 | 1.459 |
| 48 | 2 | 2.423 | 2.433 |
| 65 | 3 | 3.440 | 3.451 |

线性拟合：**slope = 1.0319 ms / tile-step（整 grid 2048 program），intercept = 0.382 ms**。
- 第一个 tile 的增量 ≈1.15 ms，之后每 tile ≈1.03 ms → **成本几乎纯线性走在 tile 上，固定/launch 开销只有 0.38 ms**。
- 即“每 program 固定开销主导”被否定（H1 固定项剔除）；H2（每 tile 真实成本异常）成立：若 AP≈104，则每 program 每 32-token tile ≈ 1.03 ms / (2048/104 waves) ≈ **52 µs/tile**，比 H1 估的 1.3–2.7 µs 高 20–40×。
- 按此线性外推 65 tiles → 67.45 ms，与实测 66.0 ms 一致。

## 4. 变体扫描（--mode sweep，100 iter，单变量；oracle=fp32 gather）
按 median 升序（只列未失败/未 SKIP 的关键行，完整表见 sweep.log / sweep.json）：

| BM | BN | warps | stages | splits | median_ms | p95_ms | smem_B | oracle_max | vs current |
|---|---|---|---|---|---|---|---|---|---|
| 16 | 16 | 2 | 1 | 1 | **6.353** | 6.390 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 2 | 1 | 2 | 6.640 | 6.694 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 2 | 1 | 4 | 6.646 | 6.695 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 2 | 1 | 8 | 6.797 | 6.847 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 4 | 1 | 1 | 7.012 | 7.025 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 4 | 1 | 2 | 6.956 | 6.981 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 8 | 1 | 1 | 13.873 | 13.888 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 1 | 2 | 2 | 59.809 | 59.997 | 40960 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 1 | 1 | 1 | 20.319 | 20.417 | 24576 | 3.05e-05 | 3.05e-05 |
| 16 | 16 | 2 | 2 | 1 | 39.420 | 39.767 | 40960 | 3.05e-05 | 3.05e-05 |
| **16** | **32** | **2** | **1** | **1** | **65.931** | **66.028** | 40960 | 3.05e-05 | **0.0（=current，逐位一致）** |
| 16 | 32 | 4 | 1 | 1 | 55.954 | 56.097 | 40960 | 3.05e-05 | 0.0 |
| 16 | 32 | 8 | 1 | 1 | 68.643 | 68.804 | 40960 | 3.05e-05 | 0.0 |
| 16 | 32 | 1 | 1 | 1 | 109.968 | 110.823 | 40960 | 3.05e-05 | 0.0 |

（BN=32 + stages=2 的 16 个组合全部 SKIP：smem 73728 B > 65536；**无编译失败**，全部组合可编译可运行。）

### 最优 2–3 个变体（vs current=65.93–66.01 ms）
1. **BN=16 / warps=2 / stages=1 / splits=1**：**6.353 ms（重复验证 6.379 ms）**，p95 6.390/6.423 ms → **加速 10.37×**（相对 33.5 ms trace 为 5.27×）。
2. BN=16 / warps=2 / stages=1 / splits=2：6.640 ms，p95 6.694 → 9.93×。
3. BN=16 / warps=4 / stages=1 / splits=1：7.012 ms（重复 7.044），p95 7.025 → 9.40×。

数值：所有变体 oracle max_abs_diff = 3.05e-05（bf16 输出量级 ~3.7e-3，≈2 ulp），vs current BN=32 逐位一致时为 0.0；BN=16 因 tile 边界改变求和顺序，差异 3.05e-05，**远低于判据的 2e-2/1e-2 门槛**。

## 5. decode 回归探针
- `_select_config(4,1,False,2051) = (32,4,65,64)` → grid [4,1,64]，与 trace 一致。
- median **0.259 ms**，p95 0.268 ms（trace 0.19 ms；不同计时口径，1.36×）。
- oracle max_abs_diff 3.05e-05，mean 1.08e-06。
- BN=16 变更若按 `num_rows`/prefill 条件化，不影响 decode 形态。

## 6. 结论与建议
- **判据 A 不触发**：66 ms 真实可复现（两次 66.0、sweep 内 65.93），kernel 确是重成本；33.5 ms 疑为 2 倍计数或半工作量口径，需服务内 Event 计时复核，但不能按“≪5 ms 伪影”处理。
- **H1 固定开销说被否定，H2 成立**：成本 ∝ tile 数，BN=32 时 1.03 ms/tile-step（≈52 µs/program-tile）。
- **BN=32→16 是本轮最大杠杆：10.4×（66.0→6.35 ms），且只改 plugin 一个 kwarg + NUM_TILES 重算**；stages=2 因 smem 越界/性能更差被排除；warps>2 无益（4/8 略差）；splits>1 稳定但略慢（6.64 vs 6.35）。
- **建议进服务 A/B 的变体：BN=16 + warps=2 + stages=1 + splits=1（仅 prefill 条件化，decode 保持 BN=32）**。预期若 QSA 在 prefill 占 72%，则 TTFT 有数量级潜力，S1 必须做；风险点是 BN=16 的 MACA N=16 路径在真实（非随机）选择串/真实 KV 布局下的稳定性，以及 plugin 的 NUM_TILES=cdiv(168*400,16)=4200 重算必须与 patch 同步。
- 未做：服务内 Event 计时、真实 valid_count 分布 dump、mcfatbin 反汇编（时间预算）。绝对 ms 均来自 GPU0 单卡、100 iter 中位数。

## 7. 文件
- dry-run.log / current.log / sweep-tiles.log / sweep.log / sweep.json / confirm-best.log / confirm-best.json / decode.log
- mx-smi-before.log / mx-smi-after.log / commands.log
