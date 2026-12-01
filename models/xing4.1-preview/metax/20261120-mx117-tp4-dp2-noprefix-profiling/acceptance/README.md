# 20261120-mx117-tp4-dp2-noprefix-profiling / acceptance

<!-- e2e:summary:start -->

- 案例：20261120-mx117-tp4-dp2-noprefix-profiling
- 当前状态：accuracy_complete_not_gated
- 当前候选：op-005-w8a8-fused-qkv-a
- 下一步：60K+thinking 完整 198 题已跑：strict=90.50%（162/179 非 timeout；timeout=19，按 198 计为 81.82%）。未签发正式 gate（缺 image_lineage/mount_parity 与预冻结 threshold）；下一步按正式验收容器和阈值补 gate，或优化 19 个 timeout 长题

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| gpqa_diamond_generative_cot-c32 | candidate:op-005 | exact_match_strict | 0.6767676767676768 | ratio | full_198_30k |
| gpqa_diamond_generative_cot-c32 | candidate:op-005 | exact_match_flexible | 0.3080808080808081 | ratio | full_198_30k |
| gpqa_diamond_generative_cot-c32-60k | candidate:op-005 | exact_match_strict | 0.9050279329608939 | ratio | full_198_60k_timeout_excluded_179 |
| gpqa_diamond_generative_cot-c32-60k | candidate:op-005 | exact_match_flexible | 0.46368715083798884 | ratio | full_198_60k_timeout_excluded_179 |
| gpqa_diamond_generative_cot-c32-60k | candidate:op-005 | exact_match_strict_timeout_as_wrong | 0.8181818181818182 | ratio | full_198_60k |
| gpqa_diamond_generative_cot-c32-60k | candidate:op-005 | completed_samples | 198 | samples | full_198_60k |
| gpqa_diamond_generative_cot-c32-60k | candidate:op-005 | timeout_samples | 19 | samples | full_198_60k |

<!-- e2e:summary:end -->
