# 20261117-h3-mx104-non-gemm-gems / baseline

<!-- e2e:summary:start -->

- 案例：20261117-h3-mx104-non-gemm-gems
- 当前状态：fullsafe_parent_confirmation_steady_incomplete_all_six_bound
- 当前候选：—
- 下一步：preserve_all_samples_no_precise_parent_speedup_claim

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| integration-004-B-confirmation | incomplete_sample_CV6.0789_percent_exceeds5_all_six_media_passed | — | [perf-004-fullsafe-confirmation.md](perf-004-fullsafe-confirmation.md) |
| integration-004-B | complete_budgeted_diagnostic_two_media_passed_no_steady_speedup | — | [perf-004-fullsafe-baseline.md](perf-004-fullsafe-baseline.md) |
| integration-003-B | diagnostic_baseline_and_revert_complete | — | [perf-003-baseline.md](perf-003-baseline.md) |
| perf-001-B | diagnostic_baseline_complete | — | [perf-001-baseline.md](perf-001-baseline.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| native_T20_544x960_F124_S29_C1_eager | fullsafe_parent | median_client_e2e | 70.134034508 | s | three_all_retained_steady_incomplete_CV6.0789_percent |
| native_T20_544x960_F124_S29_C1_eager | original_M_reference | median_client_e2e | 53.056904029 | s | separate_same_day_reference_not_optimization_parent |

<!-- e2e:summary:end -->

本轮优化父对象为完整integration002 Gems/FGV安全接入版（配置29278），不是原适配路径。独立六请求确认及媒体解码均完成；三测70.134/76.500/68.175秒，CV6.079%超过5%，全部保留并判稳态incomplete，不计算精确父版speedup。B0原1warm+1diag仍单独保留用途。详见[完整父版确认](perf-004-fullsafe-confirmation.md)与[预算父诊断](perf-004-fullsafe-baseline.md)。

固定LightX2V文生音视频示例，544×960、124帧、29步、24fps、C1、eager、DiT TP4×SP2/text TP8。原路径M三测中位53.057秒仅参照。正式媒体质量/跨workload性能未验；文本Prefill/Decode四场景不适用。历史数据见[opt003](perf-003-baseline.md)与[初次基线](perf-001-baseline.md)，不混作本轮父测量。
