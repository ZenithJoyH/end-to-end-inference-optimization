# 20261124-mineru-ppu166-noprefix-prof-opt / optimize

<!-- e2e:summary:start -->

- 案例：20261124-mineru-ppu166-noprefix-prof-opt
- 当前状态：candidate-verified-performance-and-output-identity
- 当前候选：opt-001 FlagGems 作用域收敛到 GEMM（VLLM_FL_FLAGOS_WHITELIST）
- 下一步：正式精度/文档级回归 + prefix cache 开启态对照 + 是否平台化到 thead.yaml 的决策； gemm-keep（FlagGems 保留 GEMM + 原生结构算子）已按 8 页 C=4 A/B 否决

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| profiling-01 | diagnostic-delivered | — | [20261124-profiling-01.md](20261124-profiling-01.md) |
| profiling-02 | diagnostic-delivered | — | [20261124-profiling-02-optimized.md](20261124-profiling-02-optimized.md) |
| profiling-03 | diagnostic-delivered | — | [20261124-profiling-03-host-breakdown.md](20261124-profiling-03-host-breakdown.md) |
| opt-003 | 否决黑名单路线；维持 opt-001 whitelist 为最终版本 | — | [20261124-opt-003-blacklist-ab.md](20261124-opt-003-blacklist-ab.md) |
| opt-002 | 否决，不写入部署脚本/平台配置；维持 opt-001 | — | [20261124-opt-002-gemm-keep-ab.md](20261124-opt-002-gemm-keep-ab.md) |
| opt-001 | candidate-verified-not-formally-accepted | — | [20261124-opt-001-flaggems-scope.md](20261124-opt-001-flaggems-scope.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| frozen-page-throughput | baseline | pages_per_minute | 43.13 | pages/min | 8 pages, page concurrency 4, graph FULL, prefix cache off, card 3 |
| frozen-page-throughput | candidate | pages_per_minute | 70.49 | pages/min | same workload, VLLM_FL_FLAGOS_WHITELIST=GEMM |
| frozen-page-latency | baseline | page_latency_mean | 5.55 | s | same workload, median of 5 runs |
| frozen-page-latency | candidate | page_latency_mean | 3.36 | s | same workload, median of 5 runs, card 12 |
| frozen-page-throughput-bl-min | rejected-candidate | pages_per_minute | 33.45 | pages/min | 8 pages, page concurrency 4, card 12, median of 5 runs, VLLM_FL_FLAGOS_BLACKLIST 10 structural ops |
| frozen-page-throughput-bl-max | rejected-candidate | pages_per_minute | 69.08 | pages/min | 8 pages, page concurrency 4, card 12, median of 5 runs, VLLM_FL_FLAGOS_BLACKLIST near-total |
| frozen-page-throughput-gemm-keep | rejected-candidate | pages_per_minute | 33.37 | pages/min | 8 pages, page concurrency 4, card 12, median of 5 runs, VLLM_FL_FLAGOS_BLACKLIST structural ops |
| frozen-page-throughput-gemm-only | candidate | pages_per_minute | 70.83 | pages/min | 8 pages, page concurrency 4, card 12, median of 5 runs, VLLM_FL_FLAGOS_WHITELIST=GEMM |
| decode-step-host | baseline | cpu_ms_per_step | 2.903 | ms | batch 4, 64 decode steps, CPU-only profiler |
| decode-step-host | candidate | cpu_ms_per_step | 1.93 | ms | batch 1, 256 decode steps, CPU+CUDA profiler (includes hggc launch API); 0.40 ms/token at batch 4 |

<!-- e2e:summary:end -->
