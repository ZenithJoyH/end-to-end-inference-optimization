# 修复精度 gate 的 timeout 口径漏洞

日期：2026-11-26。执行子 Agent（纯本地代码修复 + 单测，不碰远端服务）。
范围：`evaluation/accuracy/` 工具链与 `unit_tests/`；未修改原始 runner `test/Accuracy_test/llmrun.py`。

## 1. 问题（已实证）

2026-11-26 GPQA 198 正式 run（run UUID `c45ac49f84f4499c87f45ede245cd058`）在 13:37 服务崩溃，
139/198 题变成 timeout（45×HTTP 500 + 93×连接拒绝 + 1 无响应）。原生 lm-eval 的 exact_match
把 timeout 排除出分母：strict-match = **57/59 = 0.9661**，而 results JSON 的
`n-samples` 仍为 `original=198, effective=198`（并记录 timeout=139）。

旧 `acceptance.py issue` 对同一 run 返回 **PASS** 并签发 `passed=true, score=0.9661, threshold=0.88`
的 schema3 gate（已存证据 `analysis/op-010b/evidence/INVALID-run-spurious-issue-gate.json`，
本机未同步该远端目录）。这是工具口径漏洞：**timeout/失败样本没有计入分母，幸存者偏差通过门禁**。

根因路径：

1. `acceptance.verify_run_record()` 调用 `validate_sample_file(..., enforce_output_health=False)`
   后**丢弃返回的 health summary**；结构校验只要求 198 个唯一 doc_id，不要求 198 个有效回答。
2. `acceptance.score_check()` 只读 results JSON 里的聚合 metric，不检查该 metric 的分母。
3. `verify_result_provenance()` 只核对 `n-samples.original/effective == 198`，而这两个字段在
   timeout run 上仍是 198/198，无法暴露 metric 分母缩水。
4. `allow_timeouts` 只是兼容字段，未参与 gate；旧行为等价于“始终允许 timeout”。

## 2. 修复点（最小、可测、正常 run 行为不变）

### evaluation/accuracy/sample_validation.py

- 新增 `record_http_error()`：识别样本行上的 `http_status/status_code/status>=400` 以及
  `error/error_type/exception` 显式错误。
- `validate_sample_file()` 现在逐题累计并返回：`valid_samples`、`invalid_samples`、
  `invalid_sample_ids`、`timeouts`、`empty_outputs`、`garbled_outputs`、`truncations`、
  `abnormal_finish_reasons`、`http_errors`。原有字段与 `enforce_output_health` 语义保留。
- 有效性口径：回答非空、无 `<TIMEOUT>`/timeout 标记、无 U+FFFD、无显式截断、
  `finish_reason` 缺失/`stop`/`eos` 之外视为异常、无记录级 HTTP/传输错误。

### evaluation/accuracy/acceptance.py

- 新增 `IncompleteRunError`（`status = "incomplete"`），与“分数低于阈值”的 failed 明确区分。
- 新增 `require_complete_summary()`：唯一 sample 数、有效回答数、timeout、空回答、乱码、
  截断、异常 finish_reason、HTTP 错误任一不满足 → `incomplete`。
- 新增 `metric_sample_totals()` / `reconcile_metric_denominator()`：从原生 samples 的逐样本
  metric（例如 `exact_match`，按 `filter` 后缀选择 strict-match 行）重建分母与总和；
  分母必须等于契约 `expected_samples`，重建分数必须等于 results JSON 的 metric。不一致即拒绝。
- `verify_run_record()`：完整性检查后保留原 `score_check`，再执行分母一致性核对；二者都通过才返回 score。
- `verify_result_provenance()`：若 results 的 `n-samples.timeout` 存在且非 0，直接判 `incomplete`。
- `issue_gate()`：捕获 `IncompleteRunError` 时**不签发 passed gate**，改写
  `kind="accuracy_gate_incomplete", status="incomplete", passed=false` 的拒绝回执并继续抛出。
- CLI：`issue` 遇到 incomplete 以**退出码 2** + `INCOMPLETE:` 结束（阈值失败仍为退出码 1 + `FAIL:`）。
- `allow_timeouts` 保持原兼容字段语义（只校验为 bool，不影响正式 gate）；无论其取值，
  gate 现在都要求 timeout=0。

### evaluation/accuracy/README.md

更新“样本检查/gate”说明：明确完整性与分母重建参与 gate、incomplete 拒绝回执与退出码、
`allow_timeouts` 不放松 timeout=0 要求；独立的 health observation 仍仅作诊断。

## 3. 单测（`unit_tests/test_acceptance.py`）

新增/改写 4 组用例（沿用现有 `GateTest` 合成 service/contract/provenance 夹具）：

| 用例 | 构造 | 期望 |
|---|---|---|
| `test_gate_accepts_complete_198_run_with_per_sample_metric` | 198/198 有效、逐样本 `exact_match` 齐全、score=178/198 | PASS，行为不变 |
| `test_gate_rejects_timeout_run_even_when_native_score_meets_threshold` | 59 有效 + 139 timeout、`n-samples` 198/198 + timeout=139、metric 57/59=0.9661、threshold 0.88 | `IncompleteRunError`，回执 `status=incomplete/passed=false`，`check_gate` 拒绝 |
| `test_gate_rejects_metric_denominator_mismatch` | 198 行结构完整，但仅 59 行有逐样本 metric，metric 报 57/59 | `ValueError: metric denominator ...`，拒绝 |
| `test_empty_or_abnormal_finish_reason_is_incomplete` | 空回答 / `finish_reason=content_filter` | `incomplete`，对应计数 >= 1 |
| 原 `test_gate_accepts_timeout_when_score_meets_threshold` | 旧“timeout 仍通过”断言 | 已替换为拒绝用例（漏洞本身） |

## 4. 验证结果（本地，无远端请求）

```bash
PYTHONPYCACHEPREFIX=/tmp/e2e-eval-pycache .venv/bin/python -m unittest discover -s unit_tests -p 'test_*.py'
# Ran 416 tests in 17.237s — OK (skipped=3)

./scripts/validate-local --code
# PASS: Python compilation / Tool unit tests (416, skipped=3) / Inventory /
#       Shell and playbooks / Original asset hashes (11) / Diff whitespace
# Validation passed (--code); no remote checks were run.
```

CLI 级复核（合成复现 59 有效 + 139 timeout、`n-samples` 198/198、metric 57/59）：`acceptance.py issue`
返回 `exit_code=2`、stderr `INCOMPLETE: run is incomplete: 59 valid answers instead of 198; 139 timeout sample(s)`，
输出回执 `kind=accuracy_gate_incomplete, status=incomplete, passed=false`，不再生成 passed gate。

原始 runner 未被修改：`test_original_runner_unchanged` 与 validate-local 的
`Original asset hashes`（11 项）均通过。

## 5. 影响面与向后兼容性

- **正常 run 不变**：198 唯一 sample、全部有效回答且 metric 分母=198 时，gate 结果与旧版一致；
  `score >= threshold` 仍是唯一分数判据，阈值未降低。
- **仅新增拒绝**：timeout、空回答、乱码、显式截断、异常 finish_reason、HTTP/传输错误、
  metric 分母与 198 不一致、results 显式报告 timeout>0。这些情况原本就可能产出错误 PASS。
- **产物 schema 未变**：正常 gate 仍为 schema3；新增的只是各 helper 的 summary 字段与
  incomplete 拒绝回执（`check_gate` 因 `passed != true` 自然拒绝）。
- **历史证据**：已签发的正常 gate 可继续 `check`；若旧 gate 来自 timeout run，
  `check` 现在会因重验 run-record 而拒绝——这正是本修复的目标，不修改任何历史文件。
- **兼容字段**：`allow_timeouts` 字段与类型校验保留，README 明确其不放松正式 gate。
- **不影响**：性能 gate 的 rebind/cache/performance-bind 路径只在源头 schema3 gate 通过后使用；
  原始 samples/results/契约/服务 manifest 格式与 runner 行为均未改。

## 6. 对本次 59/198 run 的复核结论

用新口径复核 2026-11-26 的 GPQA 198 run：samples 含 139 个 timeout（139/198 无有效回答）、
results `n-samples.timeout=139`、逐样本 strict-match metric 分母仅 59 →
**run = incomplete，gate 拒绝签发（不产生 passed gate）**；不再出现 0.9661 的伪 PASS。
即使按契约“timeout 计错、保留 198 分母”折算，分数也只有 57/198 = **28.79% < 0.88**，结论仍为失败。
