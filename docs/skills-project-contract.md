# 端到端推理优化项目：Skills 项目契约

[文档总导航](README.md)

## 阅读导航

- [发现、版本与缺失处理](#发现版本与缺失处理)
- [项目标识与规则](#项目标识与规则)
- [Skill 方法与执行边界](#skill-方法与执行边界)
- [运行身份与产物](#运行身份与产物)
- [拓扑探索与 Skill 衔接](#拓扑探索与-skill-衔接)
- [精度评测映射](#精度评测映射)
- [性能评测映射](#性能评测映射)
- [其他本地 Skill 映射](#其他本地-skill-映射)
- [生命周期和结论](#生命周期和结论)
- [人工交接与项目验收映射](#人工交接与项目验收映射)

技能选择与知识入口见[本地技能索引](../skills/README.md)；完整文档分类见[文档总导航](README.md)。

本项目以仓库内 `skills/` 的维护版为唯一方法入口，不依赖尚未安装或未冻结版本的 `skills-hub`。
测试步骤、并发、预热、指标、比较、进度监控、证据校验和三态判定属于对应 Skill；本契约负责项目映射。

## 发现、版本与缺失处理

- 精度入口：[inference-accuracy-evaluation](../skills/inference-accuracy-evaluation/SKILL.md)。
- 性能入口：[inference-performance-evaluation](../skills/inference-performance-evaluation/SKILL.md)。
- 其他技能按 AGENTS 中的相对路径加载；自动发现不可用时，直接完整读取对应 `SKILL.md` 及其本次必读引用，
  不假装调用了已安装公共插件，也不安装到用户全局目录。
- 版本由仓库 revision 与完整 Skill bundle 的文件 SHA 集合共同标识；使用 `scripts/skill_bundle.py`，包括未提交资源变更。
- 本地能力 ID 为 `e2e/accuracy`、`e2e/performance`，模式由调用方显式传入；不能从目录同名推断 Hub 兼容性。
- 长任务的执行前后检查、进度和恢复记录见 [执行记录](agent-execution.md)，不替代 `state.yml` 和原生 gate。
- 同名全局 Skill 不静默覆盖本地方法。若用户要求切换公共版本，先核对方法、模式与项目映射，再显式迁移。
- 入口或必读引用缺失时，报告 `incomplete` 并停止该项评测；不得自行编造替代方法。

## 项目标识与规则

- 项目：端到端推理优化。
- 根目录标记：`AGENTS.md`、`evaluation/`、`test/`；`models/` 是可选的本地案例记录。
- 项目内解析顺序：用户当前指令 → 本仓库 `AGENTS.md` → 本契约 → 本地 Skill 方法；上层工具与安全约束仍适用。
- 项目执行顺序和授权边界由 `AGENTS.md`、`docs/performance-optimization-sop.md` 和
  `docs/experiment-contract.md` 维护。

## Skill 方法与执行边界

- 当前 Agent 按 [AGENTS.md 第 5.5 节](../AGENTS.md#55-单-agent-执行与恢复)完成所选操作，读取适用的本地 Skill 和必读引用，冻结目标与契约，使用同一方法、runner、接口和原生 gate 交付证据。
- 远端操作使用项目控制工具和已授权的连接。中断按[恢复规则](agent-execution.md#任务中断与交接)处理，控制记录沿用既有任务记录，模型业务状态仍记录在 `state.yml`。
- 使用冻结输入调用现成 runner、观察工具、参数化解析器和原生校验器。每个 run 有唯一启动责任人，启动前按 SOP C5/D7 查已有和在途结果，依据原始证据作最终决定。
- 按 SOP D0 管理有价值的独立方向，每项实验单变量并核验源码、缓存、运行态及资源隔离。冲突写入和测量保持串行，遵守 Host 授权及镜像、挂载门禁。
- D0 统一管理局部筛选、候选批次和服务验收。分支原基准与主线变化时先核绑定，只补受影响证据，各 Skill 复用同一候选生命周期与计数。

## 运行身份与产物

纯静态拓扑研究尚未绑定运行目标时，可使用带来源/版本的模型配置、硬件快照与显式假设，在当前任务说明记录条件性结论；未取证项保留未知，不伪造 Host、服务或 anchor，也不要求为静态输入启动服务。下述当前运行取证与案例绑定要求适用于新增运行及运行结论；离线报告按自身来源、身份与覆盖核验。

Host、源适配容器、独立优化容器、模型/权重、tokenizer、engine、Plugin、FlagGems-vllm、FlagGems、设备拓扑、
graph 模式、启动参数、endpoint、服务实例、客户端和 workload 必须来自当前运行取证。完整
JSON、日志、响应、样本和 Trace 保存在用户批准的远端 case 目录；本地案例记录只保存摘要、
准确路径和必要 SHA。

写回前从当前案例记录解析实际目录：新案例为 `models/<model>/<platform>/<case-id>/`，旧布局兼容读取，
不自动迁移或在平台根部另建 `optimize/`；各 Skill 写回同一案例既有 `state.yml`、优化点 Markdown 与 README。

## 拓扑探索与 Skill 衔接

以 [SOP A1.1](performance-optimization-sop.md#a11-拓扑探索)为唯一方法主线：先冻结可比的工作拓扑，必要时完成有预算的筛选/校准/代表性 E2E 选择，再投入依赖它的深度优化；不以证明全局最优作为所有工作的前置。分工和返回点如下，不新增模式或 runner：

| 能力 | 在拓扑探索中的职责与返回点 |
|---|---|
| 规划复盘 | 冻结目标/预算/工作拓扑，组织候选与实际安排执行；消费所有证据回 C2/D8，保持 D0 调度和唯一事实记录 |
| Roofline/离线分账 | 支持每 rank 容量、shape/FLOPs 与限制条件判断；纯静态只给带假设边界，不要求先有 trace/完整基线，不自行采集 |
| Profiling | 按 C0.5/C5 分析或补齐决策相关系统/通信/rank 证据，区分晚到和传输；原生校准 probe 不冒充 trace runner 已实现的能力，结果回原决策点 |
| 关键算子优化 | 绑定工作拓扑、真实 per-rank shape/group/backend/graph 做局部筛选；未定案时避免无边界特化，拓扑变化只补失效范围，服务收益另验 |
| 精度评测/诊断 | 新拓扑服务按 A4/D6 与实际身份验证，旧拓扑 gate 不直接转绑；失败定位及修复写所属案例，范围和暂停规则不变 |
| 性能评测 | 各拓扑采真实身份下的同 workload 重复服务事实，部署报告关联原始结果并控制漂移；拓扑内真实软件变更及最终正式验收仍按既有对照/模式/范围执行 |

跨拓扑部署报告不调用原生比较器来伪装同身份 passed：当前比较器只接受其实际支持的变更路径，稳定硬件/拓扑身份不能通过声明任意 `variable_paths` 绕过，也不构造无改动 candidate/revert。多副本须有实际统一入口或已验证的分流、全服务计时与结果聚合方案；现有 runner 不自动编排多服务，也不实现通用 closed-loop/业务 trace，能力缺失保留未测。候选用有限批次测得的事实不自动成为持续容量。

纯部署事实可用现有 `vllm_perf.py --config <plan.json> --service-manifest <该拓扑服务.json> --role baseline --run-id <唯一ID> --output-dir <外部目录> --dry-run` 预览，核对后移除 `--dry-run`；省略 `--comparison-contract` 时为 diagnostic 事实采集，仍须通过原生身份、预热/稳态与结果校验。D6 所需精度在执行前单独完成并记录，不向 baseline 角色传仅供 candidate 的 `--accuracy-gate`。无比较契约的 run 不能事后补契约升级为软件对照或 formal；选定拓扑后需要真实软件比较/正式验收时测前另冻契约并满足对应门禁，静态/局部证据仍按有效范围复用。

拓扑切换后的证据复用按 A1.1/C5 逐项核对 shape/layout/backend/graph/分组和实现身份；局部仍有效的证据可引用，服务 gate/E2E 与热点贡献不自动继承。已有绑定范围覆盖则复用回执，不跨 Skill 重启补证循环。纯静态任务尚无案例时将分析交回当前任务说明，正式运行前再建立所属 case；不为满足 Skill 写回而伪造状态。

## 精度评测映射

- 方法入口：`skills/inference-accuracy-evaluation/SKILL.md`；模式为 `baseline-sanity`、`minimal-regression`、`formal-gate`、`gate-check`、`flageval-api`。
- 模型精度评测统一通过 `flageval-api`。每次提交前由用户确认 `base_model_name`、`gen_kwargs` 和数据集范围，平台 `user_id` 固定为 `2714`。以平台 `request_id` 和运行目录的收据续接，在既有案例记录保存确认内容、摘要、路径和 SHA。[FlagEval runner](../evaluation/accuracy/README.md#flageval-api-评测)
- 每个新提交条目显式填写 `chip`，遵守[接口文档](https://jwolpxeehx.feishu.cn/wiki/P3dPwwlzIidK1ekez1KcQhHtnrc)的 `厂商-芯片名称` 格式；不省略后继承 `Nvidia-H100` 默认值，不以 `region` 或 Host 猜型号。项目服务提交带 `--service-manifest`，对照现场 `performance_context.platform/device_model/device_ids`，记录设备观测来源、标签和核验状态。新正式契约同时冻结完全相同的 `chip`；旧证据保留原始字段和结论。[芯片标注与本地平台映射](../evaluation/accuracy/README.md#芯片标注提交必填)
- 本项目按预冻结阈值判定正式精度。FlagEval 的每个数据集均须满足 `score >= threshold`，等于阈值视为通过。
  不再使用相对 baseline、最大允许回退或输出健康审查作为附加精度门槛。
- 快速 trial 先以代表 shape 数值和完整调用 microbenchmark 筛选；入选局部算子候选在目标平台设备补齐 reference/边界/真实目标与 fallback shape、适用 graph capture/至少两次变输入 replay；
  不逐 tile/warp/局部分支运行模型最小回归、smoke、Mixed/profile 或 GPQA。局部可保留但整模未验证、未加入当前组合，沿用已有状态/字段，不影响未变主线 gate。
  优胜/互补候选批次进入隔离候选服务后统一做 smoke/模型最小回归及代表性 targeted/必要 checkpoint；
  低风险完整精度默认按 D0 的最近正式 gate 覆盖集合与唯一已集成点累计 4–5 个，并结合风险/预算/里程碑触发 `formal-gate`，不重复计离线变体、重试或批次。
  高风险改动可先局部研究，进入服务集成批次即对组合执行既有正式精度/graph/模型验证，不强制每支先单独整模再重跑组合；缺少
  当前正式性能所需有效 gate 时仍提前触发。正式分数低于阈值后必须冻结失败组合/晋级并调用精度定位 Skill，修复或回退并
  重跑相同正式契约，新的 `score >= threshold` gate 生成前不恢复性能优化。
- `baseline-sanity` 执行当前 graph 服务的小样本功能检查。需要对数据集计分时，按已确认的范围走 `flageval-api`。
- `formal-gate` 使用 `flageval-api` 覆盖用户确认的完整数据集。事先冻结数据集 ID、平台结果名、预期样本数、分数尺度、阈值与服务身份。`acceptance.py` 复验平台回执、样本覆盖与前后服务身份，证据齐全且各集均达阈值时签发正式 gate。[正式验收命令](../evaluation/accuracy/README.md#flageval-正式验收)
- 精度服务必须显式使用 `--enable-prefix-caching`，删除相反开关，并以当前进程/runtime 取证；
  manifest 记录 `enable_prefix_caching=true`、完整启动参数、实际 `cold/warm/mixed` 状态及缓存准备。
  正式预检、执行及 gate 签发会拒绝缺失、关闭或矛盾状态；不能用性能服务的关闭配置执行精度评测。
- 精度开启→性能关闭时，通过 [performance-bind](../evaluation/accuracy/README.md#精度开启缓存与性能关闭缓存)
  核验两份真实配置、同候选身份和切换回归，签发绑定当前性能实例的 schema7 回执；不修改原分数或旧 manifest。
- 正式 gate 签发：使用
  `python3 evaluation/accuracy/acceptance.py issue --run-record <run-record.json> --output <accuracy-gate.json>`。
  输出健康信息可用 `--health-observation` 附加为诊断证据，但不改变阈值结论。
- `gate-check`：使用
  `python3 evaluation/accuracy/acceptance.py check --gate <accuracy-gate.json> --service-manifest <current-service.json>`，只读执行，不发送精度流量。
- 困难样本作为 `minimal-regression` 的显式范围，不是额外模式；未冻结版本化列表时返回 `incomplete`。
- 短精度任务使用前台进度。长任务按本地 Skill 和[观察规则](agent-execution.md#按事件观察)复用一个工具观察者，
  按事件和检查点跟进。保留用户已指定的频率和通知偏好，终态停用并记录。

## 性能评测映射

- 方法入口：`skills/inference-performance-evaluation/SKILL.md`；模式为 `baseline`、`targeted`、`checkpoint`、`formal`。
- runner：`evaluation/performance/vllm_perf.py`；计划：
  `evaluation/performance/performance_plan.py`；比较：
  `evaluation/performance/compare_performance.py`。
- `single-scenario`：从当前案例的版本化 plan 解析一个稳定 `scenario_id`。可以先对该场景运行
  `scenario-entry baseline`，随即完成定位、多轮优化和 candidate/revert，然后才为下一场景建立基线；
  默认按 P1K→P4K→P16K→P32K 顺序从正式目录中每次选择一个，不要求先跑完其他场景的 baseline。
  场景入口基线必须记录它包含的已保留候选作为
  `baseline_parent_candidate`，同一轮的 baseline/candidate/revert 使用相同缩减范围和唯一 run ID。
- `phase-decomposition`：为当前目标场景分别维护 `prefill`、`decode`、`mixed` 证据。可用客户端
  TTFT/TPOT/ITL 与 token 吞吐建立低开销代理，也可在归因不足时调用 Profiling Skill；不得把代理指标
  当作纯设备阶段时间。阶段专项以 `stage` 标识并建立自身同配置 baseline，单阶段候选必须回到父目标
  场景的 `mixed` 测量，并把另一阶段指标作为守护项。
- `milestone`：这是项目规划概念，不是本地 Skill 的新模式。可使用目标场景子集、缩短输出、减少
  请求/并发、阶段专项或其他低成本 workload；记录 `milestone_id`、`parent_target_scenario_ids`、
  与最终场景的差异、成功/停止条件和晋级验证。实际端到端测量根据范围调用本地 `targeted` 或
  `checkpoint`，达标结果不能替代固定四场景的 `full-suite`。
- `anchor-baseline`：未优化原路径在场景上的基线。它可以按场景延后采集，但在声明相对原路径的累计收益前，
  必须与最终候选在同一 full 场景集合和契约下补齐，不能用中途的场景入口基线代替。
- `deferred-baseline/recovery`：这是项目控制分支，不是本地性能 Skill 的新增通过模式。baseline 运行前
  冻结诊断时间预算；超预算仍未完成时，安全停止 benchmark 客户端并把本地 Skill 回执记录为
  `incomplete`，同时保存部分进度和服务证据。之后可以通过 `reduced-measurement` 减少输入/输出、请求或
  并发并调用 targeted 获取该 milestone 的可比数字，也可以选择 `static-first` 或 `hybrid`。当前恢复状态、
  结论、旧决策摘要和外部证据索引写入 `optimize/state.yml`，本优化点的方向、内容和效果写入
  `optimize/<experiment-id>.md`，多轮总览写入 `optimize/README.md`，不得创建逐轮或历史子目录。
  缩减 workload 的数据不构成原目标 baseline。候选满足晋级条件后，
  重新调用本地 Skill 执行目标场景或 formal；没有完成的可比 anchor 时不得计算精确加速比。
- `formal-after-major-milestone`：当前目标场景的 milestone 达到预冻结的显著提升阈值或热点发生迁移时，
  可调用本地 `formal`，只测当前一个目标场景。达到场景完成条件后切换顺序中的下一项。中间 formal 结果
  保存到 `optimize/`；全部目标完成后的最终 formal 才测固定四场景并保存到 `acceptance/`。两种生命周期
  都必须满足各自范围内相同的精度 gate、身份、重复和 baseline/candidate/revert 要求。
- `full-suite`：仅用于最终组合验收，使用预冻结 plan 的全部验收场景，不得静默遗漏。正式 purpose 还必须使用
  当前 `accuracy-gate.json` 与候选 service manifest。本项目的最小 full 集合固定为
  `p1024-d1024-c64-n128`、`p4096-d1024-c64-n128`、`p16384-d1024-c64-n128`、
  `p32768-d1024-c64-n128`；任务可增加场景但不能删除这四项。
  不支持的场景必须以 `unsupported/incomplete` 留在回执中，不能用 targeted 探针冒充完成。
- 软件对照/正式比较中，每个角色先以 `evaluation/performance/vllm_perf.py --config <plan.json> --comparison-contract <comparison.json> --service-manifest <service.json> --role <baseline|candidate|revert> --run-id <id> --output-dir <dir> --dry-run`
  预览；核对后只移除 `--dry-run`。独立运行次数、预热、测量轮和阈值从冻结 plan/comparison
  读取，不在本契约另设默认值。
  A1.1 纯部署事实采集使用上文拓扑映射的 diagnostic baseline 窄范围入口，不以省略契约解除其他门禁或取得精度暂缓授权。
- 收齐 run-record 后使用
  `python3 evaluation/performance/compare_performance.py --contract <comparison.json> --run-record <...> --output <comparison-result.json>`。
- 本项目默认性能服务的 prefix cache 关闭：启动前核对目标 CLI 支持
  `--no-enable-prefix-caching`，在 baseline/candidate/revert 启动命令中显式设置，并保存运行
  证据；仅用户明确将其作为实验变量时才能在独立契约和新基线中改变。
- profiler-on 结果不进入无 profiler 性能结论；Trace 由 `$inference-profiling` 单独管理。

## 其他本地 Skill 映射

- 精度问题记录与复现：当前案例的 `optimize/` 及批准的远端 case 目录。
- Profiling：`evaluation/performance/vllm_profile.py`、`sglang_profile.py` 和
  `trace_to_summary.py`；实际 Trace 目录和 rank/worker 覆盖必须现场核实。
  CPU 热点/等待、通信与 rank 偏斜使用该 Skill 的
  [系统诊断引用](../skills/inference-profiling/references/system-bottlenecks.md)，可直接分析有效 CPU/系统/通信报告和可比工作量，
  方法/工具选择依 [SOP C0.5](performance-optimization-sop.md#c05-症状驱动的工具选择与退出)的症状与最低成本证据分流，具体命令/产物/退出见[系统诊断工具步骤](../skills/inference-profiling/references/system-diagnosis-tools.md)；
  已有有效分析直接消费排名，已有报告按适用类型/身份核验；仅新增采集才做工具/权限预检，不要求离线分析提供活 PID。只有改变选择的缺口才升级，工具失败/部分覆盖按 C0.5 保留有边界结论，结果回同一 C2/D8，不把工具缺失变成整套重采或新循环。
  这些 trace runner 不自动采集通用 CPU/off-CPU 或通信链路报告；按产物类型单独核验，不强制设备 trace。
  仅缺 FLOPs/HBM 计数器时保留已有有效证据（若有时间线则复用），在现有 Profiling 模式下按实际厂商工具补采原生报告，
  单独校验指标、范围及绑定；这些 trace runner 不提供通用 native-counter 包装器，也不要求为补采再生成 trace。
- 规划复盘：[inference-optimization-planning](../skills/inference-optimization-planning/SKILL.md) 在每次选方向/复盘及收到新结果时，
  自动按 [SOP C0.4](performance-optimization-sop.md#c04-系统诊断自动衔接规划复盘) 检查 CPU、通信和 rank 偏斜信号；
  可能改变选择时即时分流，无需用户点名、不等待 2–3 个实验，也不要求先做 Roofline。
  有效分析直接消费，有效证据交 Profiling `analyze`，共享报告按 C5 映射覆盖、在途任务合并等待；仅缺决策相关证据时按 [C0.5](performance-optimization-sop.md#c05-症状驱动的工具选择与退出)自动选方法，在原预算/资源边界内 `capture`；
  不可用/耗尽和候选身份失效按 [SOP C5](performance-optimization-sop.md#c5-用-roofline-连接瓶颈证据与下一步实验) 保留边界与重开条件。
  分析结果回同一规划点，当前 Agent 复核当前候选/服务/阶段与角色/组绑定后，将支持、反对或 unknown 更新到统一候选排名，
  明确采纳/降级/暂缓、关键路径贡献、净收益与完整调用额外成本及首个单变量实验，沿用另一阶段/Mixed 守护和无 profiler 回验。
  沿用当前 state.yml、优化点 Markdown 和 README，不新增模式、能力 ID、schema 或门禁，不因换分支重置补证预算。
- Roofline 定位：[inference-roofline-analysis](../skills/inference-roofline-analysis/SKILL.md) 消费当前案例已有的
  阶段/shape、FLOPs、HBM 流量、计时和上限证据，输出瓶颈、上限距离及下一项可证伪实验。
  它不自行启动采集或 workload；缺口路由 Profiling，算子实验路由关键算子 Skill，排名路由规划复盘，
  收益回到无 profiler 性能 Skill。现有 runner 不自动产出全链 FLOPs/HBM 计数器，也不新增能力 ID、
  执行模式、强制记录 schema 或 native gate。计数器不可用时保留估算与缺口，不伪造实测。
  四个 Skill 的交接、有效/在途/不可用证据复用及补证停止规则统一见 [SOP C5](performance-optimization-sop.md#c5-用-roofline-连接瓶颈证据与下一步实验)；
  当前 Agent 合并并执行任务，分析结果用于原决策点，不通过互相调用展开第二套优化循环。
- 关键算子实现、测试和知识沉淀遵守 Plugin/FlagGems 源码边界及当前案例记录规则。
  通算融合、communication–compute/copy–compute overlap 与 kernel 内 prefetch/pipeline 按
  [SOP C3.1](performance-optimization-sop.md#c31-通算融合与-overlap-候选)在选方向、复盘和热点迁移时自动评估，
  按实际收益机制归 `framework`、`operator/replace` 或 `operator/improve`，结果进入同一候选排名；
  具体局部方法见[通算融合与 overlap](../skills/key-operator-opt/references/comm-compute-fusion-overlap.md)，沿用 D0 局部筛选与批次集成，不逐 trial 触发整模/Profiler/Roofline。

跨 Skill 去重统一按 SOP C5 的决策问题、候选/服务绑定、所需范围/方法与缺口判断，复用有边界的 unknown/不可用结论。
新文件/SHA、换问题名称或入口不等于决策进展；只有实质改变覆盖/可靠性、机制或下一步的变化才重入，
已知阻塞还须满足原重开条件，保持同一总预算与尝试历史。`analyze` 不采集；`reprofile` 需可比旧证据且仍有新采缺口，
已有材料充分则直接分析，无可比旧证据则仅 `capture` 必需范围并注明比较边界。

无 profiler 验证依 [SOP D7](performance-optimization-sop.md#d7-性能场景与分层测试频率)核对已有合法原生结果/在途任务的身份、范围、契约与正确性前提；
同批合法 checkpoint/formal 可直接满足其覆盖的代表性 targeted/守护要求，formal 亦可支持更窄 checkpoint；保留原 purpose/回执，不按固定模式顺序重跑，不把 targeted 追认为 formal 或将复用当独立重复。
在途 formal/checkpoint 已覆盖则等待，未覆盖部分按 D0 的依赖/资源规则另行安排，不并发争抢；仅诊断补证或局部变体不新增整模测试，不省略集成里程碑、正式范围与当前服务/精度绑定检查。

### 离线分析辅助工具

[集成说明](analysis-tooling-integration.md)维护 trace 分层与 overlap/fusion、上游 PR 检索、显存/KV 分账、shape/FLOPs 估算和离线 CLI 参数检查的路由。具体输入和命令分别位于现有 Profiling、关键算子、Roofline 引用与性能工具说明中，按当前问题加载。

这些工具只读取明确提供的文件，不连接目标服务、不执行输入命令，不新增 Skill 能力 ID、评测模式或原生 gate。报告是外部诊断 sidecar；在当前优化点已有的 evidence/hypothesis/next-action 记录其路径、SHA、适用范围及决策影响，不新增模型历史目录或必填 schema。离线文件哈希只绑定所读文件，现场服务、rank、graph 和实现命中仍由原流程核实。

## 生命周期和结论

优化容器、共享服务、源码修改和破坏性操作的授权仍由 `AGENTS.md` 管理。本地 Skill 不扩大
授权。正式精度的业务通过条件只是 `score >= threshold`；原生 gate 和 run-record 用于证明
指标、阈值和服务身份未被替换，它们的证据有效性检查不是第二个精度门槛。

## 人工交接与项目验收映射

人工暂停、接管、补交原生回执和恢复统一使用 [执行记录协议](agent-execution.md#人工暂停接管和恢复)。
Skill 仍决定测量方法，操作者可以是人；原生 runner、身份绑定及验收器保持一致。
新案例采用 `case_records.py` 的 case 级身份和紧凑视图，旧案例不自动迁移。

项目最终验收由 `evaluation/performance/final_acceptance.py` 包装原生比较器：测量前
`prepare` 冻结 `project_scope`，测量后 `check` 核验生命周期、基线身份、四场景和阶段证据。
`compare_performance.py` 的 passed 仍只表示对应比较契约通过，不自行代表全项目完成。
规划字段留在案例文档，runner 仅接收其支持的原生字段。
