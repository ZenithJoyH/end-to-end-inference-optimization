# 20261120-mx117-tp4-dp2-noprefix-profiling / optimize

<!-- e2e:summary:start -->

- 案例：20261120-mx117-tp4-dp2-noprefix-profiling
- 当前状态：optimization_in_progress
- 当前候选：op-005-w8a8-fused-qkv-a
- 下一步：op-005 保留（待正式精度）；下一步 op-006 decode 通信 overlap（ReduceScatter FC4/FC8、Broadcast int8）与正式精度

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| profile-001 | completed | p1024-d1024-c64-n64 | [profile-001.md](profile-001.md) |
| op-001 | not_retained_due_to_run_drift | p1024-d1024-c64-n64 | [op-001-bmm-out-blacklist.md](op-001-bmm-out-blacklist.md) |
| op-002 | performance_candidate_retained | p1024-d1024-c64-n64 | [op-002-w8a8-native-coverage.md](op-002-w8a8-native-coverage.md) |
| op-003 | rejected_engine_failure | p1024-d1024-c64-n64 | [op-003-prefill-chunk-8192.md](op-003-prefill-chunk-8192.md) |
| op-004 | rejected_no_win | p1024-d1024-c64-n64 | [op-004-indexer-backend.md](op-004-indexer-backend.md) |
| op-005 | performance_candidate_retained | p1024-d1024-c64-n64 | [op-005-w8a8-fused-qkv-a.md](op-005-w8a8-fused-qkv-a.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| p1024-d1024-c64-n64 | diagnostic | total_kernel_ms | 22853.394 | ms | diagnostic |
| p1024-d1024-c64-n64 | diagnostic | mixed_kernel_ms | 18068.189 | ms | diagnostic |
| p1024-d1024-c64-n64 | diagnostic | decode_kernel_ms | 4210.488 | ms | diagnostic |
| p1024-d1024-c64-n64 | warmup | output_throughput | 478.017 | token/s | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-002 | output_throughput | 635.96 | token/s | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-002 | median_ttft_ms | 15034.2 | ms | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-002 | median_tpot_ms | 85.78 | ms | diagnostic |
| p1024-d1024-c64-n64 | revert2 | output_throughput | 523.63 | token/s | diagnostic |
| p1024-d1024-c64-n64 | revert2 | median_tpot_ms | 101.06 | ms | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-005 | output_throughput | 672.9 | token/s | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-005 | median_ttft_ms | 14315.4 | ms | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-005 | median_tpot_ms | 80.97 | ms | diagnostic |
| p1024-d1024-c64-n64 | candidate:op-005 | median_itl_ms | 76.13 | ms | diagnostic |

<!-- e2e:summary:end -->
