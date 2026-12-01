# mx-119 final 版本 4K1K C64 profiling

- 状态：captured（诊断完成，未实施优化）
- 分类：diagnostic
- 场景：P4096 / D1024 / C64 / N64（N128 场景的 first-wave 子集）
- Host/容器：mx-119 / xing4.1-preview
- 服务：Xing4.1-Preview-opt2，TP4×DP2×EP8，FULL_DECODE_ONLY，非 prefix-cache
- 镜像：harbor.baai.ac.cn/flagos-inner-models-release/xing4.1-preview-...:202611231025
- 启动：start-model-tp4-dp2.sh --performance + torch profiler（record_shapes，max_iterations=40，ignore_frontend）

## 运行表现（完整 warmup 轮，no-profiler）

- 64 请求全部成功，0 failed
- output throughput 423.10 tok/s，total token throughput 约 2.1k tok/s
- mean TTFT 43,645 ms，median TTFT 43,645?；mean TPOT 107.94 ms
- 注意：profiled 轮只生成了 1,530 output tokens 就被 profiler 截断，不能当性能结果；trace 仅用于归因，热点排序以 trace 的 prefill 段为主

## Trace 覆盖

- dp0 rank0：243,958 个 kernel event，kernel 累计 73.81 s
- 551 个 iteration：prefill 2、mixed 65、decode 484
- mixed 65 次是 64 个 4096-token prefill chunk 与 decode 重叠段，占 kernel 69.44 s（94.1%）
- decode 484 次仅 1.07 s（1.5%）

## 总体热点（kernel 73.81 s）

| # | kernel | ms | 占比 | p50/call |
|---:|---|---:|---:|---:|
| 1 | maca_tile mqa_logits_q_shared（DSA indexer prefill） | 21,722 | 29.43% | 15.57 ms |
| 2 | sparse_attn_global_fwd（sparse MLA prefill） | 12,368 | 16.76% | 8.33 ms |
| 3 | mccl AllGather RING int8（EP all2all） | 8,490 | 11.50% | 3.18 ms |
| 4 | fused_moe_kernel | 7,584 | 10.28% | 2.26 ms |
| 5 | mccl ReduceScatter FC8 | 2,763 | 3.74% | 2.12 ms |
| 6 | _to_copy | 1,683 | 2.28% | — |
| 7 | Broadcast RING int8 | 1,493 | 2.02% | — |
| 8 | stack_copy | 1,362 | 1.85% | — |
| 9 | true_divide | 1,228 | 1.66% | — |
| 10 | Broadcast RING SIMPLE int8 | 1,227 | 1.66% | — |
| 11 | native vectorized elementwise | 1,222 | 1.66% | — |
| 12 | round | 1,215 | 1.65% | — |
| 13 | _copy_kernel | 957 | 1.30% | — |
| 14 | silu_and_mul | 887 | 1.20% | — |
| 15 | mctlass GEMM | 774 | 1.05% | — |

## 分阶段

### mixed（69.44 s，94.1%）

- mqa_logits 21.72 s（31.28%）
- sparse MLA 11.98 s（17.26%）
- AllGather int8 7.71 s（11.11%）
- fused_moe 7.26 s（10.46%）
- ReduceScatter FC8 2.76 s（3.98%）
- copy/quant 链（to_copy 1.65、stack 1.32、true_div 1.21、round 1.19、copy 0.92、silu 0.87、zero 0.72）约 8%

### decode（1.07 s，1.5%）

- Broadcast RING int8 0.468 s（43.7%）
- fused_moe 0.178 s（16.6%）
- fp8_paged_mqa_logits 0.073 s（6.8%）
- Reduce_RING_LL 0.054 s（5.0%）
- HQ32 score/value 0.065 s（6.0%）
- 其余 GEMM/quant/copy 分散

decode 约 2.2 ms/step，说明 4K1K 场景下 decode 不是主要耗时；本轮优化重点在 prefill/mixed。

## 优化机会判断

1. **DSA indexer prefill 29.4%（最大）**：15.57 ms/call，4096 query × 4.5k cache。当前已是 maca_c backend；之前同 shape 对比 tilelang 17% 慢、triton 38% 慢。下一步只能从 tile/KV layout/算法或 top-k 融合入手，不能只换 backend。
2. **sparse MLA prefill 16.8%**：8.33 ms/call。当前 kernel 是 Flash_fwd_kernel_traits<576,64,16,8,...>，head tile 16；TP4 下每 rank 32 heads，检查是否能用 H32 tile 或 SDK H64 padded 变体减少 launch/访存。
3. **EP all2all 11.5% + 3.7% ReduceScatter**：AllGather int8 2672 次、p50 3.18 ms；检查 AgRs 与 MoE 计算 overlap、dispatch/combine 合并或 all2all backend 选择。
4. **fused_moe 10.3%**：2.26 ms/call；检查 current MoE quant/route 优化是否仍是最优 block/stage，和 AllGather 一起看通信-计算重叠。
5. **host copy/quant 约 8-10%**：to_copy/stack/true_div/round/copy/silu/zero。最终 blacklist 已含 add/clamp/abs/neg，但未含 round/true_div/stack/to_copy；此前 microbench 显示 FlagGems 的 to_copy/stack 反而更快，需 A/B 而不是盲目加。
6. **decode Broadcast int8 43.7%**：只影响 1.5% 总时间，4K1K 下优先级低；如果后续切 D1K 长 decode 场景再处理。

## 建议下一轮实验

- op-101：sparse MLA prefill H32/H64 tile 变体，同 trace 段 microbench + 整模 A/B
- op-102：indexer logits + top_k 融合或 KV layout 变体（先 microbench，暂不动 backend）
- op-103：EP AllGather/ReduceScatter 与 MoE 计算 overlap（framework/通信）
- op-104：host copy/quant 小范围 blacklist A/B（round/true_div/stack）

正式比较需回到 4K1K C64 N128、同服务配置、no-profiler，并保留 baseline/candidate/revert。

## 证据

/public-flash/jinghao/xing4.1-preview/09-profiling-mx119/xing41-mx119-tp4-dp2-4k1k-prof-20261123-01/

- trace：traces/dp0_pp0_tp0_dcp0_ep0_rank0.1795414165581133647.pt.trace.json.gz（69.8MB）
- profiler_out：traces/dp0_pp0_tp0_dcp0_ep0_rank0.profiler_out.txt
- 分析：analysis/dp0.txt、analysis/dp0.json
- bench：bench.out（profiled 轮被截断，仅 warmup 指标可用）
- 服务日志：service.log