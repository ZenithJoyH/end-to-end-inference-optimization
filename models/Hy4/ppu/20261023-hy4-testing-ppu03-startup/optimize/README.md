> 当前（2026-10-26）：100组合候选原7仅3项通过，单红64仍错、双图与重复图退化；已停止service53并恢复clean66，当前无活API。实际量化权重核验通过；78335项证据已冻结并二次独立SHA复核。99无采样72次线性graph逐位通过、79全78层末Decode复算通过均不能替代完整模型修复。继续核对固定token的逐层graph证据缺口，根因未确认，性能优化继续暂停。以下旧“当前”为历史快照。

> 最新：98干净回归原七项中单红64失败，双图/重复四图及守护通过；已停止52并恢复clean66。80832项冻结后二次SHA通过，未保留候选。99仅零模型请求的无采样算子graph诊断，性能保持暂停。

# 20261023-hy4-testing-ppu03-startup / optimize

<!-- e2e:summary:start -->

- 案例：20261023-hy4-testing-ppu03-startup
- 当前状态：98_clean_original7_red64_failed_stopped_restored
- 当前候选：—
- 下一步：No more model relaunch before bounded static/operator diagnosis. First independent98 failure evidence audit and freeze; reference quantization causal97 not sufficient for clean semantic fix. Performance paused.

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| vl-correctness-002 | recorded-see-detail | multimodal-correctness-diagnosis | [vl-correctness-002.md](vl-correctness-002.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->

诊断正文：[vl-correctness-002：真实TP16与原始失败用例](vl-correctness-002.md)。性能优化继续暂停，正式验收incomplete。

2026-10-26 13:30+08: user-directed bilinear102 re-read confirmed old noncontiguous NCHW bug and current contiguous workaround; fresh operator test stopped before torch/model requests because all16devices belong to separate hy4 container. No service/source changes. Remaining red64 root unconfirmed; performance paused. See optimize/vl-correctness-002.md and diagnosis102 in state.
