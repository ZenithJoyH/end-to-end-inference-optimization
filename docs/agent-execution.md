# 可恢复的 Agent 执行记录

[文档总导航](README.md)

## 阅读导航

- [执行准备与阶段核查](#执行准备与阶段核查)
- [先冻结接口，再执行](#先冻结接口再执行)
- [一个操作对应一个唯一 run](#一个操作对应一个唯一-run)
- [时间、错误与恢复](#时间错误与恢复)
- [任务进度与恢复](#任务进度与恢复)
- [协作占用与产物位置](#协作占用与产物位置)
- [本项目原生 gate 与示例](#本项目原生-gate-与示例)
- [人工暂停、接管和恢复](#人工暂停接管和恢复)

借鉴 FlagScale-Agent 的执行前后 Guard、会话锁和反复失败复盘，将这些机制放在项目调用层。
`agent_step.py` 是可选的控制记录工具：不执行 shell/SSH、不启动或停止评测、不自动选 Skill，
也不写模型业务状态。正式结论继续来自原生验收器，Agent 负责依据返回结果推进工作。

<a id="按工作性质分配执行"></a>

## 执行准备与阶段核查

遵循 [AGENTS.md 第 5.5 节](../AGENTS.md#55-单-agent-执行与恢复)。当前 Agent 负责所选任务的分析、实施、验证和交付，使用项目入口执行授权范围内的操作。

- 每个工作单元在既有记录中列明实验身份、目标、当前已核状态、输入、产物、责任人或工具、依赖与资源、时间预算、成功和停止条件及验收标准。远端任务绑定准确的 Host、工作根、容器、实际导入路径和读写权限。
- 使用现成工具执行已授权且已冻结的启动、状态采集、统计及原生校验。每个 run 指定一个启动责任人，核对实际身份、原生入口、参数、资源、前置门禁和已有结果或在途运行，记录实际命令、实例与原生回执。
- 同方向且授权、写入边界一致的连续步骤在同一工作单元完成，按适用门禁推进。共享源码写入、设备测量及服务启停保持串行，独立运行的并行须先核实资源隔离。
- 核查实际 diff、执行路径、原始产物与原生 gate，依据适用精度、graph 和端到端性能证据判断结果。只补缺失覆盖，保留失败、未知和未完成项。
- 阶段结束在原记录中汇总结果、证据、限制和下一触发条件。长日志和 trace 留在批准的外部目录，按需读取片段，沿用已有账本与可选控制工具。

### 收尾与接续

- 工作单元完成、失败或阻塞时，记录任务或实验身份、已完成与未完成范围、改动及产物路径、已执行验证、未验证范围与风险，并用路径及必要 SHA 定位原始回执。
- 有在途运行时记录 run、进程或资源身份、实际状态、后续责任和接续或释放条件。任务终态停用观察；资源释放遵循已有授权及占用核验。
- 更换会话或执行实例前核对旧进程及写入者、检查点、剩余预算和人工控制状态，复用已核证据和未完成范围，按[恢复规则](#任务中断与交接)处理。

## 先冻结接口，再执行

`interface.json` 声明能力 ID、接口版本、显式操作集合及结果契约。
`scripts/skill_bundle.py inspect --skill-dir /absolute/skill --capability-id ID --selection MODE`
验证身份和操作，并输出完整文件 SHA 集合；缺少模式、资源或身份不匹配返回 `incomplete`。
路径相同和 Git HEAD 相同都不能证明内容相同。缓存文件不参与指纹，bundle 内不允许符号链接。
项目入口不是可独立安装的公共 bundle：项目外部依赖由下面的 context/source 校验冻结。

`skill_bundle.py` 初始实现与本轮 Hub 的同名工具保持一致，现由本项目维护，不运行时 import Hub。
`agent_step.py` 在适配和优化项目初始同版，`project_gates.py` 各自拥有原生校验映射。
任何后续同步都须显式比较和运行回归，不能自动跟随另一个工作区。

## 一个操作对应一个唯一 run

调用方准备 JSON spec，下方给出本项目示例。所有路径必须换成已核实且批准的绝对路径；
不要把示例路径直接作为生产目标。`context_files` 只列本轮冻结输入，不列会持续增长的日志。
工具另外冻结自身、校验器源码及相关项目规则。Skill/配置/校验代码发生变化后返回复查要求，
不能通过改写旧哈希继续声称是同一轮。

```sh
python3 scripts/agent_step.py begin --spec /approved/case/step-spec.json --run-dir /approved/case/control-run-001
python3 scripts/agent_step.py observe --run-dir /approved/case/control-run-001 --evidence /approved/case/progress-snapshot.txt --completed 32
python3 scripts/agent_step.py check --run-dir /approved/case/control-run-001
python3 scripts/agent_step.py finish --run-dir /approved/case/control-run-001
```

`begin` 验证接口、冻结内容、登记资源占用并执行前置检查；通过后仅为 `ready/incomplete`。
调用方随后按原有项目流程启动所选工作。`observe` 记录真实进度快照及单调递增完成数；日志变长
不等于有效进度，不要用重复行数或重试数冒充已完成样本。
`finish` 重新核对身份并执行原生完成校验，只有通过才成为 `verified/passed`，同时冻结完成回执。
`check` 不发起新评测；即便已完成，也会重读回执和原生依赖，发现删除、替换或篡改返回 `incomplete`。
旧进度快照只是观察记录，不能作为正式通过证据。

CLI 的退出码 0 表示控制操作成功，**不等于验收通过**；必须读取 JSON `status`。
复查原因或校验错误返回 2。工具异常同样失败关闭，不通过模型自评或宽松兜底来通过 gate。
原生校验结果只证明读取到的证据绑定，不代替现场进程、容器和设备取证。

## 时间、错误与恢复

- `budget_seconds` 是本轮预算；`stall_seconds` 从最近一次完成数增长开始计时。0 表示不设置。
- 超预算、长期不增长、连续两次相同 `error_signature` 返回明确复查原因。长期运行但持续增长
  不会仅因总耗时被标成停滞；超预算仍单独提示。
- 这些值是调用方检查时计算的决策信号，**不是后台 watchdog**。调用方决定是否停止准确的
  客户端、缩小同配置实验、证伪一个假设或修改方法，不能无条件重试，也不能自动停止模型服务。
- 接手已有任务先 `check`，核验当前服务/进程/证据与记录对应，再观察或结束原 run；不要重放启动命令。
- 失败可执行 `fail --note '实际失败原因'`。此操作不会释放设备占用，避免误以为远端进程已经停止。

## 任务进度与恢复

### 按事件观察

优先复用 Codex 原生任务事件或现有前台、后台工具。长评测需要额外跟进或用户指定周期更新时，使用当前会话
支持的进度机制。调度不可用时，保留原生进度并按约定检查点跟进。

- 每个任务复用一个观察者，启动后核验一次真实启动或快速终态回执，记录 task/run、观察者、进度源与下一检查点。
  原生事件可用时等待事件。同批多个任务通过现有等待入口合并观察。无事件入口时，由现有工具依据 run 状态、
  完成数或产物元数据有界退避，结合预计完成、停滞和总预算检查点复查，避免当前 Agent 逐个唤醒轮询。
- 启动确认缺失、结果可推进、前置或资源释放、失败、需要人工决定、约定的检查点或停滞/预算触发时才交还当前 Agent。
  兼容用户明示的进度节奏，默认回传有变化字段与回执位置。仅有日志增长或 heartbeat 保持原业务状态。工具不支持持续
  观察时，在已记录的最近决策检查点核验，不因未知启动重复安排执行。
- 可合并同一观察窗口的回执和记录更新。真实就绪的独立方向及时推进。终态关闭专用观察并记清理结果。
  人工暂停时只读观察，按[人工干预协议](#人工暂停接管和恢复)恢复。

后续核对开销时，按相同执行范围与验收覆盖比较安排执行、协调、重复验证次数、完成时间和实际可核用量。
历史执行器标识、分支名和产物路径用于追溯当时的运行。

### 任务中断与交接

- 连接中断或启动回执缺失时，在授权范围内依据 run ID、进程身份、现有回执及产物核对原任务。
  远端工作仍在执行时继续观察。状态未知时先核对，避免启动第二份任务。
- 已停止时先复用有效产物，再结合剩余预算和有效检查点接续，或从已验证状态继续未完成范围。
  确认无副作用的瞬时故障可有界重试，保留原预算、尝试记录和失败证据。测试失败或门禁不通过时按原流程诊断。
- 切换执行者前核实原进程和写入者已停止，明确已完成范围、剩余工作、资源与写入边界。人工暂停或接管按下文协议执行。

## 协作占用与产物位置

`resources` 和 `lease_registry` 是可选的合作式占用登记。多个任务或项目必须使用**同一个**可写
registry 和同一规范资源 ID（例如同一 Host/设备 UUID）；不同目录或不同别名无法互斥。
登记与 journal 更新用 `flock` 串行化；要求文件系统支持可靠文件锁。它不是 GPU 调度器，也不是
跨多机的分布式锁，不能发现未接入登记的任务。

只有终态才允许 `release --evidence /approved/case/resource-inspection.txt --note '核实精确进程退出及资源已空闲'`。
释放证据须由调用方现场检查得到；工具只记录其路径和哈希，不声称自己检查过远端设备。
无超时自动抢占。遗留 owner 先核实对应进程，不能因会话断开就删除占用文件。

spec、run.json、进度快照和 registry 放在批准的控制/外部 case 目录，不放入 `models/`。
既有业务记录只引用所选操作结果、证据路径和必要哈希；不创建第二套模型阶段或历史目录。
工具不改变项目既有远程操作、服务生命周期与审批边界。

## 本项目原生 gate 与示例

- `service`：`acceptance.validate_service(formal=False)` 核验 manifest 格式及身份，允许原生工具支持的非正式服务。
- `accuracy`：`acceptance.check_gate` 校验 gate 与当前 service manifest；对应 `manifest`、`gate`。
- `performance-run`：`compare_performance.check_run` 核验 `contract` 下每个 `records` 的原始指标、输出 SHA、请求与绑定。分别核验原始输入计划的 SHA 和规范化有效计划的一致性；默认值补全和序列化排版不会被误判为 workload 改变。无输入来源的旧回执仍要求精确快照 SHA。回执中的服务身份集合必须与冻结的 `services` 集合完全一致。仅证明单轮数据有效，不产生加速比或最终验收结论。
- `acceptance`：测量结束后只读调用 `final_acceptance.validate`，要求 scope 的 `case_id/baseline_id` 匹配预冻结项目范围。入口和清单见 [性能工具](../evaluation/performance/README.md#项目范围冻结与最终验收)。
- `performance`：`compare_performance.compare` 对 `contract` 和 `records` 做完整比较，并执行同样的 `plan`/`services` 精确绑定；`failed/incomplete` 都不能关闭为通过。

`scope.model/host` 必须与原生 service 对应。正式 performance 必须前置 accuracy gate、使用
`scope=formal` 的原生 comparison contract，并由原生比较器核验 candidate 自带的 accuracy gate。
accuracy journal 当前只支持 `formal-gate/gate-check`；baseline-sanity/minimal-regression 继续原有流程，
不能用 service 格式检查替代回归完成证据。所有前后检查的 manifest/contract/plan、预期服务
manifest 和前置 accuracy gate 必须列入 `context_files`。
完成后冻结 gate/run-record 本身；其依赖仍由原生验证器逐次核验。业务结论写回原有
`baseline/optimize/acceptance` 的 state、实验 Markdown 和摘要，不由 journal 自动推进。

以下是 targeted 单轮有效性检查；若要报告相对收益，应使用 `performance` 收齐可比角色的记录。

```json
{
  "schema_version": 1,
  "run_id": "targeted-001",
  "owner": "current-task",
  "capability_id": "e2e/performance",
  "selection": "targeted",
  "scope": {
    "model": "Example",
    "host": "HOST-01"
  },
  "skill_dir": "/absolute/project/skills/inference-performance-evaluation",
  "context_files": [
    "/approved/case/service.json",
    "/approved/case/plan.json",
    "/approved/case/comparison.json"
  ],
  "before": [
    {
      "kind": "service",
      "manifest": "/approved/case/service.json"
    }
  ],
  "after": [
    {
      "kind": "performance-run",
      "contract": "/approved/case/comparison.json",
      "plan": "/approved/case/plan.json",
      "services": [
        "/approved/case/service.json"
      ],
      "records": [
        "/approved/case/measurement/run-record.json"
      ]
    }
  ],
  "budget_seconds": 1800,
  "stall_seconds": 600,
  "resources": [
    "HOST-01/device-uuid"
  ],
  "lease_registry": "/approved/shared/agent-leases"
}
```


## 人工暂停、接管和恢复

用户可直接说“暂停，我来调整”“这一步我已手动完成”“按这个配置继续”，由 Agent 整理命令和证据；
不要求用户填写 JSON。人工指令优先于自动计划。存在 run 时，Agent 在下一次远端变更或发起请求前
执行 `check`，只有 `automation_allowed=true` 才可继续。`paused/manual` 是正常控制状态，数值验收仍为
`incomplete`，不计成失败。没有 journal 的旧任务先把暂停/接管意图写入当前案例，再补执行记录。

| 人工意图 | 操作 | 保留/核验 |
|---|---|---|
| 暂停，稍后继续 | `pause --note '用户要求等待'` | 保留证据与资源登记；暂停期间不累计 Agent 活动预算 |
| 接管部分步骤 | `takeover --actor 用户 --note '手动压测'` | 自动化停止发起变更；用户操作可产生原生回执 |
| 原配置继续 | `resume --note '用户要求继续' --evidence <新现场检查>` | 冻结输入不变、前置 gate 重验；保留已完成轮次，不重启工作负载 |
| 配置/源码/契约已改变 | `supersede --note '用户调整 TP/参数…'` | 原证据与原因保留，旧 run 不刷新 SHA、不标成性能失败 |
| 手工完成评测 | 恢复后 `finish` | 消费实际原生回执，执行相同验收器，不因手工完成而免检或重跑 |

例如：

```bash
python3 scripts/agent_step.py takeover --run-dir /approved/case/run-001 --note '用户接管服务参数调整'
python3 scripts/agent_step.py check --run-dir /approved/case/run-001
python3 scripts/agent_step.py resume --run-dir /approved/case/run-001 \
  --note '用户要求继续，已核验原服务和配置未变' --evidence /approved/case/fresh-inspection.json
```

这些命令仅更改控制记录，不向远端发信号。Agent 应报告仍在运行的精确服务/客户端，以及哪些动作已经暂停；
停止既有客户端或服务仍按用户意图和远端操作规则执行。监控在暂停/接管期间保持只读，不自动恢复评测。
`resume` 需要人的明确继续指令；等待时间、进度增长和新文件出现都不能替代该指令。

变更后恢复时，Agent 先整理新旧差异，并明确证据影响：

- 仅人工观察/执行，输入与服务未变：保留原 run，原生回执验证后接续。
- 仅服务重启：按精度 rebind 流程获取新绑定，新的性能实例使用新 run。
- 源码、参数、设备、workload 或门槛改变：新契约/新 run，按影响范围补最小回归、正式精度和性能。
- 仅控制工具或规则升级：新 run 重新消费并校验现有原生证据；通过时无需仅为 journal 重跑模型。

旧 run 可用 `supersede` 关闭；确认相关进程已停止或资源已空闲后 `release --evidence … --note …`。
随后使用 `begin --parent-run <旧run目录> --spec <新spec> --run-dir <新目录>` 建立有来源的新记录。
同一案例内 successor 必须保持 scope；换 Host、TP/设备拓扑或 baseline 身份时创建新案例。
资源登记不会因暂停、接管、超时或 supersede 自动释放，避免另一个任务误用仍被占用的设备。

人工可以改变目标、场景或阈值，但新规则只对新实验生效；历史结果保留当时契约。
人工允许继续诊断与正式验收通过是不同结论，最终分数/覆盖/证据检查不能靠手工修改 passed 绕过。
