# diag-002：Video VAE decode 的 A/B 定位（C2 策略 vs 原生 torch）

diag-001 指出 Video VAE 稳定 +2.59–2.65 s（14.36–14.42 s vs 11.77–11.78 s），但当时没有算子级证据。本轮用**独立单卡、不加载 DiT/文本编码器、只加载 Video VAE** 的 A/B 微基准，把这段差额定位到具体路径。

## 1. 方法

- 脚本：`results/opt005-profile-20261118T0539Z/vae/vae_bench.py`（同进程 A/B，交替执行，全部样本保留）
- 候选侧：`PYTHONPATH=/opt/h3-nongemm/opt004-.../integration-initfix:.../FGV-combined/src`，配置 `candidate-fullsafe-optimized.json`（SHA 39bd），通过 `H3OperatorPolicy(stub)` 进入 C2 的算子接入作用域
- 对照侧：同一进程、同一权重、同一输入，**不进入**该作用域（等价原路径 torch 行为）
- 设备：单卡 `CUDA_VISIBLE_DEVICES=0`，服务空闲（8 卡各 40 GB 驻留，GPU util 0），vae_cpu_offload=false，attn_type=torch_sdpa
- 每个模式先 2 次预热，再 3 次计时，每次 `torch.cuda.synchronize()`；另各跑 1 次 `torch.profiler` 导出 key_averages 表

## 2. 结果

| 潜在帧数 T | 解码输出 | 原生 torch 中位 | C2 策略中位 | 差值 |
|---|---|---:|---:|---:|
| 31 | [1,3,103,544,960] | **9.974 s**（9.975/9.974/9.974） | **11.867 s**（11.784/11.867/14.525） | **+1.893 s（+19.0%）** |
| 32 | [1,3,107,544,960] | **10.342 s**（10.300/10.361/10.342） | **11.806 s**（11.823/11.798/11.806） | **+1.464 s（+14.2%）** |

方向与量级和整模观测的 +2.59–2.65 s 一致（绝对量不等，因为本基准的帧数与生产 124 帧不同、且只跑 VAE）。

## 3. 关键机制：慢在 host 侧，不在 kernel

torch.profiler（T=31 那一轮）：

| 指标 | 原生 torch | C2 策略 |
|---|---:|---:|
| Self CUDA 总时间 | 9.613 s | **9.046 s（更低）** |
| Self CPU 总时间 | 9.383 s | 6.516 s |
| 墙钟中位 | 9.974 s | 11.867 s |

**C2 的 GPU 时间反而少 0.57 s，但墙钟多 1.9 s**，说明差额在 host 侧的调度/转换/同步，而不是某个 kernel 算得慢。

按算子看（CPU 时间为准）：

| 条目 | 原生 torch | C2 策略 |
|---|---|---|
| RMS norm 相关 | `aten::_fused_rms_norm` CPU 111 ms / 19 次（≈6 ms/次） | `_FusedRmsNorm` CPU **1.420 s / 15 次（≈95 ms/次）** |
| 对应 device kernel | `vectorized_l…` 1.920 s | `_fused_rms_norm_kernel_no_weight` 1.235 s（更快） |
| 额外转换 | 无 | `aten::to` / `aten::_to_copy` / `aten::copy_` 合计约 0.9 s CPU（copy_ 781 ms CUDA） |
| GEMM / FlashAttention | addmm 3.846 s、FlashAttn 1.478 s | addmm 3.849 s、FlashAttn 1.480 s（基本不变） |

即：**Gems/FGV 的融合 RMS norm 包装层每次调用约 95 ms 的 host 开销（15 次 ≈ 1.4 s），外加它引入的 dtype/布局转换（≈0.9 s）**；而它换来的 device kernel 还更快（1.235 s vs 1.920 s）。这是典型的"kernel 更快、端到端更慢"。

## 4. 另一个可疑点：FlagTune 缺依赖后的重试

C2 路径日志反复出现：

```
[FlagTune] AUTO fallback: ... op_id='flaggems/mul' ... reason=... No module named 'xgboost' ...
fallback_mode=default action=AUTO retry after 60s
```

说明调优子系统（FlagTune 成本模型）因缺 `xgboost` 走默认分支，并会**周期性重试**。本轮未单独量化它对单次调用的开销，只作为待核项保留，不并入上面的归因。

## 5. 边界

- 独立基准只解码 VAE，不含 DiT/文本编码器，也不在服务进程内；生产 decode 的帧数/切块与本次不同（107/103 帧 vs 124 帧），**绝对秒数不能当作整模预测**，只能作为"同一 VAE、同一权重、同一输入下策略开关的对照"。
- 单卡与服务共享设备（服务空闲、util 0），未做独占隔离；三次样本稳定（CV 低），但正式性能结论仍需独占复测。
- 未做数值正确性对比（本基准只测时间），不改变 op-003/op-002 的数值结论。
- 未验证"关掉 video VAE 段接入"是否影响 DiT 段收益，也没有做该改动的实施。

## 6. 可直接执行的下一步

1. **把 video VAE 的 norm/SiLU 接入单独关掉**（dispatch 里 `h3_video_rms_norm`/`h3_video_layer_norm`/`h3_dense_*` 对 VAE 段生效的部分），保留 DiT 段收益；预期 VAE 回到 ~11.8 s 量级，整模可回收约 2.6 s（需整模复测，不能直接相加）。
2. 若要保留融合，需先消除每调用 95 ms 的 host 开销（缓存/避免 per-call 校验与 dtype 转换），并处理 `xgboost` 缺失导致的 FlagTune 重试。
3. 用独占设备按 diag-001 的契约复测，确认 VAE 差额与整模差额的对应关系。
