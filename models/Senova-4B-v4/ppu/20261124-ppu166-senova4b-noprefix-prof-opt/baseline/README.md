# baseline

<!-- e2e:summary:start -->

- 案例：20261124-ppu166-senova4b-noprefix-prof-opt
- 当前状态：completed
- 当前候选：—
- 下一步：profile the anchor service and select optimization candidates

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| chat-1024-1024-c64-n128 | anchor_baseline | request_throughput | 3.136 | req/s | rounds 2-4 mean of 4 (first round warmup), 128/128 success, prefix cache off |
| chat-1024-1024-c64-n128 | anchor_baseline | output_throughput | 3211.73 | output tok/s | rounds 2-4 mean |
| chat-1024-1024-c64-n128 | anchor_baseline | mean_ttft_ms | 2598.83 | ms | rounds 2-4 mean |
| chat-1024-1024-c64-n128 | anchor_baseline | mean_tpot_ms | 17.385 | ms | rounds 2-4 mean |
| chat-1024-1024-c64-n128 | anchor_baseline | p99_ttft_ms | 4694.67 | ms | rounds 2-4 mean |

<!-- e2e:summary:end -->


冻结服务配置与无 profiler 基线（prefix cache off，1024/1024 C64 N128）。

- 源适配容器：`Senova-4B-v4`（只读核验，不改动）
- 独立优化容器：`senova-4b-v4-opt-20261124`，同一 image id `sha256:401ba13c…`，
  mount parity passed（`00-control/mount-comparison.json`）
- 基线（4 轮，去首轮均值）：3.136 req/s、3211.7 out tok/s、mean TTFT 2598.8 ms、
  p99 TTFT 4694.7 ms、mean TPOT 17.385 ms、128/128 成功
- 与适配期正式性能（3.06 req/s / 3139.5 tok/s / 2525 ms / 17.92 ms）差 <3%，可作 anchor
- 证据：远端 `01-baseline/service.log`、`01-baseline/bench/base{1..4}.json`
