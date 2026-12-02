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
