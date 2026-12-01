# 20261117-h3-mx104-non-gemm-gems / acceptance

<!-- e2e:summary:start -->

- 案例：20261117-h3-mx104-non-gemm-gems
- 当前状态：opt004_fullcoverage_experimental_C2_final_healthy_no_formal_or_E2E_goal_acceptance
- 当前候选：integration004_FWcache_packedSiLU_NormRoPE_fullcoverage_initfix
- 下一步：goal_open_formal_quality_and_reliable_E2E_gain_not_established

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->

当前保留完整Gems/FGV覆盖的opt004实验C2新实例，服务健康、队列为空；其源码/配置与已测C2逐文件一致。最后单条独立非测smoke生成及完整CPU视频/音频解码通过，不能把该首请求76.336秒加入三次稳态测量。

C2当前三测通过CV门槛；完整父版CV超标而incomplete，尚无可信精确父版提速结论。C2仍慢于原适配路径参照，整模超越目标未达成。正式视觉/音频质量、跨负载、长时间稳定性和整模graph均未验，不晋级生产；媒体解码sanity不等于正式精度。详细原始数值/约束/失败保留见[本轮结果](../optimize/perf-004-before-after.md)。

实际Plugin为 `/opt/h3-nongemm/opt004-20261118T021550Z-7cf66a/integration-initfix`，FGV为同前缀 `FGV-combined/src`，配置SHA39bd/source manifest46cc。默认旧safe安装保持。原适配服务按用户授权精确停止，源容器/源文件保留。完整接入父版回退路径为integration-safe＋FGVaf＋cfg29278；服务切换须先核精确实例/空队列和独占资源，不复用过期控制器。
