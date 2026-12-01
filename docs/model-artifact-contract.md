# 模型优化产物契约

[文档总导航](README.md)

## 阅读导航

- [结构化记录与人类文档](#结构化记录与人类文档)
- [执行计划与验收记录](#执行计划与验收记录)
- [三个目录](#三个目录)
- [不进入模型目录的内容](#不进入模型目录的内容)
- [一致性要求](#一致性要求)
- [活跃任务过程材料的迁移](#活跃任务过程材料的迁移)
- [新案例隔离与轻量维护（schema 4）](#新案例隔离与轻量维护schema-4)
- [本地记录备份与恢复](#本地记录备份与恢复)

本契约规定 `models/<model>/<platform>/<case-id>/`（旧案例兼容平台直属布局） 的长期记录方式。目标是让 Agent 能从一个稳定入口恢复当前状态，同时让人无需阅读运行脚本、原始回执或 trace 就能理解进展和结论。

## 结构化记录与人类文档

每个 `baseline/`、`optimize/`、`acceptance/` 都以 `state.yml` 和 `README.md` 为入口：

- `state.yml`：结构化事实主记录，供 Agent 优先读取和更新。使用稳定 ID、明确状态、数值与单位、证据路径和 SHA；未知值为 `null`，不得从 Markdown 猜回结构化事实。
- `README.md`：面向人的阶段总览。用简短文字和表格说明当前状态、关键性能/精度数据、结论边界、风险与下一步；数据必须来自同目录的 `state.yml`，不能维护另一套冲突事实。

此外，`optimize/` 中每个优化点必须有一个 `optimize/<experiment-id>.md`。它是该优化点的人类可读说明，
与 `state.yml` 中同 ID 的结构化条目对应；`optimize/README.md` 只做多轮总览和索引，不替代单点文档。

新增条目同时填写 `document: <experiment-id>.md`。既有短文件名允许通过 `document` 显式映射，
保留原始实验 ID 和外部证据；同一优化点的历史子实验可指向同一文档，不复制正文。README 必须有可点击链接。
`scripts/check-project-records.py` 检查 YAML 重复键、实验 ID、文档存在性、README 索引、Skill 入口引用及新增过程材料；
已接入 `scripts/validate-local`。此检查不假装验证远端证据或 Markdown 中所有数值的真实性。

更新时先写 `state.yml`，再更新当前优化点 Markdown，最后同步 `README.md` 总览。Agent 进入模型任务时
先读平台导航、三个 `state.yml` 和 `optimize/README.md`，只在需要了解具体改动时读取相应
`<experiment-id>.md`。后续模型优化不创建 `history/` 或其他逐轮子目录。

## 执行计划与验收记录

按 [AGENTS.md 第 5.5 节](../AGENTS.md#55-单-agent-执行与恢复)，在既有阶段总览或当前实验文档记录工作单元、责任人或工具、输入、预期产物、依赖、预算及验收标准。收束时记录已完成和未完成项、原生产物及验收结果，保留失败与证据缺口，沿用原业务账本。

核对实际 diff、执行路径、原始产物和原生门禁后更新状态，纯本地规则维护可在当前任务说明记录。历史实验保留原事实及有效证据。

## 三个目录

### `baseline/`

`state.yml` 至少记录环境和服务身份、镜像/挂载门禁、正式目标目录、当前场景 workload、正确性状态、Prefill/Decode/Mixed 基线指标、重复与波动、原始证据位置和基线状态。`README.md` 必须展示已执行性能测试的结果表，包括场景、范围、状态、吞吐、TTFT、TPOT/ITL、E2E 和必要说明；不可用项写 `—`。

如果正式目标 baseline 尚未完成，README 仍要明确列出目标场景并标记 `not_run`、`incomplete` 或 `deferred-too-slow`，同时区分已经取得数值的缩减/历史诊断 baseline。不能用“环境已准备”代替性能结果状态。

### `optimize/`

`state.yml` 是当前优化状态：当前目标场景与阶段、当前组合候选、保留/回退/失败/未完成实验索引、Prefill/Decode/Mixed 瓶颈、累计与单点性能证据、精度 gate、回退入口、下一轮候选和外部产物索引。`README.md` 是多轮优化总览，保留当前进展、累计结果、实验索引、关键对比、已保留改动、失败经验和下一步。

每个优化点对应一个稳定 `experiment-id` 和一个同名 `<experiment-id>.md`。文档在实施改动前创建，
实验推进时持续更新，最终至少包含：

1. 优化方向、分类、目标场景与 `prefill|decode|mixed` 阶段；
2. 瓶颈证据、假设、主要变量、预期收益、守护指标和停止条件；
3. 实际优化内容、涉及组件/源码文件/配置、命中条件、fallback、graph 与兼容边界；
4. 最小正确性、完整精度触发/结果以及实际路径命中证据；
5. 同 workload 的 baseline/candidate/revert 性能数据、变化比例、波动和结论边界；
6. `retained|reverted|failed|incomplete|superseded` 决定、原因、风险、回退方式与下一步；
7. 外部原始产物的绝对路径和必要 revision/SHA。

一个优化点只使用一份 Markdown；不同运行轮、命令、trace 和补丁版本在该文档内按阶段更新，不拆成
多个过程文件。`README.md` 用紧凑表格链接每个优化点并汇总累计效果。旧决策不能覆盖当前状态，
但也不得为它们创建 `history/`、`experiments/`、`planning/` 或其他逐轮目录。需要跨任务复用的机制
结论进入 `docs/cases/`、SOP 或对应知识库；完整过程材料留在远程 case 目录。

单点 Markdown 至少采用以下结构：

```markdown
# <experiment-id> <优化点名称>

- 状态、分类、目标场景、目标阶段、依赖：

## 优化方向与瓶颈依据
## 优化内容与适用边界
## 正确性与路径命中
## 性能效果
<!-- 同 workload 的 baseline/candidate/revert、单位、变化比例、波动和守护指标 -->
## 决定、风险与回退
## 外部证据
```

`optimize/README.md` 的实验总览表至少列出 ID/链接、优化方向、场景/阶段、主要变量、性能效果、
正确性状态和最终决定。总览中的数字来自 `state.yml`，详细机制与边界链接到对应单点 Markdown。

### `acceptance/`

`state.yml` 保存最终候选的源码/配置/服务身份、正式精度分数与阈值、最终性能四场景结果、守护指标、适用范围、未完成项、PR/交付状态和回退入口。`README.md` 是最终验收报告。如果尚未完成，只记录 `incomplete`、已有证据和缺失项，不放入中间最好结果冒充最终结果。

## 不进入模型目录的内容

以下内容默认保存在用户给出或确认的远程 `<remote-workdir>/<case-id>/` 或其他外部证据位置（远端工作目录是用户授权项，Agent 不得自行选择或新建；未获授权时只引用用户既有位置，案例记 `remote_scope: local-only`）：

- 启动、停止、传输、采集、修复和临时 benchmark 脚本；
- 模型专用 `.py`、Ansible 执行文件、源码快照和实验 patch；
- 原始 JSON/JSONL/CSV、完整请求响应、日志、trace、profile 和大数据集；
- PID、容器 ID、进程列表、health 输出等瞬时快照。

`state.yml` 只记录外部绝对路径、产物类别、revision/SHA、生成实验和留存状态。可跨模型复用的实现经过参数化和测试后提升到公共 `scripts/`、`evaluation/`、`test/`、`benchmarks/` 或 `unit_tests/`；最终代码改动以目标源码仓库 revision/commit 和 diff 校验为准，不在模型目录堆叠 patch 版本。

## 一致性要求

1. 已完成性能测试必须同时写入结构化指标、对应 `<experiment-id>.md` 的性能效果和 README 总览表。
2. `state.yml` 中的 `current` 只描述当前生效状态；旧实验和旧决策进入同文件的稳定 ID 账本，
   不创建模型内历史目录。
3. 每个数值带 workload、单位、测量角色和结论边界；不同 workload 不计算直接加速比。
4. README 和优化点 Markdown 中的表格可以舍入，`state.yml` 保留原始精度；三者必须可追溯到同一证据。
5. 大型或过程产物缺少稳定外部位置时，先补外部归档再从模型目录移除；不得为精简目录而丢掉唯一证据。
6. 本规则面向后续新增和更新；已有 `history/` 目录不由 Agent 自动迁移、删除或改写，除非用户明确要求。

## 活跃任务过程材料的迁移

`docs/process-artifact-inventory.json` 是 2026-09-21 审查时的既有路径清单，不是新增文件的白名单生成器。
这些文件仅获准暂留以保护活跃任务和唯一证据，每次验证均报告待迁移数量；不得自动追加清单掩盖新材料。
新任务的命令、脚本、配置和原始结果直接进入用户给出或确认的远端 case 目录；未获用户授权前不得先把它们放进自选的远端位置。

目录校验会递归检查 `scripts/`，不依赖日期、模型名前缀或目录深度来识别过程材料。只有
`public_script_files` 中逐项列出的、经过项目级设计和测试的公共入口不会被当成过程文件；新增公共工具
必须显式评审后加入该清单，不能因为文件名通用、没有日期或藏在子目录中而自动豁免。

迁移既有材料前，先确认使用该路径的任务已空闲，逐项核对本地当前 SHA、外部副本 SHA、
原始运行路径与仍有效引用。更新本地导航到可访问的外部位置后再移除源文件，保留恢复路径与清单；
不得因为远程记录提到同名文件就假定已有相同副本。未完成这些核验时保持 `pending-active-task-review`，
不宣称目录清理完成。此过程不触及用户保留的已有 `history/`。

## 新案例隔离与轻量维护（schema 4）

新案例使用 `models/<model>/<platform>/<case-id>/`。`case-id` 绑定模型、平台、Host、
设备拓扑与 anchor baseline；切换 Host、TP/设备集合或 anchor 时创建新案例。已有平台直属
三阶段目录仍可读，不自动迁移正在运行的案例，也不拼接 TP8/TP16 的“当前状态”。

```bash
.venv/bin/python scripts/case_records.py init \
  --root models/Example/ppu/case-001 --case-id case-001 \
  --model Example --platform ppu --host HOST-01 \
  --baseline-id anchor-001 --topology 'TP8:device0-device7' \
  --remote-scope remote \
  --remote-work-root /public-flash/USER/example \
  --remote-authorized-by user --remote-authorized-at 2026-11-23
# 用户未给出远端目录时改为 --remote-scope local-only（不得自行决定远端根）
.venv/bin/python scripts/case_records.py summary \
  --state models/Example/ppu/case-001/optimize/state.yml
.venv/bin/python scripts/case_records.py render \
  --state models/Example/ppu/case-001/optimize/state.yml \
  --output models/Example/ppu/case-001/optimize/README.md
```

初始化拒绝覆盖目录，并要求显式声明远端决定：`--remote-scope remote` 时必须给出用户提供的 `--remote-work-root`、`--remote-authorized-by`（`user`/`inherited`）和授权日期；`local-only` 表示本案例不写远端。schema 4 使用 `identity` 保存上述六项身份，`stage` 标识阶段，
`current` 只放当前状态/候选/下一步；实验详情按稳定 ID 写入 `experiments`，指标放入 `metrics`。
保留本文要求的环境、门禁与外部证据字段，初始化空模板不代表这些事实已核验。例如：

```yaml
experiments:
  - experiment_id: op-001
    document: op-001.md
    scenario_id: p1024-d1024-c64-n128
    status: incomplete
    direction: operator/replace
    evidence: null
metrics:
  - scenario_id: p1024-d1024-c64-n128
    role: candidate
    metric: output_throughput
    value: null
    unit: token/s
    scope: not_run
```

`summary` 默认只输出身份、状态、候选、下一步、当前场景与规划等核心字段；大型嵌套值和超长文本
返回原 `state.yml` 路径及 JSON Pointer，省略的当前字段单独列出。需要完整当前记录时使用
`summary --full`；两种视图都不改写事实。旧 schema 只读展示并提示身份歧义。
详细回执外置后可在原字段保留 `$external_record`，包含外部绝对 `path`、整份快照的 `sha256`
和该字段的 JSON `pointer`。用 `case_records.py detail --state … --pointer /experiments/0/result`
读取该字段或其子字段，工具先核对快照 SHA 再解引用；缺失或篡改时失败，不凭摘要补造原始值。
引用旁的同级字段只作不可变导航摘要，必须与快照中的同名字段及类型一致；`detail` 发现不一致会拒绝读取。
需要更新现状时，先恢复该字段的完整内容或建立新的回执与引用，再记录变更；不得只改摘要而继续引用旧事实。
完整备份、外置字段清单与无损重建校验必须在迁移记录中保留；本地 `.cache` 外部归档未纳入 Git，
清理缓存或迁移工作区前须先将这些归档和引用一起迁往受控存储，不能将它们当作可再生成缓存删除。
`render` 仅更新 `<!-- e2e:summary:start -->` 到 `<!-- e2e:summary:end -->` 的状态、实验索引
和指标表，保留区块外的人工说明与决定。生成表不替代必要的假设、优化方向、失败分析和
人工交接记录。旧 README 缺少该标记时拒绝覆盖，先人工审阅并添加一个有序空区块后再使用。

### 拓扑探索的跨案例关联

按 [SOP A1.1](performance-optimization-sop.md#a11-拓扑探索)，静态筛选、局部校准与离线拓扑变体复用现有优化点记录，细节放外部证据，不为每个组合建模型目录。启动独立整模服务前（包括缩减 E2E 筛选），不同 TP/PP/DP/EP 分组、设备集合或正式 rank 映射分别建立稳定 case/anchor；不覆盖原案例 identity/current，不将跨拓扑测量写成同一 anchor 的累计软件收益。

由发起探索的既有优化点及其 `state.yml` 条目索引候选 ID、对应 case/anchor/配置身份、静态/校准/整模证据范围、淘汰或入选理由与回退入口，README 同步摘要。各拓扑事实与原始结果只在所属案例维护，汇总引用其路径、run ID/SHA 与核验时间；不另建跨案例业务账本或必填 schema，也不迁移既有案例。纯静态研究尚未绑定运行案例时在当前任务说明记录，不虚构 Host/anchor 来初始化目录。

固定预算/负载下的跨案例比较属于部署选择报告，按[实验契约](experiment-contract.md#拓扑探索的比较与记录按需)限定结论，不冒充单案例正式验收通过。选定拓扑后沿用该拓扑所属案例已建立的 anchor 继续 C2/D0，不以入选为由重置分母；其正式精度和最终四场景须有对应身份的实际证据。

## 本地记录备份与恢复

`models/` 目前按用户要求暂缓提交，等待用户整理分析；这不是永久排除规则，共享 `.gitignore`
不忽略整个目录。当前工作区可用 `.git/info/exclude` 临时排除，用户确认提交范围后再移除
相应本机规则并逐项审查。整理后的记录可以纳入版本管理，模型权重和大体积原始产物仍遵循
项目既有提交限制。当前克隆代码仓库不会包含尚未提交的模型记录。

独立备份是补充保护手段，不替代后续版本管理。使用受控的备份位置保存 Markdown/YAML
记录，原始远端证据仍按其留存策略保存。

```bash
.venv/bin/python scripts/case_records.py export --root models \
  --output /approved/backups/model-records-20261012.zip
.venv/bin/python scripts/case_records.py restore \
  --archive /approved/backups/model-records-20261012.zip \
  --destination /approved/restore/model-records-20261012
```

导出只包含 Markdown/YAML，并附逐文件 SHA；拒绝符号链接，排除权重、日志和 trace。
恢复先核验清单、路径及 SHA，再写入不存在的新目录，不覆盖活跃案例。ZIP 校验只能证明
备份内一致性；需另外保存导出时返回的整包 SHA。人工核对目标身份与外部证据可用性后再使用。
