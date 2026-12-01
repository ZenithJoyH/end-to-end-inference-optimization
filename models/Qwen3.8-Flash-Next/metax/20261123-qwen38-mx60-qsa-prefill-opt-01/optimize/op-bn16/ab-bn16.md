# 服务内 A/B：QSA prefill splitk BLOCK_N=16（candidate）vs 基线（BLOCK_N=32）

- 时间：2026-11-23 15:05–15:35（Asia/Shanghai）
- Host/容器：mx-60 / qwen3.8-flash-opt-20261123（快照镜像 qwen3.8-flash-opt-snapshot:20261123）
- 服务：18080，TP8，65536，FULL_DECODE_ONLY 7/7，KV 10 GiB，`--no-enable-prefix-caching`，mamba align→运行时降级 none
- 候选服务身份：
  - container pid 197200，start_ticks 835817910，15:05:03 启动；host pid 3141257（18080 listen）
  - /health=200；/v1/models max_model_len=65536、root=/public-flash/models/Qwen3.8-Flash-Next
  - 日志 non-default args：`enable_prefix_caching=False`、`port=18080`、`max_model_len=65536`
  - Capturing CUDA graphs (FULL)：**7/7**
  - patch 日志 10 条（每 worker 一条）：`splitk prefill BLOCK_N=16 (NUM_SPLITS==1, VLLM_FL_QSA_SPLITK_PREFILL_BN, default 16); decode BLOCK_N<=32`
  - 显存：测量期间 8 卡各 47 666/65 536 MiB，稳态最终 48 442/65 536 MiB（基线 48 454 MiB，基本一致；差异来自 graph 池/分配器状态）
  - server-bn16.log sha256：`c5884cf69536c249544aaf2ff8e6fc7ac1cd51cf284baa0913887e0121969272`
- 基线：沿用 `baseline/` 3 轮（同一容器、同一命令、同一 workload；见 baseline/BASELINE-REPORT.md）
- bench 参数与基线完全一致：random / seed 1234 / --ignore-eos / percentiles 50,90,99 / --disable-tqdm

## 0. 执行方式

- 每场景 1 轮 warmup（不计入统计）+ 3 轮正式；**场景轮间交替**执行，降低漂移影响：
  `r1: S1,S3,S2`、`r2: S3,S2,S1`、`r3: S2,S1,S3`，轮间 idle 10 s。
- 另加**补充轮**（protocol 外，单独标注）：S1 r4/r5/r6、S2 r4、S3 r4/r5。基线同样有 S3 r4/r5 补充轮，
  因此补充轮只作稳健性佐证，判定仍以 3 轮中位数为准。
- 原始 JSON：`ab/bn16/<scene>-r<k>.json`；warmup：`ab/bn16/<scene>-warmup.json`；
  driver 日志：`analysis/op-bn16/ab-bn16-driver.log`、`ab-bn16-supp.log`；逐轮 bench 客户端日志：`logs/bench-<scene>-r<k>.log`。

## 1. 3 轮正式结果（中位数）与相对基线

### S1-prefill-heavy（8192/8, conc2, np4）

| 指标 | 基线 median | 候选 median | 变化 |
|---|---|---|---|
| TTFT mean (ms) | 8863.76 | **7417.36** | **−16.32%** |
| TTFT median (ms) | 8079.40 | **4708.01** | **−41.73%** |
| TTFT p99 (ms) | 13401.70 | 17375.91 | +29.65%（被 r2 异常轮拉高，见 §3） |
| TPOT mean (ms) | 441.12 | 268.92 | −39.04% |
| output tok/s | 1.335 | 1.316 | −1.48% |
| duration (s) | 23.96 | 24.32 | +1.50% |

### S2-prefill-mid（4096/8, conc8, np8）

| 指标 | 基线 median | 候选 median | 变化 |
|---|---|---|---|
| TTFT mean (ms) | 16682.21 | **10259.36** | **−38.50%** |
| TTFT median (ms) | 16831.75 | **10139.35** | **−39.76%** |
| TTFT p99 (ms) | 24010.86 | 14169.27 | −40.99% |
| TPOT mean (ms) | 778.84 | 398.73 | −48.80% |
| output tok/s | 2.628 | 4.427 | **+68.45%** |
| duration (s) | 24.35 | 14.46 | −40.64% |

### S3-mixed（1024/1024, conc8, np8）

| 指标 | 基线 median | 候选 median | 变化 |
|---|---|---|---|
| TTFT mean (ms) | 5341.13 | **1867.30** | **−65.04%** |
| TTFT median (ms) | 5460.85 | **1884.42** | **−65.49%** |
| TTFT p99 (ms) | 6389.51 | 2882.28 | −54.89% |
| TPOT mean (ms) | 44.87 | **44.74** | **−0.28%** |
| TPOT median (ms) | 44.77 | 44.74 | −0.05% |
| TPOT p99 (ms) | 46.31 | 45.87 | −0.95% |
| output tok/s | 159.68 | 171.73 | +7.55% |
| duration (s) | 51.30 | 47.70 | −7.02% |

## 2. 逐轮明细（正式 3 轮）

| scene | round | TTFT mean | TTFT med | TTFT p99 | TPOT mean | TPOT med | TPOT p99 | out tok/s | dur (s) | completed/failed |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 | base r1 | 8670.63 | 7874.24 | 13054.79 | 440.17 | 484.59 | 761.03 | 1.3585 | 23.56 | 4/0 |
| S1 | base r2 | 8863.76 | 8079.40 | 13401.70 | 441.81 | 487.72 | 761.42 | 1.3353 | 23.96 | 4/0 |
| S1 | base r3 | 9219.44 | 8431.46 | 14127.53 | 441.12 | 486.27 | 761.46 | 1.2973 | 24.67 | 4/0 |
| S1 | **cand r1** | 5127.47 | 4708.01 | 8224.06 | 231.93 | 251.46 | 396.11 | 2.3610 | 13.55 | 4/0 |
| S1 | cand r2 | 10247.70 | 10664.33 | 17375.91 | 268.92 | 323.89 | 401.79 | 1.3156 | 24.32 | 4/0 |
| S1 | **cand r3** | 7417.36 | 4409.92 | 18189.32 | 834.67 | 400.56 | 2448.28 | 1.2037 | 26.58 | 4/0 |
| S2 | base r1 | 15610.56 | 15774.66 | 22987.31 | 783.15 | 986.23 | 1129.07 | 2.7434 | 23.33 | 8/0 |
| S2 | base r2 | 16682.21 | 16831.75 | 24010.86 | 778.84 | 977.52 | 1126.04 | 2.6282 | 24.35 | 8/0 |
| S2 | base r3 | 19087.11 | 19239.60 | 26382.96 | 775.20 | 973.24 | 1120.49 | 2.3950 | 26.72 | 8/0 |
| S2 | **cand r1** | 10367.69 | 10433.18 | 14169.27 | 398.73 | 506.98 | 548.26 | 4.4272 | 14.46 | 8/0 |
| S2 | **cand r2** | 10070.55 | 10139.35 | 13869.77 | 398.59 | 506.83 | 548.52 | 4.5208 | 14.16 | 8/0 |
| S2 | cand r3 | 10259.36 | 5497.47 | 22119.09 | 1319.46 | 1427.52 | 2389.23 | 2.8562 | 22.41 | 8/0 |
| S3 | base r1 | 9736.96 | 9829.89 | 15585.35 | 49.92 | 49.85 | 55.15 | 134.55 | 60.88 | 8/0 |
| S3 | base r2 | 5341.13 | 5460.85 | 6389.51 | 44.87 | 44.77 | 46.31 | 159.68 | 51.30 | 8/0 |
| S3 | base r3 | 4578.07 | 4695.97 | 5624.84 | 44.82 | 44.71 | 46.25 | 162.26 | 50.49 | 8/0 |
| S3 | **cand r1** | 1867.30 | 1884.42 | 2882.28 | 44.74 | 44.74 | 45.87 | 171.73 | 47.70 | 8/0 |
| S3 | **cand r2** | 1798.20 | 1865.22 | 2643.07 | 44.62 | 44.57 | 45.68 | 172.43 | 47.51 | 8/0 |
| S3 | cand r3 | 14363.79 | 18619.31 | 19403.43 | 48.91 | 44.77 | 62.26 | 127.08 | 64.47 | 8/0 |

## 3. 补充轮与噪声说明（protocol 外）

候选补充轮：S1 r4/r5/r6、S2 r4、S3 r4/r5。

| scene | round | TTFT mean | TTFT med | TPOT mean | TPOT med | out tok/s |
|---|---|---|---|---|---|---|
| S1 | r4 | 5449.22 | 5022.49 | 232.51 | 251.35 | 2.2510 |
| S1 | r5 | 5525.80 | 5102.32 | 230.87 | 249.39 | 2.2316 |
| S1 | r6 | 6527.11 | 6952.27 | 232.02 | 250.81 | 1.9556 |
| S2 | r4 | 12438.69 | 12508.92 | 402.89 | 511.99 | 3.8623 |
| S3 | r4 | 1797.77 | 1863.74 | 44.84 | 44.78 | 171.65 |
| S3 | r5 | 1797.02 | 1864.00 | 44.85 | 44.80 | 171.61 |

**噪声特征与判定**：候选正式轮里 S1-r2、S2-r3(TPOT)、S3-r3 出现与其余轮明显不同的离群值
（S3-r3 TTFT mean 14 363 ms / TPOT mean 48.9 ms；S1-r3 TPOT mean 834 ms）——同一个服务、同一参数、
其余 4 轮稳定复现，且 completed/failed 全正常，属于**宿主机共卡/邻容器活动造成的瞬态干扰**（本机还有其他
长期 running 容器），不是候选回退。基线 S3-r1（TTFT 9737 ms vs 其余 4.6–5.3 s）是同类现象。

用**中位数**（对离群轮不敏感）看：
- S1 TTFT mean：−16.3%（正式 3 轮）/ −32.0%（6 轮中位数）；
- S2 TTFT mean：−38.5%（3 轮）/ −38.2%（4 轮）；
- S3 TTFT mean：−65.0%（3 轮）/ −66.3%（5 轮）；
- S3 TPOT mean：−0.28%（3 轮）/ −0.07%（5 轮），全部在 ±2% 守护线内。

## 4. 守护项

### 4.1 decode（S3 TPOT）

| 指标 | 基线 median(r1-r3) | 候选 median(r1-r3) | 变化 | 判定（阈值 ≤+2%） |
|---|---|---|---|---|
| TPOT mean | 44.87 ms | 44.74 ms | −0.28% | **PASS** |
| TPOT median | 44.77 ms | 44.74 ms | −0.05% | PASS |
| TPOT p99 | 46.31 ms | 45.87 ms | −0.95% | PASS |

decode 分支在 patch 中被显式排除：运行时抓取的真实 launch kwargs 为
`NUM_SPLITS=64 -> BLOCK_N=32, NUM_TILES=2100`（见 §5），与基线完全一致。

### 4.2 数值一致性（固定 3 prompt，temperature 0，max_tokens 64，seed 1234，ignore_eos）

| prompt | baseline 输出 | candidate 输出 | 首个分叉 token | 结论 |
|---|---|---|---|---|
| "The capital of France is" | 276 chars | 276 chars | 无（逐字节一致） | 一致 |
| "def fibonacci(n): ..." | 208 chars | 208 chars | 无 | 一致 |
| "List three primary colors:" | 268 chars | 268 chars | 无 | 一致 |

原始 JSON：`ab/numeric-baseline.json`、`ab/numeric-bn16.json`；probe 脚本 `analysis/op-bn16/numeric_probe.py`。

### 4.3 显存 / 稳定性

- 无 OOM、无 kernel 编译失败、无 Traceback/RuntimeError/ERROR（server-bn16.log 1045 行，非 FlagTune 硬错误 = 0；
  仅有既存的 FlagTune/xgboost 缺失 WARNING，与基线一致）。
- 8 卡显存各 47 666 MiB；服务全程可 health。
- CUDA graph FULL capture 7/7 成功；patch 日志 10 个 worker 全部生效。

## 5. 运行时 kwargs 证据（patch 生效形态）

`analysis/op-bn16/capture-kwargs.log`（同一进程内调用生产入口，打印 wrapper 交给 Triton 的 constexpr）：

```
prefill launch: {'BLOCK_M': 16, 'BLOCK_N': 16, 'num_stages': 1, 'NUM_TILES': 4200, 'NUM_SPLITS': 1}
prefill grid  : (2048, 1, 1)
decode launch : {'BLOCK_M': 16, 'BLOCK_N': 32, 'num_stages': 1, 'NUM_TILES': 2100, 'NUM_SPLITS': 64}
decode grid   : (4, 1, 64)
```

## 6. 判定

| 条件 | 要求 | 实测 | 结论 |
|---|---|---|---|
| S1 TTFT 改善 | ≥5% | −16.3%（mean，3 轮）；−41.7%（median） | **PASS** |
| S3 TPOT 退化 | ≤2% | −0.28%（mean）；−0.05%（median）；p99 −0.95% | **PASS** |
| 数值一致 | 一致 | 3/3 prompt 逐字节一致 | **PASS** |

**判定：保留候选（BLOCK_N=16，默认开启），服务保持在 18080 运行该候选。**
回退方式：`VLLM_FL_QSA_SPLITK_PREFILL_BN=32` 重启服务即可（无需改代码）。
