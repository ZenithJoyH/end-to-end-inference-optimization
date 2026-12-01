# profile-001 TP4/DP2 非 prefix-cache graph profiling

- 状态：completed（诊断完成，不作性能收益结论）
- 分类：diagnostic
- 目标场景：p1024-d1024-c64-n64（mixed）
- 目标阶段：prefill / decode / mixed
- 依赖：mx-117 / xing4.1-preview / TP4×DP2×EP8 / FULL_DECODE_ONLY

## 优化方向与瓶颈依据

目标是在**关闭 prefix cache** 的已适配服务上，用一轮 torch profiler 找出 TP4/DP2/EP8 拓扑下占设备时间最多的 kernel/通信及其 shape，作为后续 framework 与 operator 候选排序的起点。本轮不修改代码、不启动优化实验，profiler-on 时间不作为性能结论。

## 采集契约与实际身份

| 项 | 实际值 |
|---|---|
| Host / 容器 | mx-117 / xing4.1-preview（host network） |
| 服务 | port 8138，served name `Xing4.1-Preview-opt`，PID 281479 |
| 拓扑 | TP4 × DP2 × EP8（`--tensor-parallel-size 4 --data-parallel-size 2 --enable-expert-parallel --all2all-backend allgather_reducescatter`） |
| 模型 | xing4.1-preview |
| prefix cache | **disabled**（`--no-enable-prefix-caching`；日志与实际 metrics 均为 0 命中） |
| graph | `FULL_DECODE_ONLY`；11 个 decode bucket（1…128）在两个 DP engine 上各完成 capture |
| profiler | torch，record_shapes=true，capture_torch_profiler=true，detailed_trace_annotation=true，ignore_frontend=true，max_iterations=40，gzip trace |
| workload | P1024 / D1024 / C64 / N64，random，temperature 0，ignore_eos |
| 轮次 | runs=2，warmup=1，profile-runs=last；profiled round 为 run 2 |
| 服务时间 | 18:11:00 启动，18:23:15 ready（graph capture 约 12 分钟），case 结束 18:37:57；随后 TERM 停止，八卡回到 859 MiB |

warmup round：输出吞吐 478.0 token/s，median TTFT 20.42 s，median TPOT 113.67 ms，median ITL 93.24 ms。
profiled round：输出吞吐 222.6 token/s（profiler 开销约 2×），median TTFT 17.79 s，median TPOT 270.12 ms，median ITL 93.69 ms。profiled 轮仅用于归因。

远端运行目录：
`/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-noprefix-prof-20261120-01`

## Trace 覆盖

主分析对象为 `dp0_pp0_tp0_dcp0_ep0_rank0.1795170744184316439.pt.trace.json.gz`（27,141,864 B，sha256 `13806b9c067477f175f498b90ff54ac7a448f6682b06976be743f45cc2c50887`）：

- 221,332 个 kernel event，kernel 累计 22,853.4 ms。
- 2,303 个 `execute_*` engine iteration：prefill 3、mixed 16、decode 2,284。
- mixed 的 16 次 iteration 是 64 请求、4096 token/batch 的 chunked prefill 与 decode 重叠段；它们占 kernel 总时间的 79.1%。
- decode 的 2,284 次 iteration 仅占 18.4%；decode step 的 annotation 间隔 p50 为 1.325 ms、p90 2.312 ms（32 token/engine-step）。
- DP1 的 rank0 覆盖 2,344 次 iteration，kernel 总量约 24.0 s（含 annotation 外的 1.25 s int8 broadcast），与 DP0 基本对称，但存在额外 out-of-iteration 通信，见“风险/未决”。

## 总体热点（dp0 rank0，占 kernel 总时间 22.85 s）

| # | kernel family | 时间 ms | 占比 | 次数 | p50 µs | 主要阶段 |
|---:|---|---:|---:|---:|---:|---|
| 1 | `scaled_mm_kernel`（W8A8 GEMM） | 7,117.9 | 31.15% | 8,880 | 801.6 | mixed 5,808 / decode 1,084 / prefill 226 |
| 2 | `fused_moe_kernel`（routed experts） | 2,468.8 | 10.80% | 3,360 | 734.8 | mixed 1,807 / decode 580 / prefill 81 |
| 3 | `maca_tile::mqa_logits_q_shared...`（DSA indexer logits） | 2,417.7 | 10.58% | 315 | 7,675 | mixed 2,418 |
| 4 | `mcclKernel_ReduceScatter_FC8_Sum_mccl_bfloat16` | 1,331.4 | 5.83% | 294 | 4,529 | mixed 1,331 |
| 5 | `sparse_attn_global_fwd_kernel`（sparse MLA） | 1,163.2 | 5.09% | 405 | 2,872 | mixed 1,125 / prefill 38 |
| 6 | `mcclKernel_ReduceScatter_FC4_LL_Sum_mccl_bfloat16` | 758.0 | 3.32% | 1,302 | 582 | decode 758 |
| 7 | `bmm_kernel` | 641.4 | 2.81% | 3,600 | 178 | mixed 577 / decode 43 / prefill 21 |
| 8 | `mcclKernel_ReduceScatter_RING_SIMPLE_Sum_mccl_bfloat16` | 556.3 | 2.43% | 378 | 1,472 | mixed 553 |
| 9 | `mcclKernel_Broadcast_RING_LL_Sum_int8_t` | 445.0 | 1.95% | 2,688 | 166 | decode 380 / prefill 51 |
| 10 | `_to_copy_func_kernel_rank_1` | 428.9 | 1.88% | 7,950 | 54 | mixed 412 |
| 11 | `mqa_logits_q_shared...`（第二变体） | 356.3 | 1.56% | 45 | 7,918 | mixed 356 |
| 12 | `stack_copy_func_kernel_4` | 338.7 | 1.48% | 3,600 | 94 | mixed 329 |
| 13 | `true_div_func_kernel_rank_2` | 307.1 | 1.34% | 840 | 366 | mixed 301 |
| 14 | `round_kernel` | 303.6 | 1.33% | 840 | 361 | mixed 298 |
| 15 | `clamp_func_kernel_rank_1` | 302.5 | 1.32% | 2,085 | 146 | mixed 297 |
| 16 | `_copy_kernel_kernel_rank_3` | 274.6 | 1.20% | 14,844 | 18.5 | mixed 230 / decode 36 |
| 17 | `_silu_and_mul_kernel_kernel_rank_2` | 236.6 | 1.03% | 1,680 | 141 | mixed 216 |
| 18 | `mcclKernel_Reduce_RING_SIMPLE_Sum_mccl_bfloat16` | 227.9 | 1.00% | 336 | 678 | mixed 228 |
| 19 | `mcclKernel_AllGather_RING_SIMPLE_Sum_int8_t` | 216.2 | 0.95% | 708 | 305 | mixed 206 |
| 20 | `zero_persistent_kernel` | 192.6 | 0.84% | 2,085 | 92 | mixed 180 |
| 21 | `mcclKernel_ReduceScatter_FC8_LL_Sum_mccl_bfloat16` | 174.0 | 0.76% | 1,260 | 138 | decode 174 |
| 22 | `maca_tile::fp8_paged_mqa_logits...`（DSA decode logits） | 167.0 | 0.73% | 1,755 | 95 | decode 134 |
| 23 | `abs_func_kernel_rank_1` | 150.0 | 0.66% | 840 | 179 | mixed 147 |
| 24 | `_qwen_moe_sum_kernel` | 139.2 | 0.61% | 1,680 | 83 | mixed 132 |
| 25 | `mcclKernel_Reduce_RING_LL_Sum_mccl_bfloat16` | 134.9 | 0.59% | 672 | 201 | decode 107 |
| 26 | `sparse_mla_hq32_score/value/softmax` | 192.5 | 0.84% | 4,185 | 64/62/16 | decode 192 |

通信类 mccl kernel 合计约 4.17 s，占 18.3%。decode 阶段通信约 1.62 s，占 decode kernel 时间 4.21 s 的 38.5%。

## 分阶段热点

### mixed（16 次 4096-token chunked prefill + decode 重叠；18,068 ms，79.1%）

| kernel family | ms | 占 mixed | 说明 |
|---|---:|---:|---|
| scaled_mm W8A8 GEMM | 5,808.1 | 32.15% | 4096-token 的 Q/KV/O/FFN GEMM |
| DSA indexer logits（两个变体合计） | 2,774.0 | 15.35% | 4096 query × 4.5k KV cache |
| fused_moe（routed experts） | 1,807.3 | 10.00% | 4096 token × top8 / EP8 |
| ReduceScatter FC8 | 1,331.4 | 7.37% | EP/TP BF16 |
| sparse MLA fwd | 1,124.8 | 6.23% | Q 4096×32×192，topk 2048 |
| bmm | 577.1 | 3.19% | 32 heads，4096 token |
| ReduceScatter RING SIMPLE | 552.8 | 3.06% | |
| 主机侧 copy/stack/div/round/clamp | ~1,600 | ~8.8% | 对应 MoE 量化/route 准备 |
| 其他通信（Reduce/AllGather/Broadcast int8） | ~690 | ~3.8% | |

### decode（2,284 次 engine step；4,210 ms，18.4%）

| kernel family | ms | 占 decode | 说明 |
|---|---:|---:|---|
| scaled_mm W8A8 GEMM | 1,084.0 | 25.75% | 32 token/engine-step |
| ReduceScatter FC4_LL | 758.0 | 18.00% | TP4 BF16 |
| fused_moe | 580.2 | 13.78% | 32 token，top8/EP8 |
| Broadcast RING int8 | 380.4 | 9.04% | |
| ReduceScatter FC8_LL | 174.0 | 4.13% | |
| sparse MLA HQ32（score+value+softmax） | 192.5 | 4.57% | 32 token，topk 2048 |
| fp8_paged_mqa_logits（indexer decode） | 133.9 | 3.18% | |
| Reduce_RING_LL / AllGather int8 / AllReduce FC4 | ~307 | ~7.3% | |
| bmm + copy + quant + metadata | ~270 | ~6.4% | |

decode 的 GPU kernel 合计约 1.84 ms/step（32 token），annotation 间隔 p50 1.33 ms、p90 2.31 ms。它与客户端 median ITL 93 ms 的差距说明：**decode 本身不是设备 kernel 瓶颈；长时间等待来自 prefill chunk 插入、请求调度/排队和主机侧间隙**，不能把 ITL 直接归因到某个 decode kernel。

### prefill（3 次 1024/2048-token 小批；572 ms，2.5%）

scaled_mm 225.8 ms（39.5%）、fused_moe 81.2 ms（14.2%）、Broadcast int8 51.3 ms（9.0%）、sparse MLA 38.4 ms（6.7%）、indexer logits 31.8 ms（5.6%）。该阶段样本很小，只说明首批/小批形状，不与 mixed 的 4096-token 结果混算。

## 热点算子对应 shape

shape 来源：推理 trace 中非图段的 CPU op `Input Dims`（prefill/mixed 与 graph break）以及 `capture_traces` 的 CPU op 记录（decode bucket 32）。TP4/DP2 下每个 DP engine 承载 32 个并发请求，因此 decode 的 per-rank token 数为 32；prefill chunk 为 4096 token。

### Prefill / mixed（M = 4096 token）

| 算子 | 观测/推断 shape | dtype | 证据 |
|---|---|---|---|
| Q-A + KV-A 融合 W8A8 GEMM | `[4096,4096] × [2112,4096] → [4096,2112]` | INT8 × INT8 → BF16 | `scaled_mm` grid 544 = ceil(4096/256)×ceil(2176/64) |
| Q-B W8A8 GEMM | `[4096,1536] × [6144,1536] → [4096,6144]` | INT8 → BF16 | grid 1536 = 16×96 |
| O-proj W8A8 GEMM | `[4096,4096] × [4096,4096] → [4096,4096]` | INT8 → BF16 | grid 1024 = 16×64 |
| KV-B / indexer wq_b | `[4096,1536] × [8192,1536] → [4096,8192]` | INT8 → BF16 | 直接观测 CPU op |
| dense FFN gate/up（层 0–2） | `[4096,4096] × [9216,4096] → [4096,9216]` | INT8 → BF16 | 直接观测（3 层） |
| shared expert | `[1024,4096] ×3`，另有 `[797,4096]`、`[8,4096]` 变体 | BF16 | 4096/TP4 = 1024 |
| routed MoE | M≈4096 行，K=4096，N=2048，local experts=32，topk=8 | INT8/BF16 | kernel p50 2.15 ms |
| DSA indexer | Q `[4096,64,128]` FP8；K cache `[4525,64,132]` uint8（128 FP8 + 1 FP32 scale）；scores/topk `[4096,4096]`，topk=2048 | FP8/uint8 | 直接观测 |
| sparse MLA | Q `[4096,32,192]`；KV `[4096,512]`；block table `[4096,1,64]`；indices `[4096,2048]` | BF16 | 直接观测 |
| MLA bmm（QK / PV） | `[32,4096,128] × [32,128,512]` 与 `[32,4096,512] × [32,512,128]` | BF16 | 直接观测 |
| TP allreduce | `[4096,4096]` | BF16 | `c10d::allreduce_` |

### Decode（M = 32 token / engine-step，DP2 每 engine 32 并发）

| 算子 | 观测/推断 shape | dtype | 证据 |
|---|---|---|---|
| Q-A + KV-A 融合 W8A8 GEMM | `[32,4096] × [2112,4096] → [32,2112]` | INT8 → BF16 | grid 33；p50 102 µs |
| Q-B W8A8 GEMM | `[32,1536] × [6144,1536] → [32,6144]` | INT8 → BF16 | grid 96；p50 69 µs |
| O-proj W8A8 GEMM | `[32,4096] × [4096,4096] → [32,4096]` | INT8 → BF16 | grid 64；p50 164 µs |
| KV-B / indexer wq_b | `[32,1536] × [8192,1536] → [32,8192]` | INT8 → BF16 | 直接观测 |
| shared expert | `[8,4096] ×3` | BF16 | 32/TP4 = 8 |
| routed MoE | M=32，K=4096，N=2048，local experts=32，topk=8 | INT8/BF16 | p50 199 µs |
| DSA indexer | Q `[32,4096]`；cache `[4525,64,132]`；q `[32,64,128]`；topk `[32,4096]` | BF16/FP8/uint8 | 直接观测 |
| sparse MLA HQ32 | Q `[32,32,192]`；KV `[32,512]`；block `[32,1,64]`；indices `[32,4096]` | BF16 | score p50 64 µs / value 62 µs |
| MLA bmm | `[32,32,128] × [32,128,512]` 与反向 | BF16 | 直接观测 |
| TP allreduce | `[32,4096]` | BF16 | `c10d::allreduce_` |
| EP/TP ReduceScatter / Broadcast | 主要 BF16 `[32,4096]` 量级；int8 broadcast 为压缩通信 | BF16/INT8 | 由 collective family 与配置推断 |

## 主机侧热点（decode 的主要“隐藏成本”）

profiler 的 Self CPU 前列（同一 rank0 trace）：

| CPU op | Self CPU ms | 次数 | CPU total ms |
|---|---:|---:|---:|
| `aten::copy_` | 906.1 | 10,418 | 2,820 |
| `vllm::moe_forward_shared` | 885.0 | 420 | 5,058 |
| `aten::_to_copy` | 598.0 | 6,268 | 1,087 |
| `vllm::fl_metax_v32_sparse_attn_indexer` | 291.8 | 450 | 1,574 |
| `aten::clamp` | 307.4 | 2,085 | 489 |
| `aten::div` | 273.2 | 1,680 | 436 |
| `vllm::unified_mla_attention_with_output` | 214.4 | 450 | 1,777 |
| `aten::abs` | 143.1 | 840 | 236 |
| `aten::stack` | 100.5 | 900 | 433 |
| `aten::round` | 79.6 | 840 | 149 |
| `aten::zero_` | 40.5 | 865 | 170 |

这些 copy/量化/route 准备操作与 MoE 的 W8A8 动态量化、AgRs 对齐和 MLA workspace 相关，是 decode 图外 CPU 开销和 graph break 的主要候选。

## 结论与候选排序

1. **Prefill/mixed 是 GPU 时间主体（79%）**：W8A8 GEMM 32%、DSA indexer logits 15%、MoE 10%、sparse MLA 6%、通信约 15%。优化 TTFT 应优先看 4096-token chunk 的 indexer logits 和 GEMM，而不是 decode kernel。
2. **Decode kernel 本身很快（~1.3–1.8 ms/step）**，但客户端 ITL 中位数 93 ms；差距来自 prefill chunk 插入、调度/排队和主机侧 copy/量化。下一步应做纯 decode 场景或 scheduler/gap 诊断，不能把 ITL 归因给 HQ32 或单个 kernel。
3. **通信合计约 18%（decode 38%）**：ReduceScatter FC8/FC4、Broadcast int8、AllGather int8 是 TP4/EP8 的主要 collective。优先检查 EP AgRs 与计算的 overlap、以及 DP1 多出的 out-of-iteration int8 broadcast 是否可消除。
4. **HQ32 sparse MLA 已不再是主要 decode 热点**（score+value 约 4.6%）；prefill 的 sparse MLA 仍占 6.2%，但小于 indexer logits。
5. **CPU/主机侧**：`copy_`、`_to_copy`、`moe_forward_shared`、`clamp/div/abs/round/stack` 合计可观，且 decode 存在 CPU op（graph break）证据；这是 framework 层（graph 覆盖、MoE 量化/route 准备、workspace copy）最值得先做的最小实验。

## 决定、风险与回退

- 本轮只完成归因，未修改产品代码、未启动优化实验，无回退对象。
- profiler-on 数字与无 profiler 性能不可混比；warmup 与 measured 两轮都保留。
- trace 只覆盖 dp0/dp1 rank0 的 torch 时间线；通信耗时是 kernel 累计，不是关键路径时间，不能直接相加当收益上限。
- shape 归因中，Q/KV/O GEMM 的部分变体由 `scaled_mm` 的 grid 与模型/TP 配置推断，已在表中标注；未直接观测的变体保持“推断”。
- DP1 存在约 1.25 s annotation 外 int8 broadcast 与 547 ms decode AllReduce FC8，和 DP0 不完全对称；是否属于正常 EP/DP 同步需在下一步 rank 对比中确认。

## 外部证据

运行根：
`/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-noprefix-prof-20261120-01`

| 证据 | 路径 | SHA-256 |
|---|---|---|
| dp0 rank0 trace | `traces/dp0_pp0_tp0_dcp0_ep0_rank0.1795170744184316439.pt.trace.json.gz` | `13806b9c067477f175f498b90ff54ac7a448f6682b06976be743f45cc2c50887` |
| 分阶段 kernel 汇总 | `analysis/tp4-dp0-rank0.txt` | `c4c1391c62c1808d2bcb6bc053171d709e0d6df1178f38268cfb88f7982b775d` |
| 分阶段 CPU op shape | `analysis/tp4-dp0-phase-ops2.txt` | `e8d2866d32408b004e25ec25df5e731c2f30a7438e0cd3ad67dce1446692891a` |
| decode bucket 32 shape | `analysis/cap-32-full-keys.txt` | `18360b74923bb898f87484f5c834385398ebe49fc79e8f8b4ddad1c3390fd602` |
| DP1 rank0 family 汇总 | `analysis/tp4-dp1-rank0-family.txt` | `8e12bafa35251a5c8eafd7134a0ae336ab1602a9158895244d84a27b8a3027aa` |
| 采集 manifest | `capture/manifest.json` | `b9e0c3254f13aa67ed20b0c38e13d48bd8b9ffde48419ef360ab4b446de4390e` |
| diagnostic.json | `profile-results/Xing4.1-Preview-opt/diagnostic-46a24dec80dc45cb956d9d8b6ee55649/diagnostic.json` | 见 manifest |
| 原始 trace 目录 | `traces/`（8 个 rank trace + capture_traces） | `capture/trace-sha256.txt` |

TP8 轮次（误采样，保留不用）：
`/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp8-noprefix-prof-20261120-01`
