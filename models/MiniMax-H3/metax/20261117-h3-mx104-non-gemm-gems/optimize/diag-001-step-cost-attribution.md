# diag-001：C2 与原路径 M 的阶段/逐步成本归因（只读复核 + 有界诊断）

本轮只做**归因诊断**，不产生新的优化候选、不改变 C2 源码/配置/精度结论。全部数值来自 opt004 已冻结的原件（`comparison-initfix` 的 6 条 measured 请求日志），并对"是否可用 profiler 做算子级归因"做了有界尝试（结果见第 5 节）。

## 1. 复核对象与证据

- C2：`integration004_FWcache_packedSiLU_NormRoPE_fullcoverage_initfix`，source manifest `46cc5ff4…`，config SHA `39bd…`
- M：原适配路径参照 `/opt/h3-nongemm/base` + FGV `af184e5`，config SHA `5121fc6e…`
- 日志：`results/opt004-20261118T021550Z-7cf66a/comparison-initfix/{candidate,reference}/measured-{1,2,3}/service-log-window-v2.log`
- 方法：解析 `[Profile] Rank 0` 的 `Level1_Log/Level2_Log` 计时项；`Run DiT` 是外层名（含 VAE/后处理），`Run Dit every step`/`infer_main` 为逐步项。所有样本保留，不做挑选。

## 2. 阶段级对比（rank0，秒）

| 阶段 | C2-1 | C2-2 | C2-3 | M-1 | M-2 | M-3 | C2−M |
|---|---:|---:|---:|---:|---:|---:|---:|
| Text Encoder | 0.25 | 0.20 | 0.25 | 0.07 | 0.07 | 0.07 | +0.15 |
| 29 步去噪合计 | 50.04 | 48.03 | 50.75 | 40.02 | 40.02 | 40.02 | **+8.0…+10.7** |
| Video VAE | 14.39 | 14.42 | 14.36 | 11.77 | 11.78 | 11.77 | **+2.59…+2.65** |
| Audio VAE | 0.33 | 0.33 | 0.33 | 0.22 | 0.22 | 0.22 | +0.11 |
| pipeline | 66.01 | 63.96 | 66.65 | 52.95 | 52.97 | 52.96 | +11.0…+13.7 |

M 三次几乎完全重合（去噪 40.02 三次相同、CV 0.16%），C2 三次在 63.96–66.65 之间波动。**C2 的方差本身来自下面的逐步瞬态，而不是稳态算子变慢。**

## 3. 逐 step 分解（关键发现）

C2 三次的 29 步（rank0 `infer_main`，秒）：

| 运行 | 第 1 步 | 异常 step | 其余步均值 | 29 步合计 |
|---|---:|---|---:|---:|
| C2-1 | 6.24 | 13/14/15 = 3.56/3.32/3.36 | 1.34 | 50.04 |
| C2-2 | 4.13 | 9/10/11 = 3.46/3.39/3.48 | 1.34 | 48.03 |
| C2-3 | 6.12 | 3/4/5 = 4.19/3.54/3.37 | 1.34 | 50.75 |
| M-1/2/3 | 1.38 | 无 | 1.38 | 40.02 |

结论：

1. **稳态单步 C2 = 1.34 s，M = 1.38 s，C2 反而快约 3%**（25 步约省 1.0 s）。所以不存在"某个算子每步都更慢"的稳态差距。
2. 去噪的 8–10.7 s 差额 ≈ **首步多做 2.8–4.9 s** + **一次 3 步连发的 ~2 s/步瞬态（约 +6 s）**。
3. 瞬态位置每次不同（3–5 / 9–11 / 13–15 步），**不是固定的模型阶段**，更像一次性初始化/分配/JIT 类事件，而不是某个 kernel 的吞吐问题。
4. 模型加载阶段的 25 个 warmup step 是 6.6 s 首步 + 0.61 s/步，与请求内 1.34 s/步差 2.2 倍；说明请求路径上另有约 0.7 s/步的开销来源（warmup 与请求的 shape/分支不完全可比，仅作为线索保留，未归因）。

## 4. 配置差异（排除了 offload/compile 解释）

C2 与 M 的 config 只有算子接入相关差异，**没有** offload/compile/graph 差异：

- 两者都：`cpu_offload=false`、`text_encoder_cpu_offload=false`、`vae_cpu_offload=false`、`use_compile=false`、`use_cuda_graph=false`、`offload_granularity=model`；
- C2 多出的全是 `fl_dispatch` 接入项（`h3_dense_*` 共 15 项、`h3_qwen_rms_norm`、`h3_video_{rms,layer}_norm`、`h3_silu_mul`、`h3_qk_norm_rope_fullsafe`），外加 `qkv_norm_rope_type=flaggems_qk_norm_rope_fullsafe`、`use_fused_qkv_norm_rope=true`、`use_fused_qkv=false`。

因此首步变慢不是 offload 策略差异造成的；候选侧唯一的结构差异是 `use_fused_qkv_norm_rope` 融合路径与 Gems 接入面扩大。

## 5. profiler 尝试（有界，未取得算子级 trace）

按"先抓首步与瞬态步、再抓 VAE per-op"的方向，在独占 8 卡、独立诊断目录下做了两次尝试，均失败并保留原件：

1. **mcTracer（MACA 自带 API/stream trace）**：`/opt/maca/bin/mcTracer -t api,stream` 在小 torch 程序上工作正常（产出 `tracer_out-*.json`，含 kernel 名与 dur）。接到 H3 服务 rank0 后进程 **SIGSEGV**（`exitcode -11`，崩溃点在 MCC 初始化附近，日志含 `BinaryCache disabled: Cache path not found`），未产出 trace。
2. **torch.profiler 注入**（`h3prof_boot`，经 `PYTHONPATH` 注入、不改源码，包裹 `MiniMaxH3Model.infer` 与 `H3ServerRunner.run_request`）：torch.profiler 本身在 MetaX 上可用（能列出 `mcblas__Mck_bf16gemm…`、`mcModuleLaunchKernel` 等）。服务能正常加载并提供请求，但**请求期只记录到加载阶段 25 个 warmup step，请求内 step 与 `run_request` 补丁均未被触发**，未写出请求 trace。推断请求执行发生在补丁未覆盖的解释器/进程路径上，尚未证实。

诊断目录（远端）：`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt005-profile-20261118T0539Z/`，含 `diag_ctl.py`、`diag_launch.py`、`prof/h3prof_boot.py`、`prof/steps-rank*.json`、`trace/`（空）、服务日志。

## 6. 环境变更与边界

- 为使 trace 生效，按要求先取得空队列/无在途请求后**精确停止** opt004 保留的 C2 实例（旧 pids 1506455/1506550–1506557），8 卡释放后再启动诊断实例；诊断结束后已用同一 launch spec（相同 source manifest `46cc…`、config `39bd…`、相同 whitelist env）重启 C2 服务。
- 现服务 pids：1761445（torchrun）+ 1761521/1761522/1761523/1761524/1761526/1761528/1761530/1761534（8 ranks），health `ok`，queue 空；2026-11-18T08:26Z 复核。
- **实例身份已变化**：原先三次 measured 与本轮最终 smoke 属于旧实例；新实例未跑测量，也没有新增正式性能/精度证据。source/config 未改，默认 editable 仍是 `/opt/h3-nongemm/integration-safe`。
- 本轮无 kernel 级归因、无 ablation，各优化点对整模的贡献仍为 unknown；结论等级 observation。

## 7. 下一步（按证据排序）

1. 把 profiler 注入点移到真正执行推理的进程/路径（先证实请求是否在子进程执行），再抓首步与 3 步瞬态；若瞬态是 allocator/JIT，改用预热策略消除而非优化 kernel。
2. VAE per-op：对 `h3_video_rms_norm`/`h3_video_layer_norm`/`h3_dense_silu` 等在实际 VAE shape/dtype 下做 Gems vs torch 的有界微基准，本地即可证伪"+2.6 s 来自 VAE 内 Gems 接入"。
3. 若首步差异由 `use_fused_qkv_norm_rope` 的首次建表/编译引起，评估启动期一次性预热（不改数学语义）。
