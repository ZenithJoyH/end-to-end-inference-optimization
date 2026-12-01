# 20261123-qwen38-mx60-qsa-prefill-opt-01 / optimize

本阶段实验记录（结构化 experiments 账本待补录；当前 state.yml 先固化身份与远端根）。

- [mx60-env-baseline.md](mx60-env-baseline.md)
- [qsa-prefill-analysis-01.md](qsa-prefill-analysis-01.md)
- [microbench-run-01.md](microbench-run-01.md)
- [quiet-rerun.md](quiet-rerun.md)
- [op-001-qsa-splitk-blockn16.md](op-001-qsa-splitk-blockn16.md)
- [op-bn16-impl.md](op-bn16-impl.md)
- [ab-bn16.md](ab-bn16.md)
- [final-state-bn16.md](final-state-bn16.md)
- [op-002-qsa-prefill-packed.md](op-002-qsa-prefill-packed.md)
- [op-002-qsa-prefill-packed-impl.md](op-002-qsa-prefill-packed-impl.md)
- [op-002-qsa-prefill-packed-round2.md](op-002-qsa-prefill-packed-round2.md)
- [op-002-packed-kernel-status.md](op-002-packed-kernel-status.md)

远端根、远端案例目录与校验事实见本目录 state.yml 的 remote_* 字段。
<!-- e2e:summary:start -->

- 案例：20261123-qwen38-mx60-qsa-prefill-opt-01
- 当前状态：in_progress
- 当前候选：—
- 下一步：op-002 packed prefill 收敛中；后续见案例 README 的下一步候选

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->

## 2026-12-01 本地记录审计

本案例 30 个过程文件已按原目录层级归档至[本地归档副本](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/files/models/Qwen3.8-Flash-Next/metax/20261123-qwen38-mx60-qsa-prefill-opt-01>)，逐文件原路径、大小和 SHA-256 见[迁移清单](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/migration-manifest.json>)；另保留[原模型记录备份](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/before-models.zip>)。

原脚本、JSON、patch 与日志逐字节保存，历史命令和远端证据路径保留原文；旧相对路径通过清单映射到归档副本。未修改实验数值、保留/回退决定、契约内容或验收状态。归档位于本机 Git 忽略的 `.cache/`，不是远端长期备份；复现前先校验并恢复到新的检查目录，不直接执行历史脚本。
