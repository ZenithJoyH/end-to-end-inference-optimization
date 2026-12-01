# 20261120-glm53-w8a8-mx104-noprefix-profile-01 / optimize

本阶段实验记录（结构化 experiments 账本待补录；当前 state.yml 先固化身份与远端根）。

- [20261120-profiling-01.md](20261120-profiling-01.md)
- [20261120-migration-to-mx125.md](20261120-migration-to-mx125.md)
- [20261120-progress-round2.md](20261120-progress-round2.md)
- [20261122-cudagraph-mode-ab.md](20261122-cudagraph-mode-ab.md)
- [20261122-launch-attribution.md](20261122-launch-attribution.md)
- [20261122-long-mul-shapes.md](20261122-long-mul-shapes.md)
- [20261122-pyspy-rank0.md](20261122-pyspy-rank0.md)
- [20261122-rank-device-mapping-ab.md](20261122-rank-device-mapping-ab.md)
- [20261122-zero-hotspot-closure.md](20261122-zero-hotspot-closure.md)
- [20261123-act-quant-unit-contract.md](20261123-act-quant-unit-contract.md)
- [20261123-flagtune-ab-formal.md](20261123-flagtune-ab-formal.md)
- [20261123-flagtune-coldstart-rootcause.md](20261123-flagtune-coldstart-rootcause.md)
- [20261123-indexer-causal-fill-sync.md](20261123-indexer-causal-fill-sync.md)
- [20261123-mhc-autotune-warmup.md](20261123-mhc-autotune-warmup.md)
- [20261123-mhc-fgv-fusion.md](20261123-mhc-fgv-fusion.md)
- [20261123-moe-act-quant-fusion.md](20261123-moe-act-quant-fusion.md)
- [20261123-moe-silu-fusion.md](20261123-moe-silu-fusion.md)
- [20261123-reprofile-after-fusion.md](20261123-reprofile-after-fusion.md)
- [20261123-warm-launcher-baseline.md](20261123-warm-launcher-baseline.md)

远端根、远端案例目录与校验事实见本目录 state.yml 的 remote_* 字段。
<!-- e2e:summary:start -->

- 案例：20261120-glm53-w8a8-mx104-noprefix-profile-01
- 当前状态：profiling_completed
- 当前候选：—
- 下一步：热点已归因（mccl AllReduce 不均衡 / zero_ 缓冲清零 / 小算子 launch-bound）

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->
