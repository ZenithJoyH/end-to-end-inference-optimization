# 实验契约与记录格式

[文档总导航](README.md)

## 阅读导航

- [1. Workload 和可比性](#1-workload-和可比性)
- [2. 指标和决策](#2-指标和决策)
- [3. 实验记录最小字段](#3-实验记录最小字段)
- [4. 最终报告](#4-最终报告)
- [项目范围冻结与人工变更](#项目范围冻结与人工变更)

本文件维护 workload 可比性、指标决策、实验 schema 和报告字段，供 AGENTS 与 SOP 共同引用。未知指标保持 `null`；历史记录不自动升级为符合新规则。

新案例同时记录 `policy_version`、`policy_date`、`acceptance_scope`（`formal|performance_only|diagnostic`）、`accuracy_status` 和 `performance_status`。用户暂缓正式精度时使用 `performance_only` 并引用明确指示；不得因此填写正式门禁 passed。

历史记录保留原 schema 和测量结果。规则版本不明时写 `null`；缺少镜像谱系、挂载 diff、权重指纹等证据时列为缺口，不能通过改字段名补造已通过状态。当前状态与历史测量分开记录；任何环境变更后的测量另建记录。

## 1. Workload 和可比性

正式比较必须固定并记录：

- 输入、输出 token 长度及其分布
- 并发、请求数、到达模式和请求速率
- 数据集、随机种子、prompt 模板和 endpoint
- EOS 策略、采样参数和最大生成长度
- 模型、tokenizer、dtype、量化和权重 revision
- graph、TP/PP/EP/DP、KV cache 和 prefix cache 配置
- Host、设备数量与拓扑、容器镜像和软件 revision
- 预热轮数、正式轮数、失败和超时处理方式
- 稳态准入指标、窗口、波动阈值，以及冷启动是否属于明确优化目标

默认 vLLM 性能比较的 baseline、candidate 和 revert 服务均在启动时显式追加 `--no-enable-prefix-caching`；不要求追加 `--no-enable-log-requests`。服务 manifest 的 `launch_config.enable_prefix_caching` 记录为 `false`，`performance_context.prefix_cache_state` 记录为 `disabled`，并保存进程/runtime 侧证据。只有 prefix cache 被用户明确声明为主要变量时才允许例外；此时必须建立独立基线并记录缓存准备、复用比例和命中证据。

精度评测则必须显式开启 `--enable-prefix-caching` 并核验运行状态，不能沿用上述性能关闭配置。精度与性能保存各自真实 manifest；同候选仅切换缓存策略时，按 [performance-bind](../evaluation/accuracy/README.md#精度开启缓存与性能关闭缓存) 核验并绑定性能实例。不得把开启缓存的精度分数描述为关闭缓存下重新测得的分数。

以下维度存在未声明或未控制的差异时，不能归因为优化收益：

- 不同硬件或设备数量
- 不同长度、并发、请求数或到达模式
- `/v1/completions` 与 `/v1/chat/completions`
- `ignore_eos` 开启与关闭
- 随机 token workload 与真实对话 workload
- profiler 开启与关闭
- graph 请求模式、实际 capture/replay 与 backend
- 精度、量化、采样或 cache 配置不同
- 一方包含失败请求而另一方不包含

随机 workload 用于受控吞吐和延迟分析；真实或代表性数据用于业务结论。两类结果分开报告。

默认 `performance_objective=steady_state`、`cold_start_in_scope=false`。服务首请求、首批次和预热轮不进入
正式性能聚合，也不单独决定下一项优化；它们用于诊断编译、graph capture、allocator、cache 或客户端建连。
稳态判据和首轮处理必须在测量前冻结。不得在看到性能后事后删除首个正式测量轮；如果它仍处于过渡态，
本轮标记 `incomplete`，修改契约版本后对所有比较角色重跑。

### 性能场景和执行层级

本项目的正式目标场景目录固定为 `p1024-d1024-c64-n128`、`p4096-d1024-c64-n128`、`p16384-d1024-c64-n128` 和 `p32768-d1024-c64-n128`。四项均为 finite batch，P/D/C/N 分别是输入 token、输出 token、并发上限和请求数。它们约束正式测试结果，不要求每轮原样执行；模型或平台不支持时保留该项并记录 `unsupported/incomplete`，不能静默省略。任务可增加额外业务场景，但不能覆盖或替换这组目录。

目标场景默认按 `p1024 → p4096 → p16384 → p32768` 顺序每次选取一个。每个目标场景独立经历入口 baseline、milestone、优化、当前场景 formal 和完成决策；达到预冻结的场景完成条件后才切换下一项。中间 formal 的 `scenario_ids` 只需包含当前目标场景，最终 formal 才必须包含全部 `required_acceptance_scenario_ids`。

大模型或单轮较慢时，不要求每个优化点重复完整矩阵，也不要求先跑完全部场景基线。可以按场景串行闭环：先冻结一个稳定 `scenario_id` 及其 workload，建立当前代码状态的入口基线，完成该场景的定位和优化，再进入下一场景。例如：`4k-1k baseline → 4k-1k optimize → 16k-1k baseline → 16k-1k optimize`。

场景入口基线（`scenario-entry`）反映进入该场景时已保留的优化组合，用于判定该场景闭环的增量收益。原始未优化状态的基线（`anchor`）用于判定最终累计收益。如果某场景进入时已包含前序优化，必须记录 `baseline_parent_candidate`，不能把该入口基线冒充原始 anchor。在声明相对原路径的整体收益前，需要在最终 full 场景集合上补齐可比的 anchor baseline 和最终 candidate。

场景目录可以在任务开始时一次冻结，也可以在每个新场景首次 baseline 之前逐步追加；修改时保留版本和理由。最终要声明的验收场景集合必须在最终 full 测量前冻结，不能根据已看到的候选结果删除负优化场景。单轮记录 `test_scope`：`targeted` 只支持目标场景结论，`checkpoint` 支持列出的受影响场景，`full` 才支持最终验收集合。

targeted 可以减少请求数、重复轮和场景数，但同一实验的 baseline/candidate/revert 必须使用相同缩减配置，并记录相对正式场景省略了什么。选择依据在测量前固定；不能根据结果挑选通过的场景。调度、KV、batch、graph、公共 dispatch 或通信改动按影响面升级到 checkpoint。最终 full 的范围是预冻结的代表性场景，不要求穷举所有 shape。

中间 `milestone` 可以改变输入长度、输出长度、并发、请求数或测试层次，也可以采用阶段专项和 microbenchmark。它必须通过 `parent_target_scenario_ids` 映射回最终目标，记录 `workload_delta`、成功/停止条件及 `promotion_validation`。milestone 内部的 A/B 必须可比，但其结果不能与不同 workload 的目标 baseline 直接计算加速比。

### 并行探索与局部验证范围

按 [SOP D0](performance-optimization-sop.md#d0-并行探索局部筛选与批次集成)，单变量约束属于每个独立实验对照，不要求全任务串行。资源足够时自动并行有限多个有价值方向，沿用既有任务/实验记录保存执行者、依赖、私有源码与实际导入、缓存、服务实例/端口、设备/CPU/内存/NIC 预算、可比 baseline/候选身份和停止/集成条件，不新增必填 schema。

相同源码写入、同设备测量、同服务启停或共享 NIC/CPU/内存争用串行或先隔离；其他独立分析/开发可继续。可在已核验优化容器内隔离真实源码/进程/缓存，无需为每个离线参数另建容器；新建容器/服务仍满足原镜像/挂载、身份与端口门禁，不修改共享原状态或扩大 Host 授权。每实验固定自身 reference/原路径、shape/dtype/graph/缓存及实际设备与资源放置，不能让其他并行方向成为未声明的测量竞争。局部 baseline 是对应完整调用的原路径，不要求为每个局部变体重建整模 baseline；服务集成使用真实同配置场景 baseline。

局部筛选、入选完整局部验证、pending、候选服务批次与主线 retained 的唯一共同生命周期以 [SOP D0](performance-optimization-sop.md#d0-并行探索局部筛选与批次集成)为准。快速部分通过不能标局部完整通过；pending 不加入当前组合，也不填写模型/GPQA/Mixed passed。分支回收时按 D0 比较原基准组合与当前主线、重基并只补受影响的局部验证，不转绑旧服务性能/gate；记录每点稳定 ID、实现身份、依赖、补丁和回退入口，低风险 4–5 依 D0 与最近正式 gate 覆盖集合唯一计数，不按 trial/重试/重复批次增加。

集成里程碑沿用 D0/D6 的模型、graph 与风险精度要求；高风险批次是对冻结组合立即完整精度一次，不是先逐成员整模再重跑组合。性能证据按 [D7](performance-optimization-sop.md#d7-性能场景与分层测试频率)覆盖复用：已有合法同批 checkpoint/formal 能满足代表性 targeted/守护时直接使用原回执，不固定逐模式重跑、不追认 targeted 为 formal。失败按 D0 限域冻结/二分，共同 baseline/环境存疑暂停所有受影响分支；最终精度、四场景和身份门禁不变。

局部收益、集成组合收益和已消融单点贡献分别说明；未消融的独立端到端贡献保持 unknown，不把局部加速相加，也不机械要求每点消融。批次大小按价值、风险、资源与预算选择，冻结待验范围与集成触发，不设新固定批大小、不无限积压未验候选；未覆盖模型验证的记录保持相应 `not_run/incomplete`。

### Prefill、Decode 与 Mixed 阶段契约

每个当前目标场景在选择优化方向前分别记录 `prefill`、`decode`、`mixed` 三个视图。Prefill 关注 prompt 处理、TTFT/input-token 吞吐和实际 shape；Decode 关注自回归循环、TPOT/ITL/output-token 吞吐、KV 访问和实际 batch；Mixed 关注两个阶段并存时的调度干扰、排队、资源竞争及完整端到端结果。每个视图记录证据方法、主/守护指标、热点、置信度和状态；证据不足使用 `unknown/incomplete`，不强行归因。

TTFT 和 TPOT/ITL 是客户端可见代理指标，不自动等于纯 Prefill 或 Decode 设备时间。使用阶段专项 workload 时，记录 `phase_isolation_method`、相对父目标场景的 workload 差异和不可避免的残余阶段/调度成本，并为该专项建立同配置 baseline/candidate。Prefill 改动守护 Decode 与 Mixed，Decode 改动守护 Prefill 与 Mixed；任何阶段专项收益必须回到父目标场景的 Mixed workload 验证后才能成为场景完成证据。

每次 baseline 尝试可以预先设置诊断时间预算。到达预算仍未完成时，保留部分证据并标记 `deferred-too-slow/incomplete`，随后选择 `reduced-measurement`、`static-first` 或 `hybrid`。缩减测量可减少输入/输出长度、请求数或并发，建立自身可比 baseline/candidate 并输出明确的 milestone 性能数据；该数据不能冒充原目标 baseline。候选达到预记录的晋级条件后，再补目标场景数据。原路径在相同契约下仍未完成时，只能记录带 workload、计时边界和预算的有界结论。

当 milestone 达到任务预冻结的显著提升阈值，或当前场景主要瓶颈发生迁移时，可以触发只覆盖当前目标场景的中间 `formal`。该场景达到完成条件后切换下一目标。最终 formal 才覆盖全部四场景。中间和最终 formal 使用相同的可比性与证据要求，但归档位置和结论生命周期不同：中间结果进入 `optimize/`，最终组合结果进入 `acceptance/`。

若以上维度本身就是预先声明的主要变量，例如 cache 开关、graph 模式或服务并行配置，可以进行受控 A/B；其余条件固定，明确新增资源、语义及 SLO 取舍。不同卡数/硬件的容量或成本研究单列，不称为同硬件的软件加速比。该规则不扩大权重、量化、共享环境等修改授权。

### 拓扑探索的比较与记录（按需）

按 [SOP A1.1](performance-optimization-sop.md#a11-拓扑探索)在现有实验记录中声明以下口径，不新增 runner 必填字段或测量模式：

- **比较问题与变量**：固定硬件预算的部署方案比较，或不同卡数/硬件的容量成本研究；列出候选 TP/PP/DP/EP、实际 rank/group/设备/节点/NUMA/NIC 映射及去重后的总设备数。并行分解/分组可作为一个主要变量，必要联动配置及原因逐项声明；其他模型/软件、精度、缓存、workload 与资源条件固定。拓扑导致的 shape、batch/KV 工作点差异是需分析的结果，不能伪装成固定不变。
- **三层证据**：静态假设、来源/版本、每 rank 显存分账与预计瓶颈；校准 shape/消息量/group、方法/工具、窗口、冷/热与重复、误差及模型修正；端到端各轮原生结果、主/守护指标、正确性/graph/精度状态。估算、局部实测和整模实测分列；标明候选的筛选/校准/整模验证范围及晋级/停止条件，未知值为 `null`，不借静态排序填写实测通过。
- **全服务负载**：多副本比较按同一总 workload、负载模式和客户端计时口径覆盖全部副本，记录分流、每副本实际负载/完成量与资源竞争；固定并发时不能把原总并发再分配给每个副本。容量扫描使用相同 offered-load 点与 SLO 定义，汇总全服务同时满足 SLO 的 goodput、失败和队列，不能简单乘副本数或平均各副本 P99。
- **身份与结论**：每个独立整模拓扑按[产物契约](model-artifact-contract.md#拓扑探索的跨案例关联)绑定各自 case/anchor、配置/服务身份与原始证据，原记录只关联比较结果。相同硬件预算且拓扑为预声明变量时，可报告部署方案差异及有明确分母的比值；不计作原拓扑案例内累计软件加速。不同硬件/卡数单列成本容量研究。纯部署选择采各拓扑的重复基线，并预冻结参考拓扑复测/顺序/漂移规则，不构造无改动 candidate/revert；拓扑内真实软件变更才执行其 baseline/candidate/revert 对照。结论限于列出的已测候选和负载，保留未测、失败、淘汰及精度/正式范围未完成项。

沿用 D0 的任务/资源/预算记录与 D6/D7 的服务晋级和最终验收。部署选择不要求每个被淘汰拓扑先完成最终四场景；对选定拓扑声明正式完成时，低成本校准和缩减 E2E 不替代正式四场景，已有同身份同范围回执直接复用。跨案例部署汇总不是原生 `project_scope` 正式通过：原生比较器/验收器仅使用其 schema 实际支持的声明变量和身份；当前稳定拓扑/硬件变化不能用任意 `variable_paths` 绕过，不支持的跨拓扑比较以绑定原始结果的报告呈现，不改字段伪造同身份或工具 passed。

### 负载模式与结论范围

| `load_mode` | 生成方式 | 可支持的结论 |
|---|---|---|
| `finite_batch` | 有限请求集中提交，可加并发上限；计入填充和排空 | 该批次完成时间、吞吐和延迟；N 等于并发时通常只有一波请求 |
| `closed_loop` | 在约定持续窗口内，请求完成后补充以维持并发 | 对应并发下的持续表现；记录实际驻留和窗口，不能由短批次推定 |
| `open_loop` | 按独立到达时间表发出请求，可重放真实 trace | 对应到达率及 burst 下的 SLO/容量；记录客户端限流和未发出请求 |

请求数、持续时间、停止/排空条件与客户端队列计时方式必须同时清楚。需要容量结论时扫描代表性负载点，记录 offered/issued/completed rate、失败/超时、队列变化，以及同一请求同时满足全部 SLO 的成功请求数/测量秒数（goodput）。不能把分别满足 TTFT 和 TPOT 的请求数量相加。持续积压时不称为可持续容量；不为普通局部实验强制完整扫描。[vLLM 到达率/并发与 goodput 参数](https://docs.vllm.ai/en/v0.24.0/cli/bench/serve/)、[MLCommons 负载曲线方法](https://mlcommons.org/benchmarks/endpoints/)

`ignore_eos` 和固定长度适合受控计算量比较。业务测量另行保留自然 EOS、真实长度/前缀复用/采样及推理模式，不能把强制生成的 token 全部视为业务有效产出。

## 2. 指标和决策

任务开始时定义：

```text
主指标：本轮必须改善的指标
守护指标：不得明显回退的正确性、稳定性、尾延迟、显存或成本指标
通过门槛：相对提升、绝对 SLO 和允许波动
```

若用户未指定门槛，Agent 只报告客观差异和不确定性，不自行宣布“达标”。

优化取舍规则：

- 正确性和稳定性是硬门槛。
- 业务 SLO 优先于孤立峰值吞吐。
- 尾延迟不能被平均值掩盖。
- 吞吐提升同时报告设备数量、显存和功耗变化。
- 显存换吞吐、TTFT 换 TPOT、prefill 换 decode 等取舍必须显式说明。

### 计时和汇总口径

- 记录客户端版本、命令、原生结果 schema、计时起止、是否包含客户端排队/分词/网络；服务内部延迟与客户端端到端延迟分列。
- TTFT 明确首个有效内容还是首个流式事件；角色/空事件不能在未说明时当作首 token。TPOT 通常是每请求 `(总延迟 - TTFT)/(输出 token 数 - 1)`，单 token 请求不适用。
- ITL 说明统计对象是 token 还是响应 chunk，是否按 chunk token 数归一化；一个 chunk 可能包含多个 token，不能从其到达时间还原真实逐 token 时间。不同客户端的同名指标不能直接混用。[GenAI-Perf 指标定义](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/perf_benchmark/genai-perf-README.html#metrics)
- 吞吐写清分子与完整测量窗口；跨轮聚合若采用总 token/总时长，与轮吞吐均值分别命名。百分位来自对应样本，不平均各轮 P99 后称为总体 P99；保留每轮、每进程结果和有效样本量。
- 失败、超时和未完成请求不能静默从 SLO 分母消失。失败轮可保留诊断证据，不能当作完整成功轮参与最终收益。
- 主指标与必要守护指标必须为可解释的有限数；缺失用 `null` 并保持验收未完成。资源采样注明范围、间隔与每设备口径；采样峰值不冒充绝对峰值，瞬时功率不推导能耗。

### Roofline 诊断记录（按需）

当使用 Roofline 支持瓶颈判断或候选排名时，在当前优化点 Markdown 中保存下列口径，方法见 [SOP C5](performance-optimization-sop.md#c5-用-roofline-连接瓶颈证据与下一步实验)与 [Roofline Skill](../skills/inference-roofline-analysis/SKILL.md)：

- **绑定与范围**：scenario、当前候选/服务身份、稳态窗口、phase、rank/worker、kernel/range 与调用数、实际 shape/batch/query/KV 长度、dtype/量化及 graph 路径；阶段切分方法、mixed 共享事件与覆盖缺口。
- **采集与来源**：工具/版本、指标全名/单位/公式、原始产物路径与必要 SHA、replay/cache/clock/concurrency 设置；哪些值为硬件实测，哪些来自 shape/算法估算或外推。采样或代表性 kernel 数据不得无标注地外推成全阶段实测。
- **分子与时间**：`F_algo` 与可取得的 `F_exec`、HBM read/write bytes、计时边界，是否包含空隙/通信；统计按 kernel 或完整阶段分别报告。缺失用 `null`，不能用显存占用代替流量，不能把客户端 TTFT/ITL 直接用作 kernel 时间。
- **屋顶与距离**：算力/带宽上限的来源和适用精度、执行单元、稀疏/分区/频率口径；计算强度、实际 FLOP/s、实际带宽、Roofline 效率与限制。规格和实测校准屋顶分列，不混算；公式超过 100% 时先排查口径和采集误差。
- **决策闭环**：支持/反对瓶颈假设的证据、可消除流量/计算/等待、关键路径贡献、下一项 `framework`/`operator/replace`/`operator/improve` 实验、预测变化、守护项与停止条件；链接正确性、graph、无 profiler Mixed 结果及优化后热点迁移。

用于下一轮排序时，按 [SOP C2](performance-optimization-sop.md#c2-生成并维护实际候选排名)和[净收益方法](../skills/inference-roofline-analysis/references/roofline.md#热点筛选与净收益排序)在同一候选表/优化点记录中补充：目标指标/统计单位；热点保留或不深入分析的原因；原始热点时间、目标窗口及关键路径占比/竞争证据；真实 shape/调用覆盖是否已加权；固定工作量或减少 F/Q 的空间假设；新增完整调用成本；重叠依赖与新路径估算；主指标净收益区间、证据来源/置信度及实现验证成本；采纳/降级/暂缓理由、首个证伪实验和重排触发条件。没有依据的项保留未知，不给各阶段 P99 相加或从单轮时间推造吞吐/SLO 收益。上述为按需诊断记录，不增加 runner 必填字段或 schema。

`profiling`、阶段分析、候选假设和规划字段继续保存摘要及证据链接，不增加必填 YAML 字段或更改 runner/native gate。计数器缺失只限制相应 Roofline 结论：保留 `estimated/incomplete` 及补证条件，仍可依据其他有效证据开展已授权实验。Roofline 效率与模型上限空间不是正式性能通过阈值，不追认历史记录为已测。

## 3. 实验记录最小字段

下面是记录格式，不是已实现的自动 schema 校验器；当前工具覆盖情况见[性能入口](../evaluation/performance/README.md)。具体 warmup/统计执行规则见 SOP B1/D5。不适用项说明原因，未知项保持空值，历史记录保留原版本。

工具配置与本节记录分别维护：`plan.example.json` 的 schema 1 用于实际 benchmark 计划，`comparison.example.json` 的 schema 1 用于预冻结比较阈值，精度 contract/gate 使用自己的 schema。性能执行器保存有效计划和 SHA；比较器只接受同一比较契约下的原始运行证据，不直接消费本节 YAML 或历史汇总。主指标、守护和可声明变量的实际支持范围以[工具文档](../evaluation/performance/README.md)为准。

```yaml
schema_version: 3
policy_version: "0.15"
policy_date: "2026-09-07"
acceptance_scope: diagnostic
accuracy_status: incomplete
performance_status: incomplete
experiment_id: YYYYMMDD-HHMM-short-name
experiment_markdown: models/<model>/<platform>/<case-id>/optimize/<experiment-id>.md
objective: ""
status: planned
adaptation_handoff:
  source_project: null  # 用户指定时可为 /Users/baai/Documents/ChatGPT/新模型适配
  source_model_or_case: ""
  source_paths: []
  read_at: null
  source_revision_or_sha: ""
  imported_facts: ""  # 容器、模型路径、平台、启动参数、revision、挂载、评测状态、已知问题
  runtime_reverification: ""
accuracy_evaluation:
  skill: inference-accuracy-evaluation
  mode: minimal-regression  # baseline-sanity | minimal-regression | formal-gate | gate-check
  metric: ""
  score: null
  threshold: null
  criterion: score_greater_than_or_equal_to_threshold
  covered_experiment_ids: []
  result: incomplete  # passed | failed | incomplete
  evidence: ""
  next_trigger: ""
  progress_monitor:
    kind: foreground  # foreground | heartbeat；按用户已给出的监控要求选择
    interval_minutes: null  # heartbeat 时填写
    automation_id: ""
    automation_name: ""
    status: not_created  # not_created | active | paused | deleted | unavailable | waived
    monitored_process_and_artifacts: ""
    last_notification_at: null
    cleanup_evidence: ""
accuracy_diagnosis:
  skill: inference-accuracy-diagnosis
  issue_id: ""
  trigger: ""
  status: not_triggered  # not_triggered | investigating | measurement-invalid | suspected | confirmed | resolved | not-reproduced
  last_known_good_identity: ""
  failing_candidate_identity: ""
  failing_evidence: ""
  minimal_reproducer: ""
  isolated_boundary_or_change: ""
  root_cause_confidence: ""
  fix_or_rollback: ""
  revalidation_evidence: ""
  performance_may_resume: false
performance_evaluation:
  skill: inference-performance-evaluation
  mode: targeted  # baseline | targeted | checkpoint | formal
  target_catalog_version: e2e-four-scenarios-v1
  required_acceptance_scenario_ids:
    - p1024-d1024-c64-n128
    - p4096-d1024-c64-n128
    - p16384-d1024-c64-n128
    - p32768-d1024-c64-n128
  scenario_ids: []
  target_scenario_order:  # 每次从中顺序选取一个
    - p1024-d1024-c64-n128
    - p4096-d1024-c64-n128
    - p16384-d1024-c64-n128
    - p32768-d1024-c64-n128
  current_target_scenario_id: null
  target_scenario_completion_criteria: ""
  target_scenario_status: null  # pending | optimizing | formally-checked | complete | incomplete
  milestone_id: null
  parent_target_scenario_ids: []
  milestone_workload_delta: ""
  milestone_success_criteria: ""
  milestone_stop_condition: ""
  promotion_validation: ""
  formal_trigger: null  # major-milestone | hotspot-migration | final-acceptance
  major_improvement_threshold: ""  # 结果出现前冻结；指标和幅度由任务定义
  formal_run_lifecycle: null  # intermediate-single-target | final-all-targets
  scenario_sequence_index: null
  baseline_kind: null  # anchor | scenario-entry
  baseline_parent_candidate: ""  # scenario-entry 时填写已保留组合身份
  baseline_status: null  # planned | running | complete | deferred-too-slow | failed | incomplete
  diagnostic_time_budget_seconds: null  # baseline 启动前冻结
  baseline_attempt_elapsed_seconds: null
  baseline_partial_evidence: ""  # 完成/失败请求数、最后进度、日志和服务状态
  baseline_recovery_strategy: null  # reduced-measurement | static-first | hybrid
  reduced_measurement_plan: ""
  static_analysis_evidence: ""
  measurement_resume_condition: ""  # 如：代表性探针在记录预算内完成
  phase_analysis:
    prefill:
      status: unknown  # unknown | measured | profiled | optimized | incomplete
      evidence_method: ""  # client-proxy | service-internal | trace | phase-focused-workload
      phase_isolation_method: ""
      residual_costs: ""
      main_and_guard_metrics: {}
      shape_and_hotspot_summary: ""
    decode:
      status: unknown
      evidence_method: ""
      phase_isolation_method: ""
      residual_costs: ""
      main_and_guard_metrics: {}
      shape_and_hotspot_summary: ""
    mixed:
      status: unknown
      evidence_method: ""
      main_and_guard_metrics: {}
      interference_summary: ""
    cross_phase_guard_result: incomplete  # passed | failed | incomplete
  incremental_comparison: ""  # scenario-entry baseline -> scenario candidate
  anchor_comparison: ""  # anchor baseline -> final candidate，通常在 full 阶段填写
  numeric_speedup_claim_allowed: false
  result: incomplete  # passed | failed | incomplete
  evidence: ""
  conclusion_boundary: ""
  next_trigger: ""
profiling:
  skill: inference-profiling
  mode: null  # capture | analyze | reprofile
  scenario_ids: []
  result: not_run  # not_run | passed | failed | incomplete
  trace_evidence: ""
  worker_rank_coverage: ""
  phase_coverage: []  # prefill | decode | mixed
  phase_boundary_evidence: ""
  hotspot_summary: ""
  next_action: ""
planning_review:
  skill: inference-optimization-planning
  review_id: ""
  covered_experiment_ids: []
  evidence_cutoff: ""
  result: not_run  # not_run | complete | incomplete
  current_combined_candidate: ""
  cumulative_evidence: ""
  ranked_next_directions: []
  immediate_next_experiment: ""
  next_trigger: ""
target:
  model: ""
  model_path: ""
  weight_revision: ""
  platform: ""
  host: ""
  remote_scope: local-only  # remote | local-only；必须显式声明，Agent 不得自行填 remote
  remote_work_root: ""  # 仅由用户给出或确认的目标 Host 绝对路径；未提供/未继承时为空
  remote_case_dir: ""  # remote_work_root 下唯一的 case-id 子目录
  remote_authorized_by: ""  # user | inherited；remote_scope=remote 时必填
  remote_inherited_from: ""  # 仅 inherited：来源案例 id 或记录路径
  remote_authorized_at: ""  # YYYY-MM-DD：用户给出或确认该根的日期
  remote_workspace_evidence: ""  # 规范路径、owner/权限、空间及符号链接检查
  source_container_name: ""
  optimization_container_name: ""
  source_image_ref: ""
  source_image_id: ""
  optimization_image_id: ""
  image_lineage: unverified  # unverified | verified | failed
  source_mount_manifest: ""
  optimization_mount_manifest: ""
  mount_diff: ""
  mount_parity: unverified  # unverified | passed | failed
runtime:
  engine: ""
  engine_revision: ""
  plugin_revision: ""
  flaggems_revision: ""
  mode: graph
  dtype: ""
  quantization: ""
  tensor_parallel: null
  pipeline_parallel: null
  expert_parallel: null
  data_parallel: null
  total_devices: null
  serving_replicas: null
  rank_topology_evidence: ""
  graph:
    requested_mode: null
    effective_mode: null
    capture_sizes: []
    attention_backend: null
    hit_evidence: ""
  kv:
    capacity: null  # 注明单位
    preemption_recompute_evidence: ""
  launch_args:
    - --no-enable-prefix-caching
workload:
  scenario_id: ""
  scenario_sequence_index: null
  stage: null  # prefill | decode | mixed；正式目标场景为 mixed，阶段专项需记录隔离方法与残余成本
  test_scope: targeted  # targeted | checkpoint | full
  scenario_purpose: ""  # 目标瓶颈、哨兵或最终验收
  acceptance_scenario: false
  omitted_acceptance_scenarios: []
  selection_reason: ""
  dataset: ""
  dataset_sha256: null
  endpoint: ""
  load_mode: null  # finite_batch | closed_loop | open_loop
  requests: null
  concurrency: null
  request_rate_rps: null
  arrival_distribution: null
  duration_s: null
  drain_policy: ""
  client_queue_timing: ""
  input_tokens: ""
  output_tokens: ""
  generation_config: {}  # EOS、采样、模板及推理模式
  seed: null
  prefix_cache_state: null  # cold | warm | mixed | disabled | not_observed
  prefix_reuse_fraction: null
  cache_hit_evidence: ""
measurement:
  client_revision: ""
  result_schema: ""
  performance_objective: steady_state  # steady_state | cold_start；默认 steady_state
  cold_start_in_scope: false
  required_metrics: []
  slo: {}  # 指标、阈值、单位和分母定义；未定义不得声称达标
  warmup:
    shapes: []
    completion_rule: ""
    max_budget_s: null
    state_restore_and_queue_drain: ""
  steady_state_admission:
    metric: ""
    window: null
    max_relative_spread: null
    first_measured_round_policy: retain_or_incomplete  # 禁止事后丢弃
  repeats:
    rounds_per_process: null
    independent_processes: null
    configuration_order: []
    aggregation_and_uncertainty: ""
  search_budget: ""
  confirmation_workload: ""
  next_checkpoint_trigger: ""
stability:
  status: not_run  # not_run | passed | failed | incomplete | not_applicable
  duration_s: null
  load_cycle: ""
  idle_resume: ""
  sanity_and_resource_checks: ""
  failure_and_stop_rules: ""
  evidence: ""
change:
  optimization_layer: null  # framework | operator
  operator_strategy: null  # replace | improve；framework 时为 null
  hypothesis: ""
  primary_variable: ""
  files: []
engineering_review:  # 涉及 Plugin 或算子接入/修改时填写；均不涉及才 not_applicable
  status: pending  # pending | passed | needs_revision | not_applicable
  standard: docs/plugin-development-standard-v1.md  # 以下兼容字段属于 Plugin；纯算子实验设 null
  standard_sha256: 09dcc59eea50b14c76fbf63e0d9ee8088cec01b0a164af4e4d15d9b60d23b787
  applicable_clauses: []  # 按规范任务索引选择 A1–H10；跨类型取并集
  clause_checks: []  # 条目包含 clause、result、evidence、reason；未执行填 not_run，不适用说明原因
  recommendation_deviations: []  # 【应该】条款偏离时记录 clause、reason、alternative_validation
  operator_standard:  # 算子接入/修改填写；纯 Plugin 实验 status=not_applicable
    status: pending  # pending | passed | needs_revision | not_applicable
    standard: docs/operator-development-standard.md
    standard_sha256: null  # 本地执行版的实际 SHA；不是 Downloads 源文件 SHA
    repositories: []  # FlagGems | FlagGems-vllm；以任务真实修改/接入范围填写
    ownership: []  # symbol、repository、aten_schema/overload 或 fusion_api、reason；ATen / vLLM 融合分开记录
    applicable_clauses: []  # 算子规范 A1–F6，按任务取并集；包含适用项目特例
    clause_checks: []  # clause、result、evidence、reason；覆盖公开调用/分发命中、契约、graph、benchmark 等适用项
    recommendation_deviations: []  # clause、reason、alternative_validation
  design_record: ""  # optimize 中的设计归属、支持范围和非目标影响
  pr_readiness: experimental  # experimental | needs_revision | ready_for_review
  compatibility_evidence: []
  untested_scope: []
  cross_repo_dependencies: []
results:
  correctness: ""
  successful_requests: null
  failed_requests: null
  request_throughput_rps: null
  offered_rate_rps: null
  issued_rate_rps: null
  goodput_rps: null
  slo_attainment_fraction: null
  queue_trend: null
  output_throughput_tps: null
  total_throughput_tps: null
  ttft_p50_ms: null
  ttft_p95_ms: null
  ttft_p99_ms: null
  tpot_p50_ms: null
  tpot_p95_ms: null
  tpot_p99_ms: null
  itl_p99_ms: null
  e2e_p99_ms: null
  peak_memory_gb: null
decision: pending
artifacts:
  raw_results: ""  # 可记录 remote_case_dir 下的绝对路径与 SHA
  logs: ""
  traces: ""
  remote_manifest: ""  # 远程文件清单、大小、校验和与留存状态
notes: ""
```

不可用指标保持 `null`，不得用 `0` 伪装已测量。

利用平台 FlagTree/Triton 特性进行算子特化时，复用上述 schema，不新增实验类别或测量模式。按 [SOP C4](performance-optimization-sop.md#c4-利用平台编译器特性做算子特化)，在 `change.hypothesis` 和 `primary_variable` 中明确单个特性与预期减少的成本；由 `engineering_review.design_record` 指向同一优化点 Markdown，记录目标编译器/SDK 身份、具体原语与能力证据、适用阶段和 shape、guard/fallback、普通 Triton 对照、IR/运行命中及正确性/graph/完整调用/端到端结果。保留未支持、未测、等价代码和负优化结论，不能用 API 替换或局部加速直接推定端到端收益。若改动的是 FlagTree，`primary_variable` 记录具体编译规则或补丁，固定算子源码。优化点文档记录原构建、候选和回退构建的身份、缓存隔离、实际加载证据及受影响 kernel 的回归结果。

`engineering_review` 的规范字段用于新建或更新的 Plugin 或算子实验记录。顶层 `standard`、
`standard_sha256`、`applicable_clauses`、`clause_checks`、`recommendation_deviations` 保留为 Plugin
字段；纯算子实验将前两项设为 `null`，后三项为空，并填写 `operator_standard`。纯 Plugin 实验将
`operator_standard.status` 设为 `not_applicable`；联动实验分别检查两套规范，避免混淆同名条款。
顶层 `status` 汇总适用复核项，不能因为未改 Plugin 就将算子复核标为不适用；存在未完成的必要检查时
保留 `pending` 或按缺陷标为 `needs_revision`，不能直接判 `passed`。条款检查结果使用
`executed_passed|executed_failed|not_run|not_applicable`，静态/人工检查的证据须标明类型。
适用【必须】不满足时为 `needs_revision`，未测项不能当通过；【应该】的替代方案记录理由和验证。
这些字段是记录契约，不表示已有工具能自动判定 Plugin A1–H10 或算子 A1–F6 合规，也不要求追溯改写所有历史案例。
算子归属按本地执行版第 0 节：FlagGems 仅提供 ATen，vLLM 融合算子归 FlagGems-vllm；同一
优化点 Markdown 记录设计、验证、性能效果及证据链接，复核结果不替代模型精度/性能门禁。

## 4. 最终报告

每次优化任务至少汇报：

```text
优化对象：模型 / 平台 / Host / revision
容器谱系：源适配容器 / 新优化容器 / 镜像身份 / 挂载一致性证据
优化目标：主指标、守护指标、通过门槛
当前环境：容器、引擎、Plugin、FlagGems、硬件与启动配置
瓶颈证据：请求、阶段、框架、通信或算子证据
基线：负载模式、缓存历史、预热完成证据、轮次/进程重复、性能与资源结果
改动：文件、参数、补丁与服务操作
优化分类：框架层 / 算子接入 / 当前算子优化；排序依据与跨层依赖
工程复核：Plugin/算子规范、ATen/融合 API 归属、多模型/多平台影响、最终补丁验证、pr_readiness、跨仓库依赖与未测项
候选结果：同条件多轮对比、统计口径和不确定性；容量结论附负载曲线与 SLO
正确性：sanity、正式评测、异常回复和超时
精度环境：服务身份 / FlagEval region、user_id 和回执 / 用户确认的 base_model_name、gen_kwargs 与数据集范围 / 分数、样本覆盖及原生 gate 状态
稳定性与资源：显存、利用率、错误和长稳
结论：保留、回退、未证实或阻塞
风险与限制：未覆盖场景和不可比项
复现：命令、配置和原始产物路径
下一步：按预期收益、证据强度和风险排序
经验沉淀：案例路径、证据等级、SOP/算子知识更新
```

只完成诊断、工具准备或探索性实验时，准确使用对应状态，不写成“优化完成”。

## 项目范围冻结与人工变更

新案例的稳定身份放入 `identity`，包括 `case_id/model/platform/host/baseline_id/topology`。
原生性能比较契约可携带 `project_scope`：中间 formal 为 `intermediate-single-target`，
最终为 `final-all-targets`；同时冻结场景 ID、基线类型和基线稳定身份 SHA。
使用 `final_acceptance.py prepare` 在测量前生成，所有 baseline/candidate/revert 运行绑定
同一契约；最终要求 anchor 和完整四场景。字段与命令见 [性能工具](../evaluation/performance/README.md#项目范围冻结与最终验收)。

人工介入记录操作者、时间、原因、现场证据和接续决定，协议见 [执行记录](agent-execution.md#人工暂停接管和恢复)。
暂停不改变数值门槛；人工更改配置或阈值时保留旧记录，并在新 run 中冻结新条件。
`performance_objective`、milestone 映射、完成条件等规划字段留在案例 state/实验文档；
原生 plan 仅接受其 schema 定义的测量字段，不把整个实验记录直接传给 runner。
