# 20261117-h3-mx104-non-gemm-gems / optimize

<!-- e2e:summary:start -->

- 案例：20261117-h3-mx104-non-gemm-gems
- 当前状态：opt004_cycle_complete_fullcoverage_C2_retained_experimental_overall_goal_open
- 当前候选：integration004_FWcache_packedSiLU_NormRoPE_fullcoverage_initfix
- 下一步：future_priority_denoise_then_video_complete_call_cost_decomposition_no_new_work_started

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| perf-004 | C2_three_CV_pass_parent_three_CV_failed_M_faster_no_precise_parent_speedup | native_T20_544x960_F124_S29_C1_eager | [perf-004-before-after.md](perf-004-before-after.md) |
| op-008 | retained_in_fullcoverage_C2_local_numerical_complete_call_passed_real_model_kernel_cache_seen_individual_E2E_unknown | — | [op-008-fullsafe-norm-rope.md](op-008-fullsafe-norm-rope.md) |
| op-007 | packed_only_retained_local3_domains_faster_T5_perf_incomplete_general_v2_rejected_real_model_seen_individual_E2E_unknown | — | [op-007-fullsafe-silu.md](op-007-fullsafe-silu.md) |
| fw-002 | cache_only_retained_CPU_lifetime_and_GPU_API_coverage_passed_model_scope_passed_individual_E2E_unknown | — | [fw-002-fullsafe-scope.md](fw-002-fullsafe-scope.md) |
| integration-004 | fullcoverage_C2_18_cohort_requests_plus_final_smoke_passed_parent_steady_incomplete_no_precise_gain | — | [integration-004-full-gems-coverage.md](integration-004-full-gems-coverage.md) |
| integration-003 | historical_scope_mismatch_user_target_service_stopped_measurements_preserved | — | [integration-003-local-winners.md](integration-003-local-winners.md) |
| fw-001 | integrated_in_winning_native_diagnostic_combination | — | [fw-001-scope-lifecycle.md](fw-001-scope-lifecycle.md) |
| op-005 | integrated_in_winning_native_diagnostic_combination | — | [op-005-silu-layout.md](op-005-silu-layout.md) |
| op-006 | integrated_in_winning_native_diagnostic_combination | — | [op-006-norm-rope.md](op-006-norm-rope.md) |
| perf-001 | complete_diagnostic_candidate_rejected | — | [perf-001-before-after.md](perf-001-before-after.md) |
| integration-002 | complete | — | [integration-002-safe-operators.md](integration-002-safe-operators.md) |
| op-003 | rejected | — | [op-003-video-fp16-sdpa.md](op-003-video-fp16-sdpa.md) |
| env-001 | complete | — | [env-001.md](env-001.md) |
| op-001 | complete | — | [op-001.md](op-001.md) |
| op-002 | complete | — | [op-002.md](op-002.md) |
| integration-001 | complete | — | [integration-001.md](integration-001.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| native_T20_544x960_F124_S29_C1_eager | fullsafe_parent | median_client_e2e | 70.134034508 | s | diagnostic_steady_incomplete_CV6.0789_percent |
| native_T20_544x960_F124_S29_C1_eager | C2_fullcoverage | median_client_e2e | 68.949636173 | s | fixed_native_three_all_retained_no_precise_parent_gain |
| native_T20_544x960_F124_S29_C1_eager | original_M_reference | median_client_e2e | 53.056904029 | s | separate_reference_not_optimization_parent |
| native_T20_544x960_F124_S29_C1_eager | C2_fullcoverage | sample_CV | 2.00862268 | % | three_measured_pass_threshold5 |
| native_T20_544x960_F124_S29_C1_eager | fullsafe_parent | sample_CV | 6.078901545 | % | three_measured_failed_threshold5 |

<!-- e2e:summary:end -->

当前组合是保留全部原有效Gems/FGV接入域的cache-only、packed SiLU×value和QK Norm/partial RoPE融合，含最窄初始化lazy import修复。原21项策略值完全一致，旧不支持/精度失败域继续原路；GEMM/权重/tokenizer/vendor Attention不变。

C2三测中位68.950秒、CV2.009%；完整父版三测中位70.134秒但CV6.079%超过5%，不能报告精确父净收益。原路径参照M中位53.057秒，C2仍慢约29.954%。18条比较请求及最后新实例单条非测smoke的生成/媒体解码通过；正式质量和全模graph未验。当前保留完整覆盖实验C2服务，不晋级生产。[整模结果与剩余差距](perf-004-before-after.md) · [集成/分配/失败定位](integration-004-full-gems-coverage.md)。

具体优化点：[FW缓存](fw-002-fullsafe-scope.md)、[FGV packed SiLU](op-007-fullsafe-silu.md)、[Gems RMS×2+FGV RoPE等价融合](op-008-fullsafe-norm-rope.md)。各点局部收益不相加，单点整模贡献unknown。CPU准备与两独立GPU数值实际并行，完整call计时与整模测量由唯一owner协调串行；没有其他Host授权。

最终实际Plugin为 `/opt/h3-nongemm/opt004-20261118T021550Z-7cf66a/integration-initfix`，FGV为同前缀 `FGV-combined/src`，配置 `candidate-fullsafe-optimized.json` SHA39bd。默认editable仍为旧integration-safe，不能据默认包名判断当前运行版本。旧有期限控制器不应裸复用；未来操作须按源/配置/实例/设备门禁新建命令和结果路径，回退到完整接入父版integration-safe/29278，不能未经说明换成原路径M。

历史[opt003](perf-003-before-after.md)关闭多数接入族，范围不符，其测量仅历史；[integration002](integration-002-safe-operators.md)是本轮父实现。[初次退化](perf-001-before-after.md)、[SDPA反例](op-003-video-fp16-sdpa.md)、[Attention资源问题及issue](op-002.md)原件均保留，不将局部小样本成功外推为实际全域支持。

## 成本归因诊断（diag-001）

按用户要求对 C2 与原路径 M 做逐步/阶段成本归因：[diag-001-step-cost-attribution.md](diag-001-step-cost-attribution.md)。要点：C2 稳态单步 1.34 s **快于** M 的 1.38 s；去噪 8.0–10.7 s 差额集中在**首步（+2.8–4.9 s）和一次位置随机的 3 步瞬态（约 +2 s/步）**；Video VAE 稳定 +2.59–2.65 s（14.4 vs 11.8）；Text Encoder +0.15 s。C2/M 的 offload/compile 配置一致，故首步差异不是 offload 策略造成。mcTracer 在 rank0 SIGSEGV、torch.profiler 注入未命中请求执行路径，**未取得算子级 trace**，单点贡献仍 unknown。诊断期间按精确身份停止并重启了保留服务（新实例未测量，source/config 未变）。

补充 [diag-002](diag-002-vae-decode-ab.md)：独立单卡只加载 Video VAE 的 A/B 显示，C2 策略相对原生 torch 多 **+1.46~1.89 s（+14~19%）**，与整模观测的 +2.59~2.65 s 同向。机制是 **host 侧**：GPU 时间反而少 0.57 s，但融合 RMS norm 包装层每次调用约 95 ms CPU（15 次≈1.4 s，原生约 6 ms/次），另加约 0.9 s 的 dtype/布局转换；GEMM 与 FlashAttention 不变。另观察到 FlagTune 因缺 `xgboost` 走默认分支并周期性重试，未单独量化。

## op-009：只关 Video VAE 段 Gems RMS norm（2026-11-19）

按 [diag-002](diag-002-vae-decode-ab.md) 的结论，仅把 `h3_video_rms_norm.order` 改为 `["torch"]`（配置 SHA `fbdb7052…`，其余不变），跑 warmup 1 + measured 3：[op-009](op-009-video-rms-norm-off.md)。

- **Video VAE：14.39 → 11.87 秒（3 次 11.74–11.97，稳定回收约 2.5 s）**，与 diag-002 预测一致；
- client e2e 中位 **68.950 → 63.123 秒**，但样本 CV 6.08% 且对照组是另一个实例，**整模精确收益不成立**；
- 去噪首步与 2–3 步随机瞬态仍存在（9.12 / 6.32+3.73 / 7.32+7.80 秒），是整模方差的主要来源；
- 媒体完整解码通过；未做正式质量/跨负载/graph 验证；
- 验证后已用原 C2 配置（`39bd…`）恢复服务：pid 306050，health ok，队列空。
