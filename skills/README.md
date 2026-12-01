# 项目技能索引

[项目首页](../README.md) · [文档总导航](../docs/README.md) · [Skills 项目契约](../docs/skills-project-contract.md)

本目录保存本项目使用的 7 个本地技能入口。根据当前问题读取对应 `SKILL.md` 及适用引用；技能发现、版本和 runner 映射由项目契约维护，执行授权仍遵循 [AGENTS.md](../AGENTS.md)。

## 按任务选择

| 当前任务 | 技能入口 | 产出与边界 |
|---|---|---|
| 服务最小正确性、模型精度或 gate 核验 | [inference-accuracy-evaluation](inference-accuracy-evaluation/SKILL.md) | 用现有工具验证并绑定实际服务；新模型精度评测统一走 FlagEval API |
| 正式分数低于阈值、必要回归失败或证据无效 | [inference-accuracy-diagnosis](inference-accuracy-diagnosis/SKILL.md) | 冻结失败证据、最小复现、二分与修复后复测；输出健康异常可按需诊断 |
| 无 profiler 的基线、阶段测量和正式性能 | [inference-performance-evaluation](inference-performance-evaluation/SKILL.md) | 同契约 baseline/candidate/revert 与阶段守护；不把局部或 profiler 时间当正式收益 |
| trace、CPU/系统/通信/rank 取证与归因 | [inference-profiling](inference-profiling/SKILL.md) | 按问题复用或补齐有效证据，分别分析 Prefill、Decode、Mixed |
| 分析计算/HBM 上限与优化空间 | [inference-roofline-analysis](inference-roofline-analysis/SKILL.md) | 消费已有测量或明确估算，形成下一项可证伪实验；缺采集交回 Profiling |
| 场景入口、进展汇总、方向重排与集成决策 | [inference-optimization-planning](inference-optimization-planning/SKILL.md) | 归纳当前组合、候选和缺口，给出下一项单变量实验及停止条件 |
| 已收敛到热点算子的接入、调优或融合 | [key-operator-opt](key-operator-opt/SKILL.md) | 局部筛选、完整调用验证、候选批次集成及知识沉淀 |

## 算子知识的阅读入口

| 需要查什么 | 入口 |
|---|---|
| 按平台与算子选知识条目 | [知识索引](key-operator-opt/references/knowledge-index.md) |
| 设计数值对照、完整调用 benchmark 和优化假设 | [算子分析方法](key-operator-opt/references/operator-analysis-method.md) |
| 计算通信融合、通信/拷贝 overlap 或 kernel 流水 | [融合与 overlap](key-operator-opt/references/comm-compute-fusion-overlap.md) |
| 沐曦平台上的热点、首个实验及反例 | [MetaX 平台经验](key-operator-opt/references/platforms/metax.md) |
| 将实验转为证据卡、优化地图和稳定知识 | [案例到知识的沉淀规则](key-operator-opt/references/case-to-knowledge.md) |

技能结果写回所属案例的既有 `state.yml`、单点 Markdown 和阶段总览；本目录不维护第二份运行状态。具体命令查 [evaluation](../evaluation/README.md)，流程和验证层次查 [SOP](../docs/performance-optimization-sop.md)。
