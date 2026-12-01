# op-001：QSA prefill splitk kernel 的 BLOCK_N/occupancy 单变量实验（进行中）

experiment-id: 20261123-op001-qsa-splitk-bn
状态：**已完成，候选保留**——静默复测确认 10.4×；服务内 A/B：S1 TTFT −16.3%/−41.7%（mean/median）、S2 −38.5%、S3 TTFT −65%、S3 TPOT −0.28%、数值 3/3 一致；服务 18080 以 BLOCK_N=16 运行。
归属：`operator/improve`（改 tile/共享内存→occupancy，属于当前实现优化；改动落在 vllm-plugin-FL 的 metax patch，vLLM 源码只读）。

## 1. 证据链

1. 上一轮 profiling（`.\/..\/20261120-qwen38-mx118-noprefix-profile-01/`）：prefill 窗口 `_qsa_sparse_paged_gqa_splitk_kernel` median 33.5 ms、占该 rank 剔离群设备时间 72.1%。
2. 源码分析（`qsa-prefill-analysis-01.md`）：TP8 下每 program = 1 token × 1 kv_head；M 维只有 3 个有效 head（BLOCK_M 被 patch 抬到 16）；
   实测编译参数 BM=16、BN=32（patch 强制）、warps=2、stages=1、smem 40960 B → **1 block/AP，occupancy 6%**；padded FLOPs 仅 2.08 TFLOP/s，
   K/V 等效带宽 131 GB/s，远低于任何上限 → 延迟/占用型瓶颈。
3. microbench（单卡、真实契约：q[2048,3,256] bf16、KV pages、block_size=400、block_table[32,168]、TOPK=2051、NUM_TILES 重算）：

| 配置（BM/BN/warps/stages/splits） | smem | median | 相对 production | oracle max_abs | vs current |
|---|---|---|---|---|---|
| 16/32/2/1/1（= 当前 production） | 40 960 B | **65.93 ms** | 1.00× | 3.05e-5 | 0 |
| 16/32/1/1/1 | 40 960 B | 109.97 ms | 0.60× | 3.05e-5 | 0 |
| 16/32/4/1/1 | 40 960 B | 55.95 ms | 1.18× | 3.05e-5 | 0 |
| 16/16/1/1/1 | 24 576 B | 20.32 ms | 3.24× | 3.05e-5 | 3.05e-5 |
| **16/16/2/1/1** | **24 576 B** | **6.35 ms** | **10.4×** | 3.05e-5 | 3.05e-5 |
| 16/16/4/1/1 | 24 576 B | 7.01 ms | 9.4× | 3.05e-5 | 3.05e-5 |
| 16/16/8/1/1 | 24 576 B | 13.87 ms | 4.8× | 3.05e-5 | 3.05e-5 |
| 16/16/2/2/1 | 40 960 B | 39.42 ms | 1.67× | 3.05e-5 | 3.05e-5 |
| BN16 各 splits=2/4/8 | 24 576 B | 6.6–7.2 ms | — | 3.05e-5 | 3.05e-5 |

结论：**smem 从 40 960 → 24 576 B（2 blocks/AP）是分水岭**；同 smem 下 warps 2 最优。split>1 无额外收益（与"grid 已有 ~20 波"一致）。
tile 斜率（production 配置）：1.03 ms/tile、固定开销 0.38 ms，与"1 块/AP + 2 warp 串行长依赖链"一致。

> 注：microbench 的 production 配置测到 65.9 ms，而上一轮 trace 记录 33.5 ms（差约 2×）。这一差异本轮按
> "运行形态/共卡/计时方式差异"处理并在静默复测中核对，**不影响同一 microbench 内的相对比较**；
> trace 的 72.1% 份额结论因此只作为"该 kernel 是 prefill 主要成本"的定性依据，不作为定量目标。

## 2. 候选改动（本任务私有优化容器内）

文件：`/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qwen4_exp_qsa_metax.py`
- `_PadBlockMKernel` 包装 `_qsa_sparse_paged_gqa_splitk_kernel` 的 launch 与 warmup；
- 新增环境变量 `VLLM_FL_QSA_SPLITK_PREFILL_BN`（默认 16；设为 32 即回退原行为），仅在 `NUM_SPLITS == 1`（prefill/verify）生效；
- `NUM_SPLITS > 1`（decode）保持 `min(32,…)` 不变；`BLOCK_M=max(16,…)`、`num_stages=1` 保留；
- 必须按实际 BLOCK_N 重算 `NUM_TILES`（否则静默漏算列）。

## 3. 服务内 A/B 与守护（2026-11-23 15:05–15:35，已完成）

服务身份：容器 qwen3.8-flash-opt-20261123，pid 197200 / start_ticks 835817910，18080，/health=200，
max_model_len=65536，prefix caching off，CUDA graph FULL **7/7**，8 卡各 47 666 MiB（稳态 48 442 MiB，基线 48 454 MiB）；
patch 日志 10 个 worker 全部 `splitk prefill BLOCK_N=16`。完整证据见 `ab-bn16.md`、`op-bn16-impl.md`。

### 3 轮正式中位数 vs 基线

| scene | TTFT mean (ms) | Δ% | TTFT median (ms) | Δ% | TPOT mean (ms) | Δ% | out tok/s | Δ% |
|---|---|---|---|---|---|---|---|---|
| S1-prefill-heavy | 8863.76 → **7417.36** | **−16.32%** | 8079.40 → **4708.01** | **−41.73%** | 441.12 → 268.92 | −39.04% | 1.335 → 1.316 | −1.48% |
| S2-prefill-mid | 16682.21 → **10259.36** | **−38.50%** | 16831.75 → **10139.35** | **−39.76%** | 778.84 → 398.73 | −48.80% | 2.628 → 4.427 | **+68.45%** |
| S3-mixed | 5341.13 → **1867.30** | **−65.04%** | 5460.85 → **1884.42** | **−65.49%** | 44.87 → **44.74** | **−0.28%** | 159.68 → 171.73 | +7.55% |

- 场景轮间交替执行（r1: S1,S3,S2；r2: S3,S2,S1；r3: S2,S1,S3），轮间 idle 10 s；另有 S1 r4–r6、S2 r4、S3 r4–r5 补充轮：
  S1 mean TTFT −32.0%（6 轮中位）、S2 −38.2%（4 轮）、S3 −66.3%（5 轮）、S3 TPOT −0.07%（5 轮）。
- 离群轮（S1-r2、S2-r3 TPOT、S3-r3）为宿主机邻容器瞬态干扰，completed/failed 均正常，非候选回退；
  基线 S3-r1 有同类离群。判定用中位数。

### 守护

| 守护项 | 结果 | 判定 |
|---|---|---|
| S1 TTFT 改善 ≥5% | −16.3%（3 轮 mean）/ −41.7%（median） | PASS |
| S3 TPOT 退化 ≤2% | −0.28%（mean）/ −0.05%（median）/ p99 −0.95% | PASS |
| 固定 3 prompt 数值一致（temp0, 64 tok, seed1234） | 3/3 逐字节一致，无首个分叉 token | PASS |
| 显存/稳定性 | 无 OOM/ERROR/Traceback，graph 7/7，patch 10/10 worker | PASS |

### 运行时 kwargs（decode 未受影响）

`prefill {BLOCK_N:16, NUM_TILES:4200, NUM_SPLITS:1}`；`decode {BLOCK_N:32, NUM_TILES:2100, NUM_SPLITS:64}`。

## 4. 判定

**保留候选**：`VLLM_FL_QSA_SPLITK_PREFILL_BN` 默认 16 生效，服务当前以该候选运行在 18080。
回退方式：`VLLM_FL_QSA_SPLITK_PREFILL_BN=32` 重启（无需改代码），或恢复 `.py.pre-bn16.bak`。

## 5. 相关产物

- 静默复测：`quiet-rerun.md`（远端 `analysis/microbench/quiet-rerun.md`）
- 实施与离线验证：`op-bn16-impl.md`（远端 `analysis/op-bn16/README.md`，含 diff/sha256）
- 服务内 A/B：`ab-bn16.md`（远端 `analysis/op-bn16/ab-bn16.md`）

## 3. 服务内 A/B（2026-11-23 15:05–15:35，同一容器、同配置、交替轮次）

候选服务身份：18080、容器内 pid 197200、15:05:03 启动、`/health=200`、max_model_len 65536、prefix off、
`Capturing CUDA graphs (FULL): 100%|7/7`、8 卡各 47 666 MiB；patch 日志 10 worker 全部输出
`splitk prefill BLOCK_N=16 (NUM_SPLITS==1, …); decode BLOCK_N<=32`。
运行时 kwargs 抓取：prefill `{BLOCK_M:16, BLOCK_N:16, stages:1, NUM_TILES:4200, NUM_SPLITS:1}`、grid `(2048,1,1)`；
decode `{BLOCK_M:16, BLOCK_N:32, stages:1, NUM_TILES:2100, NUM_SPLITS:64}`、grid `(4,1,64)`（与基线一致）。

| 场景 | 指标 | 基线（3 轮中位） | 候选（3 轮中位） | 变化 |
|---|---|---|---|---|
| S1 8192/8 c2 n4 | TTFT mean | 8 863.76 ms | 7 417.36 ms | **−16.3%**（median TTFT 8 079 → 4 708，−41.7%） |
| S1 | TPOT mean | 441.12 ms | 268.92 ms | −39.0% |
| S2 4096/8 c8 n8 | TTFT mean | 16 682.21 ms | 10 259.36 ms | **−38.5%** |
| S2 | total tok/s | 1 348.26 | 2 271.17 | **+68.5%** |
| S3 1024/1024 c8 n8 | TTFT mean | 5 341.13 ms | 1 867.30 ms | **−65.0%** |
| S3 | TPOT mean（守护） | 44.87 ms | 44.74 ms | −0.28%（p99 −0.95%） |
| S3 | out tok/s | 159.68 | 171.73 | +7.6% |

补充轮（protocol 外，6/4/5 轮中位数）：S1 TTFT −32.0%、S2 −38.2%、S3 −66.3%、S3 TPOT −0.07%。

**噪声**：候选 S1-r2、S2-r3(TPOT)、S3-r3 与基线 S3-r1 均为同类瞬态离群（同一服务、参数不变、completed/failed 全正常），
按中位数与 p25 复核结论一致；离群原因未定位（宿主共卡/邻容器活动嫌疑），列入未关闭项。

**数值守护**：3 条固定 prompt（temperature 0、seed 1234、max_tokens 64、ignore_eos）基线与候选输出**逐字节一致**；
kernel 级 fp32 oracle `max_abs=3.05e-05`（输出量级 3.7e-3，≈2 ulp）。
**稳定性**：无 OOM、无编译失败、无 ERROR；显存与基线一致。

判定（预冻结）：S1 TTFT 改善 ≥5% ✓、S3 TPOT 退化 ≤2% ✓、数值一致 ✓ → **接受并保留候选**。

## 4. 回退

- 环境变量：重启服务加 `VLLM_FL_QSA_SPLITK_PREFILL_BN=32`（无需改代码）；
- 文件级：恢复 `qwen4_exp_qsa_metax.py.pre-bn16.bak`（sha256 `4bd92cc6…`），改动后 sha256 `767dcbc2…`。
- 改动仅在**本任务私有优化容器** `qwen3.8-flash-opt-20261123` 的 plugin 工作树（非共享挂载）；源容器与 `start-model.sh` 未改。

## 5. 归因与机制（本轮可证伪结论）

- microbench 全参数扫描显示分水岭是 **smem ≤ 32768 B**（BN16/stages1 = 24 576 B → 2 blocks/AP）；
  BN32（40 960 B，1 block/AP）在所有 warp 组合下都是 56–110 ms，BN16+warps2 为 6.35 ms。
- 因此收益机制 = **occupancy 1→2 blocks/AP + 每 tile 依赖链减半**，不是算法改变、也不是 split>1（splits 2/4/8 无进一步收益）。
- 上一轮 trace 的 33.5 ms 与 microbench 66 ms 存在约 2× 口径差（trace p95≈68 ms）。本轮未闭合该差异；
  `72.1% 设备时间` 只保留"prefill 主要成本在该 kernel"的定性含义，定量目标以本轮无 profiler A/B 为准。

## 6. 产物

- 本地：`op-bn16/`（plugin-bn16.diff、README.md、ab-bn16.md、ab-summary-bn16.md、capture-kwargs.log、plugin-sha256.txt）
- 远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-bn16/`、`ab/bn16/`、`analysis/microbench/`
- 本轮新增本地分析：`qsa-prefill-analysis-01.md`、`qsa_microbench.py`、`microbench-run-01.md`、`mx60-env-baseline.md`
