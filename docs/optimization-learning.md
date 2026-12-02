# 优化经验检索、收益统计与历史回放

[文档导航](README.md) · [离线分析工具](analysis-tooling-integration.md)

## 范围与执行记录

2026-12-02 用户授权按顺序落地 InferRSI 分析中的三项建议。设计参考固定于
[`2e273f43f40eb831091bf6a6d126fb95639dd0fc`](https://github.com/InferMatrixLab/InferRSI/tree/2e273f43f40eb831091bf6a6d126fb95639dd0fc)。
本项目独立实现，不安装外部执行器。以下报告均不签发或修改模型 gate。

| 单元 | 责任、输入与产物 | 依赖、预算与完成条件 |
|---|---|---|
| 1 案例决策卡 | 当前 Agent；显式选择的现有 Markdown 证据卡 → 带来源行号/SHA 的检索投影 | 本地；25 分钟；成功/失败/未知边界完整保留，条件只作文本匹配，不冒充运行时兼容证明 |
| 2 配对统计 | 当前 Agent；原生比较契约/三臂 run-record → 描述性报告；可选预冻结配对设计 | 1 完成后；35 分钟；复用原生校验，不事后配对，不改变原 verdict；缺样本/漂移/篡改可见 |
| 3 历史回放 | 当前 Agent；有来源的历史问题/有限答案规则 → 冻结任务包、双臂逐题评估 | 2 完成后；35 分钟；任务包不含答案，缺失/无效与错误分开；固定答案测试不称 Agent 效能提升 |
| 集成 | 当前 Agent；三个工具、按需 Skill 路由、现成检查 | 20 分钟；定向测试、完整本地检查、入口与链接可用，保留已有记录债务 |

不连接远端、不调用付费模型、不创建子 Agent、不修改案例事实。原始验证产物放在本机外部临时目录；
不提交或推送。各单元完成后在本页补充真实回执和限制。

## 1. 案例决策卡

`scripts/case_decisions.py` 读取显式选择的 Markdown，按二级标题形成原文投影。
三级及更深标题留在所属卡内。无需生成新的知识数据库，也不改写原证据卡。
原文片段提供路径、全文件 SHA256 和行号；分类是导航提示，完整原文始终保留。

```bash
python3 scripts/case_decisions.py \
  --source skills/key-operator-opt/references/operators/mla_attention/case-index.md \
  --query 'Split-K' --context platform=PPU --context dtype=BF16 --limit 3
```

`--context` 支持 platform、phase、shape、dtype、graph、revision、operator。
仅在环境/路径/形状等原文片段中检查文字是否出现，输出 `mentioned/unconfirmed`；
即使所有文字均出现，适用性仍为 `requires_review`。不把未出现当不支持，也不解析 shape
不等式、版本兼容或硬件能力。query 的空格分词采用 AND，失败卡不被过滤。
排名先比较条件提及数，再比较问题词命中；不按历史加速倍数排序。
`--output` 可写入新的外部 JSON，拒绝覆盖。结果不是当前状态快照。

## 2. 小幅收益统计报告

`evaluation/performance/paired_statistics.py` 使用现有 `compare_performance.compare` 重验
三臂原件、身份、契约、波动及漂移，并保留原始 verdict。`incomplete` 输入不能获得统计结论；
合法的 `failed` 比较仍可作描述，不能被区间改写为通过。报告生成后再次重验原件。

```bash
python3 evaluation/performance/paired_statistics.py \
  --contract /external/comparison.json \
  --run-record /external/baseline-01/run-record.json \
  --run-record /external/candidate-01/run-record.json \
  --run-record /external/revert-01/run-record.json \
  --output /external/new-statistics.json
```

重复传入契约要求的全部 run-record。既有未配对数据输出 `described_unpaired`，只展示
原比较和独立进程中位数，不按数组位置配对，也不补造区间。`report_only=true` 始终成立。

### 新实验声明配对

测量前保存外部设计文件，例如：

```json
{
  "schema_version": 1,
  "kind": "paired_process_design",
  "independence_basis": "各对使用独立服务实例；独占设备与主机资源；同规则进程内预热",
  "pairs": [
    {"id": "p1", "order": "AB", "baseline": "baseline-01", "candidate": "candidate-01"},
    {"id": "p2", "order": "BA", "baseline": "baseline-02", "candidate": "candidate-02"}
  ]
}
```

以该文件绝对路径和实际 SHA256，在性能计划顶层增加
`"paired_design": {"path": "/external/pair-design.json", "sha256": "实际64位SHA256"}`。
所有角色使用相同设计引用；原 runner 在请求前校验 run ID/role、复制冻结设计，运行期间核验 SHA，
并记录执行的 UTC Unix 纳秒起止时间。服务启停仍由原流程负责，本工具不启动测量。

按设计执行 A1、B1、B2、A2……，各对 AB/BA 交替。配对是进程级，每个服务实例只能贡献
一个 B/C 样本，样本为该进程全部正式轮次中位数。重试不得静默替换设计中的样本。
回退角色仍按原契约采集，不进入 B/C 区间。报告检查全部预定 B/C 样本、独立实例、冻结回执、
起止窗口与顺序；旧记录没有回执时不追认配对。时间窗检查不证明资源独占。

每对计算吞吐 `C/B` 或延迟 `B/C`，以精确二项分布反演中位加速比的次序统计量区间。
95% 区间至少需要 6 对；2 对可完成工程比较，统计状态仍为 `insufficient_pairs`。
阈值来自原契约，保留 `above/below/straddles/unreachable`，不影响原生 verdict。
区间假设各对独立、来自连续分布，不能消除争用、系统性偏差或多候选筛选偏差，也不是总体请求 P99 区间。
保留全部进程和逐对值；零值指标不能计算比值时保持 incomplete。

## 3. 历史案例回放

`evaluation/replay/historical-decisions.json` 包含 3 个公开开发题：每 rank head padding、辅助 kernel
局部收益与服务验证、独立特殊值覆盖。观察与事后依据分别引用现有证据卡的行范围与片段 SHA。
准备时验证片段，保留原文件 SHA 和摘录快照；原文变动需人工复核题库版本，不能自动刷新答案。
它测试有限选择、证据引用和结论边界，不评价任意自由文本推理或全部优化能力。

准备旧/新规则的显式 Markdown 快照，以及 settings JSON：

```json
{"executor_kind":"manual","model":"human-review","time_budget_seconds":300,"seed":42}
```

`executor_kind` 还支持 `agent` 和 `fixture`，相同 settings 应用于双臂。工具不调用模型、
不创建会话、不授权付费或远端执行；实际执行权限另行按既有规则确认。

```bash
python3 scripts/optimization_replay.py prepare \
  --suite evaluation/replay/historical-decisions.json \
  --baseline-context /external/old-rules.md \
  --candidate-context /external/new-rules.md \
  --settings /external/replay-settings.json --repeats 2 \
  --output /external/new-replay
```

输出 `baseline/packet.json`、`candidate/packet.json` 和各自 `answer-template.json`。
参与者只获得所属 packet/模板；controller 侧 `suite.json`、`source-excerpts.json` 和另一臂不分发。
packet 只含决策前观察，不含 oracle 和事后结果。调用者须复核 context 是否含同题答案；
这只是分发规则，不是文件系统隔离。真实 Agent 对照需独立新会话、相同模型/设置/预算、
交替臂顺序、宿主回执及访问记录检查。同一会话看答案后作答不能支持因果效能结论。

复制模板到新答案文件，填写 `executor_id`、每个 case/repeat 的 `decision`、`next_check`、
观察 ID 列表 `evidence` 和三个布尔 claims，保留 packet SHA 和 settings。未知用量保留 null。
所有题/重复均须提交，不能挑选答对轮次。选项及问题见 packet。

```bash
python3 scripts/optimization_replay.py assess \
  --directory /external/new-replay \
  --baseline-answers /external/baseline-answers.json \
  --candidate-answers /external/candidate-answers.json \
  --output /external/new-replay-report.json
```

逐题列出 `fix/regression/unchanged_correct/unchanged_incorrect/inconclusive/missing_pair`。
合法但选错或越界的答案是错误；缺少一侧不是错误；身份/设置不匹配及无效引用为 inconclusive。
报告核验 task、context、grader 和答案 SHA。成本为调用方自报，不证明实际预算或模型身份。
`fixture` 显式标为 `fixture_only`，不能据此宣称新 Skill/SOP 更好。

本公开集不是未见 holdout。后续规则修改先冻结新旧上下文，再作独立回放；扩展新历史案例，
避免仅为这 3 题修改规则。设备时间和优化收益仍由另行授权的真实任务验证。

## 落地与验证结果（2026-12-02）

三项按顺序实现，已接入算子/规划/性能 Skill 的按需路由、文档导航、公共脚本登记及
`validate-local` 的帮助检查。没有新增模型 gate 或修改旧数据的配对/验收身份。

- 新增 23 项行为测试：决策卡 4、统计与原生执行接线 12、历史回放 7。覆盖原文行号、
  失败边界、源路径越界、精确覆盖率、方向/门槛、旧数据不配对、冻结及顺序/实例复用拒绝、
  原件篡改、原生 failed 保留、有限数值溢出、任务包不含事后观察、逐题无效证据与缺题。
- 最终 `./scripts/validate-local --all`：475 项测试 OK（3 项跳过），编译、Inventory、
  shell/playbook、全部帮助入口、11 项原始资产 SHA、diff 空白检查通过。
  记录审计仍失败，原因是本轮开始前已存在的 GLM 工作区过程文件：
  `models/GLM5.4-W8A8/metax/20261130-glm54-w8a8-mx-pp3-e2e-01/scripts/` 下
  `perf_4k1k.py`、`profile_4k1k.py`、`rounds_probe.py`。本轮未修改/删除这些文件或扩大历史例外。
  因此不能将结果写成全项目检查通过。
- 三个修改过的 Skill 均经 system skill-creator `quick_validate.py` 验证；10 个新增本地路径/锚点通过。
- 六次真实 CLI 调用符合预期退出码：历史负优化检索、六对合成原生证据统计、回放准备、
  固定答案双臂评估、缺题拒绝、覆盖已有输出拒绝。统计报告保留原生 verdict；
  回放控制样例产生各 1 项 fix、regression、unchanged_correct，明确标记 `fixture_only`。
  这些是软件行为验证，不是设备测量或真实 Agent 效能比较。

最终检查原文：`/private/tmp/optimization-learning-final-validation-h9zq69ty.log`，SHA256
`76f64f03ead93b7e57898bd38ef20c001fac76c70b7f884cddb44fcde6e17d3b`。
CLI 原件、命令、原生合成证据、冻结任务包及逐文件 SHA 保存在
`/private/tmp/optimization-learning-smoke-5e6wtjc2/`；`summary.json` 的 SHA256 为
`094edf8d1c50610bb789c1084a6139af557b47ea342a234bd9723e86e392a5af`。

保留的实施失败：统计测试首次使用不存在的 fixture 方法且直接导入 TestCase 导致重复发现，
已改为模块引用并单独调用 artifact builder；回放隔离测试首次把选项名 `relax_oracle` 误作答案泄漏，
已改为检查 oracle 字段及真实事后数据。最终回执覆盖这些修正，未改真实案例以迎合测试。

尚未执行真实 Agent 新旧规则对照或远端设备配对实验；正式测量仍按原授权、容器与验收流程进入。
公开开发题只建立了可用评估接口和初始覆盖，后续不能凭固定答案控制结果宣称流程效率已提升。
