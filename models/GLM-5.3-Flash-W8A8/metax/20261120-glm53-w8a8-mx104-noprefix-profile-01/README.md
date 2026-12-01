# GLM-5.3-Flash-W8A8 / MetaX C550×8 (mx-104)

案例 `20261120-glm53-w8a8-mx104-noprefix-profile-01`：在已完成适配的 GLM-5.3-Flash-W8A8 服务版本上，关闭 prefix cache 做一轮 profiling，定位热点算子与 shape。

- 第 1 轮（2026-11-20）：[20261120-profiling-01.md](optimize/20261120-profiling-01.md) —— 图模式 + eager 两套 trace；热点为 mccl AllReduce（rank1–7 占 85–87%，rank 间 7× 不均衡）、FlagGems MetaX `zero_` 的 128 MiB 缓冲区反复清零（44% 设备时间）、decode 下 mHC/MoE 小算子 launch-bound。
- 原始 trace、聚合 JSON 与服务日志保留在 mx-104 `/public-flash/jinghao/glm5.3-flash/08-profiling/`。

## 结构化案例记录

按 docs/model-artifact-contract.md 与 AGENTS.md 第 11 节补建三阶段记录
（2026-11-23 补，此前只有 optimize/ 下的实验文档）：

- [baseline/state.yml](baseline/state.yml) - [baseline/README.md](baseline/README.md)
- [optimize/state.yml](optimize/state.yml) - [optimize/README.md](optimize/README.md)
- [acceptance/state.yml](acceptance/state.yml) - [acceptance/README.md](acceptance/README.md)
- 远端根 `/public-flash/jinghao/glm5.3-flash`（`remote_work_root`），本案例目录 `/public-flash/jinghao/glm5.3-flash/08-profiling`（`remote_case_dir`）；2026-11-23 经 ssh 只读校验（mx Host，`/public-flash` 为共享 NFS）。
