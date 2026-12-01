# op-007（部分完成）：decode 成本结构与并发扫描（子 Agent 中断，数据已保留）

experiment-id: 20261125-op007-decode-attribution；日期 2026-11-25。
说明：执行子 Agent 在 Phase A 扫描完成后中断（未留收尾报告）；现场已核验无残留：
服务 pid 2865827、health=200、生产默认 env、plugin 目录无 op-007 相关 patch（仅既存 moe_topk_compat.py）。
原始数据保留在 analysis/op-007/（summary.tsv / rounds.tsv / rounds-detail.jsonl / logs / smi）。

## 并发扫描（1024 in / 1024 out，T1.0/top_p0.95/top_k20，各 1 轮）

| c | TPOT mean (ms) | out tok/s | TTFT mean (ms) |
|---|---|---|---|
| 1 | 24.68 | 40.5 | 2947 |
| 2 | 28.45 | 70.3 | 847 |
| 4 | 35.52 | 112.6 | 5451 |
| 8 | 43.36 | 184.5 | 5705 |
| 16 | 59.33 | 269.7 | 4377 |
| 32 | 96.22 | 332.6 | 7598 |
| 48 | 137.75 | 348.4 | 18642 |
| 64 | 154.52 | 414.2 | 9835 |

## 拟合与结论（关键）

- 全段拟合：TPOT(c) = 25.7 ms + 2.14 ms/seq；分段：c8–c32 为 a=24.9 / b=2.22，c32–c64 为 a=42.0 / b=1.82；
  边际：c4→c8 1.96、c8→c16 2.00、c16→c32 2.31、c32→c48 2.60 ms/seq（c48→c64 降到 1.05，疑排队/噪声）。
- 在 c64（TPOT 154.5 ms）：固定开销约 25 ms（16%），每序列边际约 130–140 ms（84%）。
- 固定开销内部（结合旧 c8 kernel 分解外推）：TP8 AllReduce 96 次/step 约 11.5 ms 是 batch 无关固定项，
  其余约 13 ms 为 launch/CPU/同步；每序列边际主要是 batch=64 下 MoE/GEMM/attention 的计算。
- 含义：decode 高并发的 84% 是随 batch 增长的计算，不是主机开销；
  因此 (a) op-007 原定的 MoE out alias/去预清零主要利好 prefill/mixed（M 大的步），对 c64 decode 收益有限，建议暂缓；
  (b) async-scheduling（op-008）最多只能动 16% 的固定部分；
  (c) 真正拉近文档 decode 数字需要 MoE 小 batch（M=64、专家 M≈10）的 kernel/并行组织优化（EP 或专用 tile），属更大工程。

## 附：prefill 基线（同日，供后续对照）

- S1（8192/8 c2 n4）：TTFT mean 4902 ms；S2（4096/8 c8 n8）：TTFT mean 7003 ms。

## 下一步

- op-008（async-scheduling）在 c64 与 c8 的 A/B，验证文档 +42% 收益是否在本栈出现；
- 若 async 收益 ≤3%，转向 MoE/decode 计算的 kernel 优化（需专门立项）。
