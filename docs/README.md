# 本地文档导航

[项目首页](../README.md) · [Agent 约束](../AGENTS.md) · [模型记录](../models/README.md) · [案例索引](cases/README.md) · [技能索引](../skills/README.md)

本页按工作用途索引本项目文档。执行规则查规范，运行状态查模型主记录，机制和反例查案例与知识库；历史审查报告只描述当时的维护结果。索引整理日期：2026-12-01。

## 按问题找入口

| 要做什么 | 先读 | 再按需查阅 |
|---|---|---|
| 启动一个优化任务 | [AGENTS](../AGENTS.md)、[SOP](performance-optimization-sop.md)、[实验契约](experiment-contract.md) | [容器隔离](container-isolation.md)、[案例模板](cases/TEMPLATE.md) |
| 接续已有模型任务 | [模型索引](../models/README.md)，进入对应案例的三个 `state.yml` 与 `optimize/README.md` | 按实验 ID 读单点文档；[中断恢复](agent-execution.md#任务中断与交接) |
| 查看优化进展、收益或未完成项 | 对应案例的 `optimize/README.md`、`acceptance/README.md` | [产物契约](model-artifact-contract.md)、[案例索引](cases/README.md) |
| 采集基线或比较性能 | [性能评测技能](../skills/inference-performance-evaluation/SKILL.md) | [性能工具](../evaluation/performance/README.md)、[实验契约](experiment-contract.md) |
| 评测精度或核验 gate | [精度评测技能](../skills/inference-accuracy-evaluation/SKILL.md) | [FlagEval 与验收](../evaluation/accuracy/README.md)、[评测总入口](../evaluation/README.md) |
| 定位精度下降或证据失效 | [精度诊断技能](../skills/inference-accuracy-diagnosis/SKILL.md) | 原案例中的冻结输入、失败证据和改动记录 |
| 分析 CPU、通信、rank 或算子瓶颈 | [Profiling 技能](../skills/inference-profiling/SKILL.md) | [离线分析工具](analysis-tooling-integration.md)、[Roofline 技能](../skills/inference-roofline-analysis/SKILL.md) |
| 选择下一项实验 | [规划复盘技能](../skills/inference-optimization-planning/SKILL.md) | [优化模式](optimization-patterns.md)、[平台经验](metax-optimization-experience.md) |
| 修改 Plugin 或算子 | 下方工程规范 | [架构资料](#架构资料与优化知识)、[关键算子技能](../skills/key-operator-opt/SKILL.md) |
| 暂停、接管、恢复或核对运行 | [Agent 执行说明](agent-execution.md) | [控制与观察工具](control-observation.md) |
| 维护文档、记录或工具 | [文档维护方式](#文档维护方式) | [本地测试说明](../unit_tests/README.md)、[待核事项](#本次检查发现的待核事项) |

## 现行规范：规则各归一处

| 文档 | 维护的内容 |
|---|---|
| [AGENTS.md](../AGENTS.md) | 职责、用户授权、远端连接与工作根、原服务保护、单 Agent 执行边界 |
| [性能优化 SOP](performance-optimization-sop.md) | A–F 阶段、瓶颈选择、D0 候选生命周期、分层验证和最终验收流程 |
| [实验契约](experiment-contract.md) | workload、指标、稳态与可比性、实验 schema、报告字段 |
| [模型产物契约](model-artifact-contract.md) | 三阶段记录、双视图、实验文档、原始产物留存、备份与恢复 |
| [容器隔离流程](container-isolation.md) | 镜像谱系、挂载一致性、共享源码隔离与真实导入路径 |
| [Agent 执行说明](agent-execution.md) | 执行准备、证据复用、事件观察、人工介入、中断恢复和收尾 |
| [Skills 项目契约](skills-project-contract.md) | 本地技能发现、版本、能力 ID、模式、runner 与写回位置映射 |
| [推理框架插件开发规范 v1](plugin-development-standard-v1.md) | A1–H10 工程条款；先读综述和任务索引，再读适用原条款 |
| [算子层开发规范](operator-development-standard.md) | A1–F6 及当前职责边界：FlagGems 提供 ATen，FlagGems-vllm 提供 vLLM 融合算子 |
| [Plugin 设计与 PR 准备](plugin-change-review.md) | 将工程规范用于设计归属、兼容性、验证和最终补丁复核 |

新任务以用户当前指令和 [AGENTS 的事实来源规则](../AGENTS.md#24-事实来源按当前证据判断)为准。上表各文档维护自己的规则，首页和索引只链接与概述；静态架构资料、历史案例和审查快照不能替代当前运行取证。

## 执行入口与模板

| 入口 | 用途 |
|---|---|
| [评测总入口](../evaluation/README.md) | 精度、性能、证据绑定与验收工具的选择 |
| [精度工具](../evaluation/accuracy/README.md) | FlagEval API、正式验收、重启 rebind、精度到性能的缓存配置绑定 |
| [性能与 Profiling 工具](../evaluation/performance/README.md) | 参数化计划、trace 分析、baseline/candidate/revert 对比及最终四场景验收 |
| [离线分析工具集成](analysis-tooling-integration.md) | trace 候选表、上游 PR 检索、容量与 FLOPs 分账、CLI 参数检查 |
| [优化经验与流程评估](optimization-learning.md) | 来源决策卡、小幅收益统计、冻结的历史案例双臂回放；均不签发模型 gate |
| [控制记录、运行证据与启动核对](control-observation.md) | 短状态、设备/进程取证、单 Host 启动登记与回执 |
| [Benchmark 客户端](../benchmarks/README.md) | 参数化 workload 和客户端，与正式验收入口区分 |
| [原始评测资产](../test/README.md) · [导入 SHA 清单](../test/IMPORT_MANIFEST.md) | 追溯历史原生精度、性能和 profiling 实现 |
| [本地单元测试](../unit_tests/README.md) | 控制与评测工具的测试及 `validate-local` 使用范围 |
| [案例模板](cases/TEMPLATE.md) · [验收模板](../evaluation/ACCEPTANCE_TEMPLATE.md) | 建立摘要和验收报告；模型主记录结构查产物契约 |

本地控制配置位于 [inventory](../inventory/hosts.yml)，初始化与检查命令见[首页快速开始](../README.md#快速开始)。示例中的远端路径、Host 和服务必须先绑定用户授权及当前事实。

## 架构资料与优化知识

| 资料 | 查阅范围与边界 |
|---|---|
| [vllm-plugin-FL 分析](vllm-plugin-FL-analysis.md) | entry point、Worker/ModelRunner/Scheduler、dispatch 与 graph；核对报告中的 revision |
| [FlagGems-vllm 分析](flaggems-vllm-analysis.md) | vLLM 专用算子、公开导出、vendor backend、测试与 benchmark |
| [FlagGems 分析](flaggems-analysis.md) | ATen 注册、通用/vendor 实现、调优与测试；旧融合路径按报告 revision 理解 |
| [优化经验模式](optimization-patterns.md) | 跨案例提炼的触发信号、适用边界与反例 |
| [沐曦 C550/C588 系统经验](metax-optimization-experience.md) | 热态、KV 接纳、拓扑、主机和通信问题的首个对照实验 |
| [关键算子知识索引](../skills/key-operator-opt/references/knowledge-index.md) | 按平台/算子进入知识地图、证据卡和具体实验 |
| [沐曦算子经验](../skills/key-operator-opt/references/platforms/metax.md) | ATen 与 vLLM 融合算子的候选、失败和回退证据 |
| [Qwen3-VL top-k/top-p 专题](qwen3vl-metax-topk-topp-analysis.md) | 2026-10-12 的只读分析，属于特定环境的 observation |

三份架构资料按当前层次加载，无需任务开始就全部通读。算子归属和后续开发以现行工程规范为准，不能按旧文件路径推断当前实现或支持能力。

## 模型、案例与散落专题

| 入口 | 内容与事实归属 |
|---|---|
| [模型记录总索引](../models/README.md) | 当前本地目录导航；进入模型/平台/案例后查看阶段状态和实验正文 |
| [案例索引](cases/README.md) | 按平台与日期检索可复用结论、适用边界及原实验入口 |
| [本地专题分析索引](../analysis/README.md) | 既有 Qwen3.8 的诊断/局部研究材料；服务当前状态仍查模型主记录 |
| [op-014b GPQA 结果约束](../optimize/op-014b-gpqa-result-gate.md) | 既有独立专题，保留原路径与证据，不作为通用 gate 规则 |
| [Qwen3-VL 一页交付](../artifacts/qwen3vl-metax-onepage-20261022/README.md) | 2026-10-22 历史交付导航，不代表当前运行状态 |
| [根目录精度工具旧副本](../acceptance.py/README.md) | 历史说明；当前命令和方法查 `evaluation/accuracy/` |

上述散落材料保留原路径以保护既有引用与唯一证据，不新增第二套实验状态。后续材料按产物契约写回所属案例或公共知识库。

## 历史审查与维护记录

| 日期 / 范围 | 文档 | 使用边界 |
|---|---|---|
| 2026-12-01 历史产物路径 | [26 处路径核对](historical-artifact-path-review-20261201.md) | 2 处完整副本、2 处组件恢复、22 处未确认；原路径及结论保留 |
| 2026-12-01 记录身份与归档 | [本地记录审计](project-record-audit-20261201.md) | AREX-2 anchor 身份、52 个过程文件归档、原件与恢复校验 |
| 2026-11-16～17 dsh 隔离验证 | [私有 workspace 与 CPU 测试](dsh-headless-codework.md) · [传输与恢复](dsh-headless-recovery.md) | 历史配置与合成任务证据；当前执行按 `agent-execution.md` |
| 2026-11-06 公共工具复审 | [复审修复](project-review-fixes-20261106.md) | 当轮提交、验证和遗留项的快照 |
| 2026-11-02 模型记录整理 | [整理报告](model-record-review-20261102.md) | 当轮模型/案例口径，不作为当前目录总数或运行状态 |
| 2026-09-21 测量与目录修复 | [修复记录](project-review-fixes-20260921.md) | 当时的检查与修复证据 |
| 2026-09-06～07 项目审查 | [复审报告](project-review.md) | 问题与方法来源，不替代现行规范 |
| 原始资产导入与维护 | [evaluation 清单](../evaluation/IMPORT_MANIFEST.md) | 历史导入与修改记录；原始资产字节基准查 `test/IMPORT_MANIFEST.md` |

## 文档维护方式

- 首页保留项目概览、快速开始和核心入口；本页维护完整分类；各目录 README 维护本目录导航。
- 规则只在负责该规则的规范中维护，索引使用链接。文档标题或路径调整前检查引用；能够保留原路径时优先增补导航。
- 模型状态先更新所属 `state.yml`，再同步单点 Markdown 与阶段 README；总索引只导航，历史快照保留原日期与统计口径。
- 案例数字留在原 workload、硬件和 revision 的范围内；未知/未测项保持可见，历史记录不追认满足新规则。
- 文档修改至少运行 `git diff --check` 并核验本地相对链接与章节锚点。涉及模型记录时运行 `./scripts/validate-local --records`；公共工具修改按[本地验证说明](../AGENTS.md#14-本地验证命令)检查。
- 原始日志、脚本、trace 与临时交付包依照[产物留存和迁移要求](model-artifact-contract.md#活跃任务过程材料的迁移)处理；唯一副本未核验前不删除，不将历史路径改指向未经确认的同名产物。

## 本次检查发现的待核事项

2026-12-01 后续按用户要求完成[记录审计与归档](project-record-audit-20261201.md)，以下同步处理结果。全程仅本地操作，未连接目标机器。

| 检查项 | 处理结果 / 后续范围 |
|---|---|
| AREX-2 三阶段 case identity 不一致 | 已按原 baseline/acceptance 及实验正文恢复 PPU-166 TP1 anchor；原跨拓扑描述完整保留并明确范围，数值与决定不变，见[案例主记录](../models/AREX-2/ppu/20261124-arex2-ppu166-noprefix-prof-opt/README.md) |
| 52 个过程文件 | 已按原目录层级归档：GLM5.4-W8A8 20 个、Qwen3.8-Flash-Next 30 个、Senova-4B-v4 2 个；逐 SHA、ZIP 和恢复校验通过，见[迁移说明](project-record-audit-20261201.md#归档方式与证据) |
| 1 个既有过程材料告警 | xing4 JSON 被 history 引用，保留原位置并备份；不修改 history 或扩大白名单 |
| 26 处历史产物引用 | [逐项核对已完成](historical-artifact-path-review-20261201.md)：2 处完整副本已核验，2 处原交付包未恢复但找回已核验组件，22 处未找到可确认副本（含旧 Host 不在 inventory 的 20 处）。原路径与实验结论保留 |

前轮归档完成时 `validate-local --records` 通过；本轮路径核对后的全局检查另发现未改动的 GLM `scripts/rounds_probe.py` 过程文件，当前未通过，详见[后续检查说明](historical-artifact-path-review-20261201.md#留存验证与限制)。继承远端根提示和 1 个历史依赖告警继续保留。实验结论与验收状态未改变；历史产物的已核范围、可用副本与未确认原因见[路径核对报告](historical-artifact-path-review-20261201.md)。
