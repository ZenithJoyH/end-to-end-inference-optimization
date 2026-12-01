# op-010b：GPQA 198 结果与 gate 记录（运行中崩溃 → 无效 run，gate = failed/invalid）

① **strict-match 分数**：原生 0.9661（57/59 有效回答，±0.0238）；按冻结契约 198 分母（timeout 计为错误）= **57/198 = 28.79%** → 未达 threshold 0.88；139/198 题因服务崩溃无输出，本 run **不能作为精度结论**。
② **gate 状态**：**failed / invalid**，未签发有效 schema3 passed gate。记录：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-010b/gpqa-result-gate.md。取证用的 acceptance issue/check 会误判 PASS（见 §5，已标注 INVALID，不采用）。
③ **与上游 92.42%（183/198）差异解释**：本 run 崩溃导致 70.2% 题无输出（139 timeout：45×HTTP 500 + 93×连接拒绝 + 1 无响应），有效样本仅前 60 题中的 59 题，且这 59 题恰好完成率 96.61%，是"幸存者偏差"，与上游不可比；生成预算本机 max_gen_toks=62000 vs 上游 96000（已披露），59 题最大 completion 56,939，**0 题触顶**，预算未成为已完成题的限制。

日期：2026-11-26。Host：mx-60。执行：op-010b 子 Agent。run UUID：c45ac49f84f4499c87f45ede245cd058。

## 1. 结论

- GPQA 198 正式 run 于 11:03:58 启动，**13:37:24 服务 GPU Xnack/ATU 非法访存崩溃**（Xnack 0x8，kernel _index_jit_function；TP8 worker 死亡；EngineDeadError），评测在 59/198 有效回答后，将其余 139 题标记 <TIMEOUT> 并于 13:37:31 结束。
- 原生 lm-eval 0.4.8 的 exact_match 聚合把 timeout 样本排除出分母：strict-match=57/59=0.9661；**按契约应计 198 分母：57/198=28.79%，< 0.88，判定失败**。
- 因此本 run 无效：不签发 passed gate、不做 rebind/performance-bind、不重跑（重跑由主 Agent 决定）。生产服务已恢复 prefix-off/native-on（§6），评测容器已 stop 并保留。
- 崩溃现场与 in-flight 请求取证见 analysis/op-010b/crash-context.md（KV 用量仅 3.26%，排除 KV 超售；能复现于 c2 长 decode）。

## 2. 分数（原始 results / samples，未改写）

| 指标 | 原生值（分母=59 有效回答） | 契约口径（分母=198） |
|---|---|---|
| **exact_match,strict-match** | **0.9661016949152542**（57/59，stderr 0.0237621874） | **57/198 = 0.2878787879（28.79%）** |
| exact_match,flexible-extract | 0.3050847457627119（18/59，stderr 0.0604591688） | 18/198 = 0.0909090909（9.09%） |

- n-samples：original=198，effective=198，**timeout=139**，refusal_rate=0.702。
- 逐 filter 行数：strict-match 198 行、flexible-extract 198 行（共 396 行，198 唯一 doc_id）；timeout 行在样本中为 resps=["<TIMEOUT>"]、filtered_resps=["[invalid]"]、usage=null、exact_match=null；**每条 timeout 的样本级 exact_match 为空，正是 0.9661 分母=59 的来源**。样本级 exact_match=1 的行共 57（strict）/18（flex），对 198 求均值即 28.79%/9.09%。
- 评测时长 9,201.0 s；结果时间戳 results_2026-11-26T05-37-31.653951.json。

## 3. 完整性与输出健康

- 完整性：198 唯一 doc_id（0–197 齐全），每 filter 各 198 行，无重复/缺失；但 **139 题为 timeout**，非有效回答。
- 已完成 59 题健康：空回复 0、乱码（U+FFFD）0、显式截断 0（59/59 finish_reason=stop）、重复启发式 0；prompt 230–685 tokens（mean 379.6），completion 365–56,939（mean 9,970.1），total 最大 57,391（doc 32）。
- 故"结构完整"不等于"分数有效"：本 run 的分数仅覆盖 59 个非 timeout 样本。

## 4. 生成预算披露（62000 vs 上游 96000）

- 契约/配置：c2、max_gen_toks=**62000**（因本机 max_model_len=65536，2933 max prompt + 62000 < 65536）、timeout=21600 s、max_retries=0、temperature=1/top_p=0.95/top_k=20/enable_thinking=True/reasoning_effort=xhigh、seed=42。
- 上游对照：frameworks/vllm-plugin-fl/acceptance/accuracy-gpqa-100k.md：198 题、单题 96000 上限、c2、strict-match 183/198=**92.42%**、阈值 ≥0.88。
- 本 run：59 个完成样本中 **0 题 ≥62000 / 0 题 ≥60000 / 0 题 ≥96000**，最大 56,939（doc 32）；预算缩减未在已完成样本上触顶，但 139 个 timeout 样本无法评估预算影响。不得用 57/59 与 92.42% 直接比较（样本量/题目子集/预算均不同）。

## 5. gate 签发/复验取证（本 run 拒绝签发）

- 按 README 执行了 acceptance.py issue 与 acceptance.py check（stage 工具 SHA：acceptance.py d61add40…b97d、formal_accuracy.py ad7fb742…bfa6，与本地仓库一致）。**两者均返回 PASS**，生成 gate：score=0.9661016949152542, threshold=0.88, passed=true。
- 该 PASS 是**工具口径漏洞**：verify_run_record → score_check 只读原生 metric，未拒绝 139/198 timeout；allow_timeouts 不参与 gate，且 exact_match 分母=59。按契约 scoring_note（timeout 计为错误、保留在 198 分母）应判 28.79% < 0.88。
- 该 gate **不采用为验收结论**，仅作取证保存并显式命名为 INVALID：
  - evidence/INVALID-run-spurious-issue-gate.json（SHA 48d0ddeff14a2f198c5728f19a7c1a33c6f806b4cda63e2e6d385170c0dd018c）
  - evidence/INVALID-run-spurious-issue.log（issue/check 的 PASS 原文，SHA a20ed2979aaa6aff69fe074b0036f760953cfa1516a735ed3e106fefdc9198b4）
- 未修改分数、未伪造版本/字段；没有发生 lm-eval 0.4.8 vs 解析器 0.4.9 的结构性拒绝（verify_result_provenance 通过），故不需要 --finalize-run。
- 正式 gate 状态：**failed / invalid**（无有效 gate 文件）。若后续修复崩溃并重跑 198 题，需以新 run UUID 重新签发。

## 6. 生产服务恢复（prefix OFF + native ON）

执行 analysis/op-010/commands/rollback-prefix-off.sh（SHA f79d3115…5675），日志 analysis/op-010/logs/server-op010-rollback-prefix-off.log：

| 项 | 实测 |
|---|---|
| 新实例 | 宿主 pid **103796**，start_ticks **861276576**，13:48:02 启动，13:51:17 health=200（约 175 s，含 graph capture） |
| argv | TP8 / max-model-len **65536** / max-num-seqs **64** / max-num-batched-tokens **8192** / kv-cache-memory-bytes **10737418240** / mamba-cache-mode align / 显式 **--no-enable-prefix-caching ×1**（无 --enable-prefix-caching）/ port 18080；无 async 开关 |
| native | VLLM_FL_QSA_PREFILL_NATIVE=1、SPLITK_PREFILL_BN=16、WARPS=2、VLLM_USE_V2_MODEL_RUNNER=1、VLLM_FL_USE_FLAGGEMS_VLLM=1 |
| 健康 | /health=**200**；/v1/models 正常返回 Qwen3.8-Flash-Next、max_model_len=65536 |
| 图捕获 | Capturing CUDA graphs (FULL): 100% **11/11**，8 个 worker Graph capturing finished |
| 日志 | ERROR 行 **0**；KV cache **797,290 tokens / 12.17x**（= op-009 生产默认值）；mamba cache 强制 none warning 出现（prefix-off 预期） |
| 容器 | qwen3.8-flash-opt-20261123 Up；评测容器 qwen38-gpqa-eval-prep 已 **exited**（保留，不删除） |
| 恢复后故障 | 13:48 之后 dmesg 新增 Xnack=0 |

现场状态 JSON：analysis/op-010b/evidence/service-restored.json（SHA bc817ca9…f0f5）；恢复日志 SHA（13:51:44 采集时刻）d5f52f2be301411502dfa3949a5b497dce14f616849af914d6c35336fbc447f6。

## 7. 原始结果 SHA-256

| 文件 | SHA-256 |
|---|---|
| results_2026-11-26T05-37-31.653951.json | 360999a0d8e69249dea40cca77900e94532735b2c1c539e5d158c641968f6968 |
| samples_gpqa_diamond_generative_cot_2026-11-26T05-37-31.653951.jsonl | 29c6ce45d239148cc1e2baca486cb1354be351f4f9b2cf4e8b5762aa06eca77c |
| lm_eval.log（run 内） | 02196b533c02330b08677453dbb79323170073fa4c47859b6e5b0cd7edab7a76 |
| formal-run.log | cf7e71d17dd35ad4ad94e4075abbfc363036bc54b482ef61ca94d5b4f0255e44 |
| server-op010-gpqa-prefix-on.log | eb117840ebe2f841831dd42f8f94ccfd4b1afcbc35fe2be5b27a2e80022681aa |
| run-record.json（已生成但本记录不采用其通过结论） | d8e6294aa3520fda67474bee71f9a0aa7ec916ea4f4d1753aadaf2c90174a8fc |
| 全量分析 JSON | ace427e0b05c39ee554cc157c40454f871316faf0b19b2dc465ded8e8c910ce5 |

全部证据清单：analysis/op-010b/evidence/SHA256SUMS-op-010b-evidence.txt、SHA256SUMS-run-artifacts.txt。

## 8. 建议（不改本轮结论）

1. 先按 op-011 根因修复 _index_jit_function 路径的 Xnack/ATU 非法访存（长 decode + 新 prefill 同批即可触发），再重跑 GPQA 198；
2. 修复 acceptance.py / verify_run_record 的口径：当 n-samples.timeout>0 时，要么按 198 分母计 0 分，要么拒绝签发（当前会把 70.2% timeout 的 run 误判 PASS）；
3. 重跑仍用新 run UUID、c2/max_gen_toks=62000，并在报告中继续披露预算差异与 timeout 数。
