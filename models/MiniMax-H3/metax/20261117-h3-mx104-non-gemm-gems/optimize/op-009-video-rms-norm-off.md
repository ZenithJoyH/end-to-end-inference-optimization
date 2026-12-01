# op-009：只关闭 Video VAE 段 Gems RMS norm 接入的整模验证

## 1. 依据与变更面

[diag-002](diag-002-vae-decode-ab.md) 证明 Video VAE decode 的 +2.6 s 来自 Gems/FGV 融合 RMS norm 的 **host 侧包装与格式转换**（kernel 本身更快）。本轮只做一件事：把 `fl_dispatch.h3_video_rms_norm.order` 从 `["flaggems"]` 改为 `["torch"]`，其余 34 个 config 字段与全部策略值原样保留。

| 项 | 值 |
|---|---|
| 源配置 | `/opt/h3-nongemm/opt004-20261118T021550Z-7cf66a/candidate-fullsafe-optimized.json`（SHA `39bd…`） |
| 候选配置 | `/opt/h3-nongemm/opt006-vae-rmsnorm-off/candidate-vae-rmsnorm-off.json`（SHA `fbdb7052b1fbbaa277a86ed35058908247b6a269d2cecb2510316c41d42526dc`） |
| 唯一差异 | `h3_video_rms_norm.order`: `["flaggems"]` → `["torch"]` |
| 未改 | source manifest `46cc…`、FGV、GEMM、权重、tokenizer、其余 20 项策略 |
| 环境 | 同 `integration-initfix` + `FGV-combined/src` PYTHONPATH，8 卡，DiT TP4×SP2、text TP8，eager |
| Workload | t2av，544×960，124 帧，29 步，seed 42，C1（与 opt004 同口径） |
| 请求数 | warmup 1 + measured 3（全部保留） |

因为只是回到上游 torch 的 RMS norm，数值语义与原路径一致（不是新增近似），本变更不引入新的数值风险；但仍未做正式媒体质量评测。

## 2. 整模结果（opt006，2026-11-19）

客户端 e2e（monotonic，POST→首个 completed 状态）：

| 序号 | client e2e (s) |
|---|---:|
| measured-1 | 63.123 |
| measured-2 | 62.522 |
| measured-3 | 69.751 |
| 中位 | **63.123** |
| 样本 CV | 6.08%（超过预冻 5%） |

服务端阶段（rank0）：

| 运行 | Text | 去噪合计 | Video VAE | Audio VAE | pipeline |
|---|---:|---:|---:|---:|---:|
| 1（warmup） | 1.77 | 48.21 | 19.06 | 0.71 | 70.83 |
| 2 | 0.29 | 46.69 | **11.97** | 0.33 | 60.23 |
| 3 | 0.22 | 46.31 | **11.74** | 0.32 | 59.52 |
| 4 | 0.21 | 51.35 | **11.87** | 0.32 | 64.73 |

## 3. 对照与解读

| 指标 | opt004 C2（历史实例） | opt009 本候选 |
|---|---:|---:|
| Video VAE（3 次） | 14.39 / 14.42 / 14.36 | **11.97 / 11.74 / 11.87** |
| Video VAE 中位 | 14.39 | **11.87** |
| client e2e 中位 | 68.950 | **63.123** |
| pipeline 中位 | 66.01 | 60.23 |

- **VAE 段稳定回收约 2.5 s**，与 diag-002 预测的 2.59–2.65 s 吻合，且三次非常集中（11.74–11.97），说明这就是那条 host 侧开销。
- client e2e 中位比历史 C2 低约 5.8 s，但**不能全部归因**：本候选三次里仍出现首步与 2–3 个 step 的随机瞬态（9.12 / 6.32+3.73 / 7.32+7.80 秒），样本 CV 6.08% 超过预冻 5%，且对照组是**另一个实例**。
- 因此本轮结论分两层：**VAE 阶段差（约 2.5 s）可判定为已回收**；**整模精确收益不成立**，需要同实例、同契约的 A/B 复测。

## 4. 媒体与正确性

- measured-1/2/3 的 `server-output.mp4` 均在宿主机完整解码通过（`ffmpeg -v error -i … -f null -` 无输出，RC=0），文件约 244 KB。
- 未做视觉/音频的正式质量对比，也未做跨 workload、graph、长时间稳定性验证。
- 未做数值逐元素对比（该变更是回到上游路径，不涉及新 kernel）。

## 5. 服务现状

验证结束后已用**原始 opt004 配置**（SHA `39bd…`）重启服务：pid `306050`（torchrun），health `{"status":"ok"}`，队列空闲，2 分钟后复核仍正常。opt006 的候选实例已停止。

## 6. 原件

远端：`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt006-vae-rmsnorm-off-20261119T022640Z/`
含 `run.log`、`service-vaeoff.log`、`measured-{1,2,3}/record.json`、`measured-summary.json`、`launch-vaeoff.json`、`launch-restore.json`。

## 7. 下一步

1. 同实例 A/B（C2 vs opt009）各 3 次、交替执行，按预冻 CV≤5% 判定，确认整模收益是否稳定在 2–3 s；
2. 若成立，可把同一处理推广到 `h3_video_layer_norm` 与 VAE 段 `h3_dense_*`，逐项按 diag-002 的方法先做局部 A/B；
3. 若要保留融合，需先去掉每次调用的 `contiguous()`/dtype 转换与 FlagTune 重试。
