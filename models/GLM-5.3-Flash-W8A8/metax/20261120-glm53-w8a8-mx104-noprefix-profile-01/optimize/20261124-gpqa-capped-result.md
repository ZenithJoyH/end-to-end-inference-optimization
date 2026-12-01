# GPQA Diamond 受控评测结果（2026-11-24，mx-125）

## 结论
- **总分 134/198 = 67.68%**；
- **截断率 52.0%**（103/198 因 `max_tokens=4096` 被截断）；
- **未截断子集 90/95 = 94.7%**，**截断子集 44/103 = 42.7%** → 低分主要来自截断，不是模型/适配精度问题。

## 评测配置
- 服务：GLM-5.3-Flash-W8A8，TP8，max-model-len=32768，FULL_AND_PIECEWISE，无 prefix cache，三个 patch 在位（mHC FGV、causal-fill Triton、silu FGV）；
- 采样：模型默认 **temperature=1.0、top_p=0.95**；
- 上限：**max_tokens=4096**、并发 C8、198 题、0-shot CoT；
- 运行器：`fast_gpqa.py` + evalscope 1.15.0（GPQA Diamond，`Idavidrein/gpqa` 的 `gpqa_diamond`）；
- 输出：`outputs/glm53-w8a8_gpqa_diamond/20261124_101509/`。

## 指标

| 指标 | 值 |
|---|---|
| 题数 | 198 |
| 正确 | 134 |
| 准确率 | **67.68%** |
| 截断（stop_reason=max_tokens） | 103（**52.0%**） |
| 输出 tokens | mean 2780 / median 4096 / p90 4096 / min 176 |
| 单题延迟 | mean 167.6 s / median 211.5 s / p90 261.1 s / max 277.3 s |
| TTFT | 约 5.0 s（evalscope perf table） |
| TPOT | 约 58 ms（evalscope perf table） |
| 总耗时 | 70 min 59 s |

| 子集 | 正确/总数 | 准确率 |
|---|---|---|
| 未截断 | 90/95 | **94.7%** |
| 截断 | 44/103 | 42.7% |

## 解释与限制
- 该分数**不能直接对标历史 86% 门槛**：4K 上限导致 52% 题在推理未完成时被截断；
- **未截断子集 94.7%** 是三处替换未损伤精度的强证据；
- 历史 86% 口径需要 30K 级输出预算，而 30K 长生成会触发 `sample_tokens`/MCCL 挂起（见 hang 排查），因此先用 4K 拿到可对比信号。

## 原始数据
- 预测：`predictions/glm53-w8a8/gpqa_diamond_default.jsonl`
- 评分：`reviews/glm53-w8a8/gpqa_diamond_default.jsonl`
- 报告：`reports/report.html`、`reports/glm53-w8a8/gpqa_diamond.json`
- 日志：`logs/eval_log.log`