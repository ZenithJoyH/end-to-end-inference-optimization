# 20261123-mx119-tp4-dp2-final-4k1k-profiling / optimize

<!-- e2e:summary:start -->

- 案例：20261123-mx119-tp4-dp2-final-4k1k-profiling
- 当前状态：exploration_completed
- 当前候选：—
- 下一步：op-105 A/B/A 中 candidate +1.75% throughput、TTFT -17.4%（baseline/revert 紧合），待第二次重复与 blacklist 二分确认；之后 op-106 fused_moe 调优'

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| profile-001 | completed | p4096-d1024-c64-n64 | [profile-001.md](profile-001.md) |
| op-101 | rejected_no_available_implementation | p4096-d1024-c64-n64 | [op-101-sparse-mla-h32-h64.md](op-101-sparse-mla-h32-h64.md) |
| op-102 | kernel_swapped_but_only_5.6pct_in_production_layout_direction_closed | p4096-d1024-c64-n64 | [op-102-indexer-microbench-plan.md](op-102-indexer-microbench-plan.md) |
| op-103 | blocked_deep_ep_version_and_w8a8_format | p4096-d1024-c64-n128 | [op-103-ep-comm-overlap.md](op-103-ep-comm-overlap.md) |
| op-105 | ab_a_plus_1.75pct_ttft_minus_17pct_pending_repeat | p4096-d1024-c64-n128 | [op-105-host-copy-quant-blacklist.md](op-105-host-copy-quant-blacklist.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| p4096-d1024-c64-n64 | baseline | output_throughput | 426.79 | tokens/s | 4k1k-c64-d1024 |
| p4096-d1024-c64-n64 | candidate:op-102-triton | output_throughput | 428.22 | tokens/s | 4k1k-c64-d1024 |
| p4096-d64-c64-n64 | baseline | output_throughput | 43.13 | tokens/s | 4k1k-c64-d64 |
| p4096-d64-c64-n64 | candidate:op-102-triton | output_throughput | 42.32 | tokens/s | 4k1k-c64-d64 |
| p4096-d1024-c64-n128 | baseline | output_throughput | 412.33 | tokens/s | 4k1k-c64-d1024 |

<!-- e2e:summary:end -->
