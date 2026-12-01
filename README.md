# 端到端推理优化

面向**已经完成适配的模型推理服务**，由 Agent 协同完成运行事实核验、性能基线、瓶颈定位、单变量优化、正确性回归和结果归档。

优化前先冻结可比的工作拓扑；需要比较部署方案时，按[拓扑探索流程](docs/performance-optimization-sop.md#a11-拓扑探索)完成静态筛选、必要校准和代表性端到端选择，再投入依赖该拓扑的算子与通信深调。后续工作点变化可重开选择，无需先证明全局最优。

项目[默认单 Agent 执行](AGENTS.md#55-单-agent-执行与恢复)，由当前 Agent 负责分析、实施、验证与交付，仅在用户明确要求时使用子 Agent。按[执行说明](docs/agent-execution.md#执行准备与阶段核查)使用现成工具、观察运行事件及复用有效证据，远端操作遵循项目入口和原授权。

项目以端到端收益为依据，关注 TTFT、TPOT/ITL、吞吐、尾延迟、显存、稳定性和资源成本。局部 kernel 加速需要在真实服务路径中兑现；最终代码还需符合 `vllm-plugin-FL` 的框架设计，具备多模型、多平台兼容性及后续提交 PR 所需的证据。

本仓库保存独立的控制工具、评测入口、实验记录与知识库。模型权重、实际推理环境和大体积原始产物保留在目标机器或外部存储；运行时不依赖其他本地模型适配工作区。

## 文档导航

[完整文档导航](docs/README.md)按任务、规范、工具、知识和历史记录分类，具体入口如下：

| 需要查什么 | 入口 |
|---|---|
| 职责与授权、执行主线、实验条件 | [AGENTS](AGENTS.md) · [SOP](docs/performance-optimization-sop.md) · [实验契约](docs/experiment-contract.md) |
| 已有模型进展与实验结果 | [模型记录](models/README.md) · [案例索引](docs/cases/README.md) |
| 选择评测、诊断或优化方法 | [本地技能](skills/README.md) · [评测工具](evaluation/README.md) |
| 环境隔离、执行观察与恢复 | [容器隔离](docs/container-isolation.md) · [Agent 执行](docs/agent-execution.md) · [控制与观察](docs/control-observation.md) |
| 架构、开发规范与平台经验 | [技术资料导航](docs/README.md#架构资料与优化知识) · [工程规范](docs/README.md#现行规范规则各归一处) |
| 文档维护和历史审查 | [维护方式与待核事项](docs/README.md#文档维护方式) · [历史报告](docs/README.md#历史审查与维护记录) |

## 优化范围

从请求接入到输出返回定位瓶颈，分别检查 Prefill、Decode 和 Mixed。实施按主要收益机制分类：

| 分类 | 主要工作 |
|---|---|
| 框架层 `framework` | 优化调度、批处理、KV/graph、主机开销、数据流及通信组织 |
| 算子层 `operator/replace` | 比较并接入更快且数值兼容的已有实现，包含必要的 dispatch、支持条件和 fallback |
| 算子层 `operator/improve` | 调整 tile、warp、stage、访存、layout、算法或实现新的融合 kernel；必要时优化私有 FlagTree 生成代码 |

优先检查框架浪费和低风险配置，再评估已有算子与实现优化；实际按瓶颈、净收益、证据、成本和风险排序。分类依据、融合/overlap 与编译器特性候选见 [SOP C1–C4](docs/performance-optimization-sop.md#c1-两层优化分类与优先级)。跨层方案关联依赖并按 D0 集成验证，只有归因会改变选择或失败定位需要时才按 D3 拆分/消融；未证实的单点端到端贡献保持 unknown。

用户授权覆盖明确目标的任务私有 Plugin、FlagGems-vllm、FlagGems 和适用的私有 FlagTree；源适配容器保护、vLLM 只读及其他修改边界见 [AGENTS](AGENTS.md#4-工作边界)。

## 快速开始

### 1. 准备本地控制环境

在仓库根目录执行。控制环境使用 Bash、Python 3.12 或更新版本，以及 [requirements.txt](requirements.txt) 中的依赖；初始化需要能够获取 Python 包。

```bash
./scripts/bootstrap-control-node
./scripts/validate-local
```

初始化脚本创建本仓库的 `.venv/`；可通过 `PYTHON_BIN` 显式指定 Python 解释器。`validate-local` 使用该虚拟环境，检查记录审计、Python/Shell/Playbook 语法、工具单元测试、帮助入口、原始评测资产 SHA 和 Git diff，不连接目标机器，也不安装模型推理环境。

目标 Host 与平台组配置见 [inventory/hosts.yml](inventory/hosts.yml)。SSH 用户、端口、堡垒机和私钥路径由本机 `~/.ssh/config` 管理，不复制到项目或实验日志。

### 2. 解析目标，再做只读预检

仅在任务需要连接目标机器时执行下列远端检查。先将 `TARGET_HOST` 替换为本任务明确指定的 inventory Host 别名：

```bash
./scripts/inventory
TARGET_HOST='YOUR_HOST_ALIAS'

# 只解析目标，不连接远端
./scripts/connectivity-check --limit "$TARGET_HOST" --list-hosts

# 验证实际连接，然后按需检查环境和设备
./scripts/connectivity-check --limit "$TARGET_HOST"
./scripts/health-check --limit "$TARGET_HOST"
./scripts/accelerator-check --limit "$TARGET_HOST"
```

检查入口拒绝缺失 `--limit`、组名和通配符。明确指定多个 Host 时，使用逗号分隔的别名，工具会串行执行。加速卡查询由平台组选择原生命令；当前 inventory 可用 Host 为 NVIDIA、PPU 和 MetaX，Ascend、Moore Threads 与 Hygon 组保留但暂无可用 Host（2026-11-17 移除不可达机器）。这不代表所有模型/平台组合均已完成运行验证。

### 3. 给 Agent 一个明确任务

可按下面的格式描述优化对象，未知项留空，由只读预检补充事实：

```text
模型及 served-model-name：
模型权重路径：
平台 / inventory Host：
远程工作目录：用户给出或确认的目标 Host 绝对路径；未提供时写“未提供”
源适配容器：
优化容器：尚未创建时留空
推理引擎及版本：
主指标：例如输出吞吐、P99 TTFT、TPOT、峰值显存
代表性 workload：输入/输出长度、并发、请求数、数据集或到达模式
守护指标及通过门槛：精度、错误率、尾延迟、显存等
资源与修改约束：
```

开始实际实验前，当前 Agent 阅读 SOP、实验契约并检索相似案例，使用 [案例模板](docs/cases/TEMPLATE.md) 和 [验收模板](evaluation/ACCEPTANCE_TEMPLATE.md) 建立记录，按阶段冻结计划及验收标准。模型身份、业务 workload 或验收门槛不能由 Agent 猜测；信息不足时先形成诊断和候选方案，具体诊断按已授权范围执行。

## 从基线到验收

| 阶段 | 主要工作与产物 |
|---|---|
| 目标与环境 | 核验当前容器、服务、代码导入路径、revision 和资源；记录未知项与已有改动 |
| 独立优化环境 | 从有效适配状态创建新容器；完成 `image_lineage=verified` 和 `mount_parity=passed`，隔离设备及源码影响 |
| 正确性护栏 | 固定单请求、小批量及 C8 sanity，检查实际输出；涉及算子等改动时增加数值/参考对照 |
| 无 profiler 基线 | 分离启动、预热和稳态，冻结 workload，多轮记录端到端指标、失败及资源情况 |
| 诊断与实验 | 从请求、阶段、框架、通信收敛到算子；按证据排序，单变量比较并保留失败/回退记录 |
| 候选回归 | 验证代表性 workload、graph capture/两次 replay、边界与非目标路径；复核最终补丁设计和实际命中 |
| 正式验收 | 有效完整精度分数达到预冻结阈值后测同一候选 graph 配置，完成可比的 baseline/candidate/revert 性能对比；输出健康只作诊断观察 |
| 复盘与交付 | 归档配置、逐轮结果、补丁、限制与回退入口，更新案例和有证据支持的知识差量 |

Profiler 用于归因，其性能数据与无 profiler 测量分开。随机 token 测试与代表性业务数据分开报告。吞吐改善同时披露尾延迟、显存、功耗和稳定性取舍；缺失指标保持 `null`，不用最好单轮或局部加速倍数代替端到端结论。

测量先区分有限批次、持续并发和业务到达率；容量结论需要负载曲线、排队及 SLO。预热完成、缓存历史、配置顺序与独立进程重复按实验契约冻结，固定“跑三轮”不能自动证明稳态。

## 评测工具如何选择

| 目录 / 工具 | 角色 |
|---|---|
| [`test/Accuracy_test/`](test/Accuracy_test/README.md) | 原生 GPQA Diamond 历史评测实现及阶段计分工具，保留导入字节基准 |
| [`test/perf_test/`](test/README.md) | 导入的原始性能 benchmark 与 profiling 资产 |
| [`evaluation/accuracy/`](evaluation/accuracy/README.md) | 正式评测包装入口、样本检查、分数检查、绑定验收与参数模板 |
| [`evaluation/performance/`](evaluation/performance/README.md) | 参数化性能计划、逐轮证据、baseline/candidate/revert 比较与 SLO 判定，以及 profiling/trace 工具 |
| [`unit_tests/`](unit_tests/README.md) | 本项目工具的本地测试；不执行模型级精度或加速卡性能验收 |

模型精度评测统一通过 FlagEval API 发起。提交前由用户确认 `base_model_name`、`gen_kwargs` 和数据集范围，平台 `user_id` 固定为 `2714`。模型服务继续运行在独立优化容器中，按案例记录实际服务身份和平台回执。[评测入口](evaluation/README.md)

正式验收通过 `acceptance.py` 核验已受理的平台回执、同一评测的完整数据集样本覆盖、冻结参数和当前服务身份。证据齐全且各数据集都达到各自阈值时签发 gate。[FlagEval 正式验收](evaluation/accuracy/README.md#flageval-正式验收)

正式性能启动前须重新核验当前服务身份和 gate；工具核对文件一致性，执行者仍需取得当前运行事实。原始示例配置不可直接当作新任务目标，维护版工具的 workload 变化也不能与历史默认结果直接混比。

新性能任务可通过 `vllm_perf.py --config … --dry-run` 审阅完整计划，再按冻结契约执行；`compare_performance.py` 重验各角色原始结果并输出 `passed/failed/incomplete`。目前支持有限批次和有限请求的到达率扫描，持续容量与长稳仍需相应观测，不能从工具通过状态自动推定。

验收范围使用 `formal`、`performance_only` 或 `diagnostic`，精度与性能状态分别记录。用户明确暂缓正式精度时，可以保留纯性能研究结果及轻量正确性证据，但不声明正式精度或全业务验收通过。

## Plugin、算子修改与后续 PR

修改前按[推理框架插件开发规范 v1](docs/plugin-development-standard-v1.md)和[算子层开发规范](docs/operator-development-standard.md)读取综述与适用条款，记录设计归属、支持条件、公开 API、实际命中、graph 和非目标路径验证。**FlagGems 提供 ATen 能力，FlagGems-vllm 提供 vLLM 融合算子能力**；旧架构分析按其 revision 理解。

最终候选按 [Plugin 设计与 PR 准备](docs/plugin-change-review.md)复核补丁、跨仓库依赖、兼容性、未测范围和回退。性能结论与 `pr_readiness` 分别记录；提交、推送和创建 PR 需有明确指示。

## 项目结构与产物

```text
AGENTS.md                       # Agent 边界与执行导航
inventory/                      # Host 别名及平台变量
playbooks/                      # 只读连接、健康和设备检查
scripts/                        # 控制环境、目标限制、挂载比较、本地验证

evaluation/                     # 维护版评测工具、模板及验收门禁
test/                           # 原始目标环境评测资产
unit_tests/                     # 本地工具测试

docs/
  README.md                     # 完整文档分类与阅读入口
  performance-optimization-sop.md
  experiment-contract.md
  container-isolation.md
  plugin-change-review.md
  plugin-development-standard-v1.md
  vllm-plugin-FL-analysis.md
  flaggems-vllm-analysis.md
  flaggems-analysis.md
  optimization-patterns.md
  cases/                        # 少量可读案例摘要与证据链接

models/<model>/<platform>/<case-id>/
  README.md                     # 该案例导航；平台根部另列案例索引
  baseline/                     # 优化前环境、workload 和基线
  optimize/                     # state.yml、README 总览、每个优化点的独立 Markdown
  acceptance/                   # 最终候选验收配置、结果/状态与总结

skills/README.md               # 7 个本地技能与算子知识入口
skills/key-operator-opt/        # 按需使用的算子优化方法、平台经验与案例
```

每个新案例按 Host、设备拓扑和 anchor baseline 隔离，只使用 `baseline/`、`optimize/`、`acceptance/` 三个子目录；按需创建，不为未请求的目标批量生成空目录。中间和未达标实验数据留在 `optimize/`，案例摘要链接到对应记录。原始响应、日志、CSV/JSONL、trace、数据库和数据集放外部存储，项目记录绝对位置及必要校验值。

镜像谱系与挂载比较的工具说明见 [容器隔离流程](docs/container-isolation.md)。相同目录挂载可能共享源码和缓存；新建容器本身不证明修改已隔离。挂载比较通过也不能自动证明镜像继承了有效适配状态。

## 案例与知识积累

从 [案例索引](docs/cases/README.md) 检索同结构、阶段、平台和 workload 的证据，再核对当前运行条件。[xing4 / PPU](models/xing4/ppu/README.md) 提供实际实验与产物导航；带 `imported` 标记的历史案例尚未在本项目复测，不与本项目实测结论混用。

当端到端测量已收敛到具体算子、dispatch、layout 或融合路径时，按需使用[关键算子优化技能](skills/key-operator-opt/SKILL.md)。算子证据卡与优化地图保留具体实现的适用边界。多个案例改变了某平台上的实验选择时，将所得经验汇入该平台条目，并链接到原始实验。

经验等级采用 `observation`、`reproduced`、`transferred`、`invariant`。历史记录保留当时的 schema、已知条件和缺失证据，不追认为满足后来新增的规则；成功、失败和负优化均应可追溯。

## 维护与验证

修改公共工具或控制配置后，运行：

```bash
./scripts/validate-local
```

仅修改文档时，至少执行 `git diff --check` 并核验本地链接与章节锚点；模型记录变更另跑 `./scripts/validate-local --records`。文档分类、历史材料与已知待核事项见[文档总导航](docs/README.md)。原始评测资产 SHA 由 [test/IMPORT_MANIFEST.md](test/IMPORT_MANIFEST.md) 管理，维护版改动记录在 [evaluation/IMPORT_MANIFEST.md](evaluation/IMPORT_MANIFEST.md)。本地检查通过证明工具层验证完成，不替代目标环境的模型精度、性能或跨平台回归。

最近的工具门禁、取消处理与记录维护修复见 [2026-11-06 项目复审修复](docs/project-review-fixes-20261106.md)。
早期问题及方法来源见 [2026-09-06 项目复审](docs/project-review.md)。这些报告用于维护导航，不替代执行规范。

## 人工参与优化

随时可以对 Agent 说“暂停，我来调整”“这一步我已经手动完成”或“按这个配置继续”。
Agent 会记录交接原因、保留已完成证据，并说明仍在运行的服务/客户端；恢复时先核对
人工改动及影响范围，再接续可复用步骤。不会因为等待超时自动恢复，也不会因手动评测
而要求无条件重跑。配置、源码或设备变化时，建立新的运行记录并重新做受影响的验证。
具体操作见 [人工介入协议](docs/agent-execution.md#人工暂停接管和恢复)。

新案例按 `case-id` 隔离 Host、拓扑和基线，用 `case_records.py summary/render` 获取紧凑状态
并同步总览，保留人工说明；模型记录的独立备份与恢复见 [产物契约](docs/model-artifact-contract.md)。

维护时可分别运行 `./scripts/validate-local --code`（工具）和 `--records`（记录与产物审计）；
默认 `--all` 全部执行并汇总失败。代码通过不表示记录审计或模型验收通过，历史材料待迁移
也不会导致后面的代码检查被跳过。最终四场景验收使用 [项目验收入口](evaluation/performance/README.md#项目范围冻结与最终验收)。
