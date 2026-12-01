# op-014b：GPQA-198 重跑 → 分数 → gate → 生产恢复（执行报告）

日期：2026-11-27。Host：**mx-60**。执行：op-014b 子 Agent。
结论：**run 被外部 STOP 终止，未产生有效分数，gate 未签发；生产已由外部 op-013 停机流程恢复，本 Agent 仅核验。**
本 Agent 未重启评测、未重启服务、未改配置、未改源码/共享脚本。

## 结果速览（前 3 行口径）

| 项 | 值 |
|---|---|
| ① strict-match 分数 | **无有效分数**（run 于 53/198 停止，未生成 results/samples；不能按 198 分母报告） |
| ② gate 状态 | **not_issued / incomplete**（无 run-record，无法 finalize/issue；不存在 gate 文件，故无 gate 路径/SHA） |
| ③ 与上游 92.42%（183/198）差异 | **无法评估**（未完成，无分数；62000 vs 96000 预算差已披露，触顶/超时数不可测） |

## 1. 终止事件与时间线（实测/证据）

| 时刻 (+08:00) | 事件 | 证据 |
|---|---|---|
| 10:57:47 | 正式 run 启动，UUID `c3ca6d113b18406882882c96a92eab27` | `effective_config.json`、`frozen-inputs.json` |
| 11:28 → 13:28 | 每 10 min 有界监控 13 次；进度 14→53 题；进程/health/ERROR/Xnack 均稳定 | `evidence/monitor.log`（22 条采样） |
| ~13:11–13:14 | 最后进度：tqdm **53/198**（2:17:04），`lm_eval.log` 停止增长 | `evidence/last-tqdm.txt`、`evidence/lm-eval.tail.txt` |
| 13:16:22 | 外部写入 `analysis/op-014b/STOP.txt` | `evidence/STOP.txt` |
| 13:20:36 | STOP.txt 记录 `reason=user requested stop` | 同上 |
| 13:29:49 | 精度实例（prefix ON）vLLM 关停；13:30 起以 `--no-enable-prefix-caching` 启动生产实例（op-013 restart013，mode=a7） | `evidence/server-op014.tail.txt`、`evidence/prod-final-restart.log`、`analysis/op-013/evidence/service-prod-final.json` |
| 13:30:20 | 评测容器 `qwen38-gpqa-eval-prep` **Exit(137)**（被外部 kill，非 OOM：OOMKilled=false） | `evidence/eval-container-state.json` |
| 13:28 → 13:30 | 监控检测到 driver 进程消失（ALERT）；本 Agent 立即取证并停止推进，未重启任何进程 | `evidence/monitor.log` |

**完成度**：响应缓存 **58/198（29.3%）**；tqdm 完成 **53/198**；`results_*.json`、`samples_*.jsonl`、`run-record.json` **均不存在**（`evidence/result-artifacts-absence.txt`）。
**GPU/内核**：dmesg Xnack 累计 5053 行，**最后一次为 2026-11-26 17:00:23**，本轮运行期间 **0 新增**；无 OOM/GPU reset 记录（`evidence/dmesg-xnack.txt`）。终止原因是外部 STOP + 生产恢复，不是 GPU 崩溃。

## 2. 分数（不可出具）

- **strict-match**：不可计算。lm-eval 原生结果与 samples 未落盘，无法给出 x/198 与百分比、逐项 filter（strict-match / flexible-extract）指标、timeout/失败数、198 唯一 ID 完整性、空/截断/重复/乱码统计。
- 已缓存 58 条响应仅为中间态（cache DB），**不能**作为分数依据；按项目口径（198 分母、timeout 计入错误、samples 重建分母）该 run 不是可评分对象。
- 预算披露：本应 max_gen_toks=**62000**（上游 96000 的 64.6%，因本机 max_model_len=65536 而下调）；**触顶题数不可测**（无 finish_reason 落盘）。
- 上游对照：上游 183/198=92.42%；本轮无分数，**不做差异解释**，也不存在"按幸存样本"虚高的可能（未签发）。

## 3. Gate（未签发）

- `acceptance.py issue` 的前置输入 `run-record.json` 不存在；`formal_accuracy.py --finalize-run` 也要求原生 results/samples 唯一对，本 run 两者皆无 → **无法复验、无法签发**。
- 按新工具口径，即使强行有部分结果，timeout/缺样本也会判 `incomplete` 并拒绝签发；此处连分母都无法重建。**未生成任何 gate 文件**，故无路径/SHA 可报。
- 计划中的 gate 工具包已放至 `analysis/op-014b/tools/`（`acceptance.py` SHA256 `d8c9e05c…789d`，runner `82cf6e83…c61e`），仅用于将来重跑完成后的复验，本轮未使用。

## 4. 生产恢复（外部执行，本 Agent 核验）

生产实例由外部 **op-013 restart013（mode=a7, tag=prod-final）** 恢复；本 Agent 未执行重启，只做只读核验（`evidence/service-prod-after-stop.json`）：

| 项 | 实测 |
|---|---|
| health | **200** |
| 容器 / 端口 | `qwen3.8-flash-opt-20261123` / 18080 |
| 宿主 pid | **1431086**（旧精度实例 1302454 已退出） |
| start_ticks | **869809999** |
| argv 关键项 | **`--no-enable-prefix-caching`**（prefix OFF）、`--mamba-cache-mode align`、port 18080；argv SHA256（NUL 连接）= `40aeeb43…3b1c` |
| env | `VLLM_FL_QSA_PREFILL_NATIVE=1`；`VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_` |
| graph capture | **11/11**（`Capturing CUDA graphs … 11/11`） |
| server 日志 ERROR/Traceback | **0** |
| GPU 内存 | 48754–48756 MiB/卡（8 卡，与 op-013 prod 形态一致） |
| op-013 服务证据 | `analysis/op-013/evidence/service-prod-final.json` SHA256 `ad928033…14bb` |

**需上级注意的 1 处口径差异**：恢复实例的黑名单是 op-013 生产形态的 5 项 `clone,randn,normal_,index,index_put_`（包含但不等同于任务描述的仅 `index,index_put_`）。这是外部 op-013 脚本的既有生产形态，本 Agent 未改配置、也不擅自再重启去"纠正"。

评测容器已停止（Exit 137），**未重启**；产物（cache DB、日志）保留在原路径。

## 5. 证据与文件

远端 `analysis/op-014b/`（本文件为本地副本，路径同构）：

    gpqa-result-gate.md                   本文件
    STOP.txt                              外部停止标记（13:16:22 / 13:20:36）
    logs/monitor.log                      10-min 有界监控采样
    evidence/SHA256SUMS                   证据清单
    evidence/partial-progress.json        58/198 缓存进度
    evidence/result-artifacts-absence.txt results/samples/run-record 均无
    evidence/last-tqdm.txt                53/198 最后进度
    evidence/lm-eval.tail.txt             原生日志尾部（截断于停止时刻）
    evidence/formal-run.tail.txt          驱动日志尾部
    evidence/server-op014.tail.txt        精度实例关停日志尾部
    evidence/eval-container-state.json    评测容器 Exit 137 / OOMKilled=false
    evidence/prod-final-restart.log       外部生产切换记录
    evidence/service-prod-after-stop.json 恢复后生产实例核验
    evidence/dmesg-xnack.txt              Xnack 计数与最后时间
    tools/                                已修复 gate 工具副本（本轮未使用）

## 6. 未做事项（按指令）

- 未重启评测 / 未重启服务 / 未改配置 / 未改源码或共享脚本 / 未 stop 其他容器。
- 未用部分缓存样本凑分数；未签发任何 gate；未宣称已恢复生产（生产恢复由外部 op-013 完成）。