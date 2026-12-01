# GPQA 30K 复跑（sync-copy）：21/198 中断，部分样本 90.5%（2026-11-25，mx-125）

## 背景
PIECEWISE（关 FULL graph）也复现死锁（120 条 alarm：96 MARKER + 24 NDRANGE），MACA_EXT_GRAPH_LAUNCH_MODE=0 亦无效。按计划改用 VLLM_FL_SYNC_OUTPUT_COPY=1 跑 GPQA 30K（C16、temp=1.0、top_p=0.95、max_tokens=30000、198 题）。

## 结果：仍中断
- 开始 12:07，12:22:12 引擎 EngineCore encountered a fatal error，随后 EngineDeadError，sample_tokens timed out 共 19 次；
- 评测侧 APIConnectionError，进度停在 21/198；
- 注意：serve 日志里 MX_COMMAND alarm = 0（这次没有 SDK 告警），但引擎同样死亡，说明 sync-copy 改变了告警链条，底层 stall 仍以另一种方式致命；
- 服务已清理，8 卡 858 MiB 空闲。

## 部分样本结果（可用信号）
对 21 条已完成预测做本地打分（解析 ANSWER: [A-D]，与 metadata.correct_answer 在选项文本中匹配）：

| 项 | 值 |
|---|---|
| 样本数 | 21 |
| 正确 | 19 |
| 准确率 | 90.5% |
| 解析失败 | 0 |
| 截断 | 无（max_tokens=30000 未触发） |

样本量小、非全量，仅作趋势参考；方向与 4K 跑中未截断子集 94.7% 一致。

## 与 4K 结果对比

| 配置 | 总分 | 截断率 | 未截断子集 |
|---|---|---|---|
| max_tokens=4096、C8 | 67.68%（134/198） | 52.0% | 94.7%（90/95） |
| max_tokens=30000、C16（本次，中断） | 无全量分数 | 0（21 条内） | 部分样本 90.5%（19/21） |

结论：4K 的 67.68% 主要是截断造成的；放开到 30K 后已完成样本准确率 90.5%，与未截断子集 94.7% 同量级，支持三处替换未伤精度。

## 当前瓶颈
30K 全量评测在 C16 下仍会触发平台 stall（本次无 alarm，但引擎仍死）。要继续拿全量分数，需进一步降并发或降 token 上限：
1. C4 + 30000 tokens（预计 3-5 小时，稳定性最好）；
2. C8 + 16000 tokens（约 2 小时，截断率显著低于 4K）；
3. 或接受现有证据（4K 未截断 94.7% + 30K 部分 90.5%）。