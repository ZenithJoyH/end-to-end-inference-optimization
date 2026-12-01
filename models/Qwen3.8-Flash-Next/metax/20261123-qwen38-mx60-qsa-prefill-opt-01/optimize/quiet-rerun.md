# QSA prefill splitk microbench — 静默复测（服务停止，GPU0 独占）

- 时间：2026-11-23 14:37–15:00（Asia/Shanghai）
- Host：mx-60；容器：qwen3.8-flash-opt-20261123（快照镜像 qwen3.8-flash-opt-snapshot:20261123）；host network
- GPU：MetaX C550 #0（CUDA_VISIBLE_DEVICES=0），其余 7 卡空载；跑前 8 卡均 858/65536 MiB（服务已停）
- 栈：torch 2.10.0+metax3.9.0.8 / triton 3.6.0 / MACA 3.9.0.31
- 脚本：/tmp/qsa_microbench.py，sha256 ce8b52751b30e120aaeb21825bc9b4913e69bdd114aed8a826c82f719d864e9a
  （= 本地 optimize/qsa_microbench.py 的 oracle 修复版；修复只动 `reference()` 的 squeeze，计时逻辑未改）
- 远端产物：analysis/microbench/quiet/{current-r1..3.log, sweep-r1..3.{log,json}, decode-r1.log, driver.log}；
  analysis/op-bn16/{compile-time.log, compile_time.py}

## 0. 静默条件（剔除共卡干扰）

| 检查 | 值 |
|---|---|
| 停服对象 | 容器内 pid 27（vllm.entrypoints.cli.main serve，start_ticks 835301611，13:39:01 启动） |
| 停服方式 | SIGTERM（kill 27），20 s 后无 vllm 进程残留 |
| 停服前日志 sha256 | server.log = 7af3b2bd554107930eabc5d41754eb87cb9f055033ceecf32af3e899b07c7e25（3181 行，停服后 d8c6fabe…） |
| 停服后显存 | 8 卡全部 858/65536 MiB，mx-smi "no process found" |
| 独占性 | 复测期间无其他进程在该容器的 GPU0 上运行（microbench 单进程，import_setup 16.6–16.7 s 为固定开销） |

> 与上一轮 microbench 的差别：上一轮服务仍在 18080 运行、GPU0 只做单卡 microbench，属于"同卡共载"；本轮服务完全停止。

## 1. 判据 A：production 配置（BM16/BN32/warps2/stages1）复现

各 100 iter、warmup 20，3 次独立进程：

| rep | median (ms) | p95 (ms) | max (ms) | oracle max_abs |
|---|---|---|---|---|
| r1 | 65.935 | 66.020 | 66.058 | 3.0518e-05 |
| r2 | 65.912 | 65.994 | 66.031 | 3.0518e-05 |
| r3 | 65.951 | 66.040 | 66.070 | 3.0518e-05 |
| **median of medians** | **65.935** | 66.020 | — | — |

结论：与上一轮（65.93 ms）**一致到 0.03%**；静默条件下 production 配置仍是 **65.9 ms**，不是共卡造成的伪影。
（上一轮 trace 记录的 33.5 ms 与此差距 2×，仍按"trace 口径/半工作量"处理，见 optimize/microbench-run-01.md §2。）

## 2. 变体扫描（单变量，3 次独立进程）

| BM | BN | warps | stages | splits | smem (B) | blocks/AP | r1 median | r2 median | r3 median | median | p95 (r1) | oracle max_abs | vs production |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16 | **16** | **2** | 1 | 1 | 24576 | 2 | 6.337 | 6.343 | 6.344 | **6.342** | 6.365 | 3.052e-05 | **10.39×** |
| 16 | 16 | 4 | 1 | 1 | 24576 | 2 | 6.996 | 7.004 | 6.998 | 6.999 | 7.009 | 3.052e-05 | 9.42× |
| 16 | 32 | 2 | 1 | 1 | 40960 | 1 | 65.848 | 65.934 | 65.864 | 65.864 | 65.933 | 3.052e-05 | 1.00×（=production） |
| 16 | 32 | 4 | 1 | 1 | 40960 | 1 | 55.895 | 55.909 | 55.878 | 55.895 | 56.024 | 3.052e-05 | 1.18× |

- **10× 关系稳定成立**：3 次独立进程的 BN16/warps2 分别为 6.337 / 6.343 / 6.344 ms，离散度 0.11%；
  相对 production（65.9 ms）的比例 10.39 / 10.39 / 10.39。
- BN16 + warps4 比 warps2 慢 10%（6.999 vs 6.342）→ 保持 warps2。
- BN32 各 warp 组合依旧 55.9–65.9 ms，与上一轮一致（上一轮 55.95 / 65.93），未出现新的更优点。
- 机制仍是 **smem ≤ 32768 B → 2 blocks/AP**：24576 B vs 40960 B。Triton 编译产物元数据实测
  `shared=24576 B num_warps=2`（BN16）与 `shared=40960 B num_warps=2`（BN32），与公式一致。
- 数值：BN16 与 BN32 的 oracle max_abs 都是 3.0518e-05，BN16 vs BN32 直接逐元素差 `vs_cur_max=3.052e-05`
  （与各自对 fp32 oracle 的误差同量级，即 bf16 舍入量级，不是分歧）。

## 3. 编译耗时（冷 Triton cache，独立进程）

| 配置 | smem | 冷 cache 首次 launch（含 JIT 编译） | 稳态 median |
|---|---|---|---|
| BN16 warps2 | 24576 B | 1.76 s | 6.342 ms |
| BN16 warps4 | 24576 B | 1.66 s | 6.998 ms |
| BN32 warps2 | 40960 B | 2.02 s | 65.960 ms |
| BN32 warps4 | 40960 B | 2.15 s | 55.912 ms |

BN16 的 JIT 编译**不比 BN32 贵**（1.76 s vs 2.02 s）；不存在编译时间回退风险。

## 4. decode 分支（split-K，splits=64）未受影响

`--decode`：`_select_config(4, kv_heads=1, prefill=False, cols=2051) = (32, 4, 65, 64)`，
wrapper 保持 BN=32 / NUM_TILES=2100 / smem 40960 B；median 0.257 ms、p95 0.264 ms、oracle max_abs 3.0518e-05。
（服务内 A/B 会再用 S3 的 TPOT 守护确认。）

## 5. 结论

1. **静默复测确认 10.4× 成立且高度可重复**（6.342 ms vs 65.935 ms，3×3 独立进程）。
2. 生效条件是 smem 24576 B（2 blocks/AP），warps 必须保持 2；stages=2 或 warps=4 都会吃掉收益。
3. production 配置的 65.9 ms 与共卡无关，可以放心把它当作 kernel 侧基线。
4. 因此值得把这个 10× 在**服务内**兑现：prefill 每 2048-token chunk 省 ~60 ms，S1（4×8192）约 16 个 chunk。
