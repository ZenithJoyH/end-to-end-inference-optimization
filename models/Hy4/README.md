<!-- op011-current:start -->
当前plan057（2026-11-04 21:47UTC事实）：op011完整P16 B/C/R及六轮CPU复核闭合，1281.36→1289.16→1283.88token/s，仅+0.60868%<5%，守护与B/R漂移通过，不保留；当前原FGV94/.06/defaultbucket R API保持空闲。op012实际源码/二进制与完整P16遥测/计数语义已核验：prompt counter按请求Prefill输出记账，不能当逐步phase墙时。下一步冻结实际全父场景step phase/timing诊断，按可移除绝对成本选择单候选并尽早完整16K/32K+4K；无新numeric实现或GPU任务，最终四场景anchor未完成。
<!-- op011-current:end -->

# Hy4

三个 PPU 案例统一记录在本目录。前两个案例的基线权重路径为 `/mnt/cpfs/models/Hy4-testing-W8A8`（远端权重目录名保持不变，以兼容端到端任务）；20261117 的 no-MTP 启动诊断使用 `/mnt/cpfs/baai-ea/flagos/models/Hy4-testing-3-W8A8-no-MTP`。启动适配、端到端优化与启动诊断分别记录。预览版见 [Hy4-preview](../Hy4-preview/README.md)。

<!-- model-navigation:start -->
## 案例导航（2026-11-02 本地记录）

每个案例独立绑定 Host、拓扑与 baseline；下列状态来自本地账本，不表示已重新核验服务。

| 案例 | 优化状态 | 三阶段入口 |
|---|---|---|
| 20261023-hy4-testing-ppu03-startup | 98_clean_original7_red64_failed_stopped_restored | [baseline](ppu/20261023-hy4-testing-ppu03-startup/baseline/README.md) · [optimize](ppu/20261023-hy4-testing-ppu03-startup/optimize/README.md) · [acceptance](ppu/20261023-hy4-testing-ppu03-startup/acceptance/README.md) |
| 20261027-hy4-ppu03-e2e | plan050-full16k32k4k-diagnostic-complete-bounded-phase-profile-preparation | [baseline](ppu/20261027-hy4-ppu03-e2e/baseline/README.md) · [optimize](ppu/20261027-hy4-ppu03-e2e/optimize/README.md) · [acceptance](ppu/20261027-hy4-ppu03-e2e/acceptance/README.md) |
| 20261117-hy4-ppu166-startup-diagnosis | startup diagnosis | [baseline](ppu/20261117-hy4-ppu166-startup-diagnosis/baseline/README.md) · [optimize](ppu/20261117-hy4-ppu166-startup-diagnosis/optimize/README.md) · [acceptance](ppu/20261117-hy4-ppu166-startup-diagnosis/acceptance/README.md) |
<!-- model-navigation:end -->
