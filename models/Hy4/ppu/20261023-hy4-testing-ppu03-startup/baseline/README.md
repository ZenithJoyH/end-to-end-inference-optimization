# 多模态启动准备

<!-- e2e:summary:start -->

- 案例：20261023-hy4-testing-ppu03-startup
- 当前状态：82_unique_actualPrefill_controller_dispatched
- 当前候选：—
- 下一步：Read existing82 nativecontroller/service42 receipts; no duplicate stage/start/requests. Three sameoriginalred64 shared->generic->shared. Record all78Prefill deltas/fullfirst2Qlayout/projectedKV beforeandafterup. Alwayscleanup noadoption.

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->

service-05 已精确停止，当前 service-06 健康，image limit=4。回归08完成8项：文本、红/蓝96px单图、原短视频、四种96px颜色正序/倒序和五图上限拒绝共7项通过；重复四图输出五个颜色而失败。既有单图/双图tiny64颜色误判仍开放，未通过完整多图功能验收。CPU09对这条原始重复图请求的三种cache状态、四个图像区域、48个pad、105tokens及MRoPE−32逐项核验通过，不能替代实际worker输入取证。所有原响应保留，未通过改图片大小或改答案修复失败。详见 [state.yml](state.yml) 与[案例入口](../README.md)。正式精度与所有性能场景均未执行，性能优化继续暂停。

历史过程及失败证据全部保留：

- service-01：交错文本/视觉 checkpoint 的连续前缀加载器不兼容，受控停止；修复为单次流式分发及最终完整性检查。
- service-02：246 分片已加载，dummy 输入字符串/token API 差异退出；修复后真实 registry 的图像/视频/混合 dummy 回归通过。
- service-03：平台 avg_pool3d 只接受 5 维输入；显式 batch 维修复后，3 种 BF16 PPU 形状与 CPU 参考逐位一致。
- service-04：已 ready，但红图误判可重复。视觉位置插值非连续布局产生严重数值偏差；仅添加 contiguous 后，5 种真实权重网格与 CPU 参考对齐。
- service-05：相同文本和图片请求输出 42、红色、蓝色；8 帧短视频输出红色→蓝色。独立比对原请求、媒体、源码差异及 19 项回执 SHA 通过。

这是有限启动功能回归，未建立完整多模态精度 gate，也不继承旧 Hy4-preview 的验收结论。

<!-- baseline-record-review:start -->
## 正式目标覆盖与历史测量

本节是记录审查：原测量状态与角色保持不变，不是新评测回执。`incomplete` 表示此表未闭合正式基线证据；历史、缩减或有观察器的结果须按原范围解释。

| 正式目标 | 正式基线证据状态 | 已记录指标数 | 边界 |
|---|---|---:|---|
| p1024-d1024-c64-n128 | not_run | 0 | 适配与视觉正确性定位；identity.baseline_id=not-established-adaptation-only，性能暂停。 |
| p4096-d1024-c64-n128 | not_run | 0 | 适配与视觉正确性定位；identity.baseline_id=not-established-adaptation-only，性能暂停。 |
| p16384-d1024-c64-n128 | not_run | 0 | 适配与视觉正确性定位；identity.baseline_id=not-established-adaptation-only，性能暂停。 |
| p32768-d1024-c64-n128 | not_run | 0 | 适配与视觉正确性定位；identity.baseline_id=not-established-adaptation-only，性能暂停。 |

吞吐、TTFT、TPOT/ITL、E2E：—。本阶段没有独立 E2E baseline 数值；精度或组件实验与历史观测见原记录及 optimize，不填造数据。
<!-- baseline-record-review:end -->
