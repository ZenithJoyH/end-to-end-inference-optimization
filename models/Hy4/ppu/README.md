<!-- op011-current:start -->
当前plan057（2026-11-04 21:47UTC事实）：op011完整P16 B/C/R及六轮CPU复核闭合，1281.36→1289.16→1283.88token/s，仅+0.60868%<5%，守护与B/R漂移通过，不保留；当前原FGV94/.06/defaultbucket R API保持空闲。op012实际源码/二进制与完整P16遥测/计数语义已核验：prompt counter按请求Prefill输出记账，不能当逐步phase墙时。下一步冻结实际全父场景step phase/timing诊断，按可移除绝对成本选择单候选并尽早完整16K/32K+4K；无新numeric实现或GPU任务，最终四场景anchor未完成。
<!-- op011-current:end -->

# Hy4 / PPU

- [20261023 PPU-03 多模态启动适配](20261023-hy4-testing-ppu03-startup/README.md)
- [20261027 PPU-03 端到端优化](20261027-hy4-ppu03-e2e/README.md)
- [20261117 PPU-166 no-MTP 启动诊断](20261117-hy4-ppu166-startup-diagnosis/README.md)

## 2026-10-28 P1K 中间正式结果

六个独立实例（每角色2个、每实例4warm+全部3measure）原生校验、比较及intermediate acceptance均passed。总吞吐B/C/R为460.499972/944.802781/460.601596 token/s，最终组合相对原始anchor提升105.1689%（2.051689倍）；p99 TTFT/TPOT/ITL分别改善34.5080%/51.3530%/34.7940%，全部稳态与漂移守护通过。完整组合参考精度187/198=94.44%。

仅P1024/D1024/C64/N128完成；P4K→P16K→P32K与四场景最终full尚未完成。plan-008进入P4K入口规划，当前新p1k-retained-001正在minimum/native rebind，R2已停止。详细原始证据与界限见optimize/formal-p1k-001.md及state；所有历史进度均以本节为最新。

06:32更新：p1k-retained-001已minimum/native rebind通过，同一候选187/198复用；唯一p4k-entry-baseline-001已派发，Mixed→Prefill→Decode串行基线，当前Mixed运行。P4K改善/正式验收尚未产生；详见optimize/p4k-entry-001.md。

<!-- case-navigation:start -->
## 完整案例入口

- 20261023-hy4-testing-ppu03-startup：[baseline](20261023-hy4-testing-ppu03-startup/baseline/README.md) · [optimize](20261023-hy4-testing-ppu03-startup/optimize/README.md) · [acceptance](20261023-hy4-testing-ppu03-startup/acceptance/README.md)
- 20261027-hy4-ppu03-e2e：[baseline](20261027-hy4-ppu03-e2e/baseline/README.md) · [optimize](20261027-hy4-ppu03-e2e/optimize/README.md) · [acceptance](20261027-hy4-ppu03-e2e/acceptance/README.md)
- 20261117-hy4-ppu166-startup-diagnosis：[baseline](20261117-hy4-ppu166-startup-diagnosis/baseline/README.md) · [optimize](20261117-hy4-ppu166-startup-diagnosis/optimize/README.md) · [acceptance](20261117-hy4-ppu166-startup-diagnosis/acceptance/README.md)
<!-- case-navigation:end -->
