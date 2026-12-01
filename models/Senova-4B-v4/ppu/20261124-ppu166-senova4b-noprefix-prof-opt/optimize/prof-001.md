# prof-001 — Senova-4B-v4 / PPU-166 / 非 prefix cache profiling（第 1 轮）

状态：`diagnostic_completed`（仅归因，不作性能/精度验收）。日期：2026-11-24。
远端记录：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/07-opt-20261124-noprefix-prof-opt/

## 1. 契约

| 项 | 值 |
|---|---|
| experiment-id | `prof-001` |
| 模式 | capture + analyze（torch profiler trace + eager shape 归因） |
| 服务 | 独立优化容器 `senova-4b-v4-opt-20261124` / PPU11 / port 18201 / graph `FULL_AND_PIECEWISE` / `--no-enable-prefix-caching` / TP1 / BF16 / mml 262144（诊断实例 16384） |
| shape 归因 | PPU9 / port 18202 / `--enforce-eager`（仅诊断，非服务执行方式） |
| 采集 workload | decode 侧重 `1024,64,64,64`；prefill 侧重 `8192,8,8,8`；mixed `1024,1024,64,32` |
| profiler | `--profiler-config {"profiler":"torch","torch_profiler_record_shapes":true,"torch_profiler_use_gzip":true,"torch_profiler_with_stack":false,"ignore_frontend":true,"detailed_trace_annotation":true}` + `/start_profile` / `/stop_profile` |
| 客户端 | 容器内 `vllm bench serve`，random dataset，ignore-eos；每 workload 1 预热 + 1 profiled |
| 停止条件 | profiled 轮完成且 trace 非空、可解析；profiler-on 时间不作性能结论 |

## 2. 端到端基线（无 profiler，同 workload，rounds 2-4 均值）

| case | req/s | out tok/s | mean TTFT | p99 TTFT | mean TPOT | p99 TPOT |
|---|---:|---:|---:|---:|---:|---:|
| 1024,1024,64,128 | 3.136 | 3211.7 | 2598.8 ms | 4694.7 ms | 17.39 ms | 19.05 ms |

## 3. Decode 热点（batch 64，63 steps，GPU 14.14 ms/step；wall TPOT 17.39 ms）

| kernel | ms/step | 占比 | 次/step | shape |
|---|---:|---:|---:|---|
| mm_kernel_ppu | 7.03 | 49.7% | ~125 | MLP gate_up [64,2560]x[18432,2560]；down [64,9216]x[2560,9216]；GDN in_proj [64,2560]x[12288,2560]；GDN out_proj [64,4096]x[2560,4096]；attn qkv [64,2560]x[10240,2560]；o_proj [64,4096]x[2560,4096] |
| fused_recurrent_gated_delta_rule_packed_decode_kernel | 2.73 | 19.3% | 24 | q/k [64,16,128]，v [64,32,128]，state [64,32,128,128]，g/beta [64,32]，bf16 |
| flash attn cutlass sm80 fwd+combine | 2.20 | 15.5% | 8 层 | Q [64,16,256]，KV pages [1333,528,4,256]，kv_len≈1-2k |
| linear_kernel（lm_head/tied embedding） | 1.07 | 7.5% | 1 | [64,2560]x[248320,2560] |
| _causal_conv1d_update_kernel | 0.175 | 1.2% | 24 | conv window 4 |
| mm_narrow_n / mm_multi_row_gemv | 0.13 | 0.9% | ~22 | 小 N 投影 |
| _gumbel_sample_kernel | 0.108 | 0.8% | 1 | 采样 |
| rms_norm 等 triton fused | ~0.25 | 1.8% | 72+ | [64,2560] |

另有约 3.25 ms/step 的 CPU/驱动空隙（wall 17.39 − GPU 14.14）；decode 阶段 CPU self time
约 8.7 ms/step（部分与 GPU 重叠），aten::copy_/index/fill/to 占约 60%。

## 4. Prefill 热点（8192-token chunk，557 ms/chunk）

| kernel 组 | ms/chunk | 占比 | shape |
|---|---:|---:|---|
| mm_kernel_ppu | 405 | 73% | M=8192 GEMM（同上各投影） |
| GDN chunk prefill（chunk_gated_delta_rule_fwd_h / recompute_w_u / chunk_fwd_o / merge_inverse / scaled_dot_kkt / causal_conv1d_fwd / fused_post_conv） | ≈61 | 11% | q/k [1,S,16,128]，v [1,S,32,128]，state [N,32,128,128]，chunk=64 |
| flash attn prefill（cutlass sm80） | ≈47 | 8% | Q [8192,16,256]，KV pages [1333,528,4,256] |

prefill 吞吐 ≈14.7k tok/s。

## 5. 归因结论

1. Decode 是主耗时（C64 下 1024 步 ≈17.4 ms/step，占 E2E 约 80%），且为访存主导：
   每 step 权重 8.4 GB + KV ≈4.3 GB + GDN 状态 ≈3.2 GB，合计 ≈16 GB；实测 copy 带宽
   1.89 TB/s → 下界 ≈8.4 ms/step，实测 14.1 ms（≈60% 效率）。
2. M=64 GEMM 微基准 1.13-1.29 TB/s（F.linear，bf16；fp16/inductor 无改善），是 decode 最大的
   可优化面（≈7 ms/step）；attention 已接近带宽 roof，GDN decode 约 62% roof，lm_head 接近 roof。
3. Prefill 侧 GEMM 已较高效；收益主要来自 ATen 侧 FlagGems 替换的开销（见 c1）。
4. MTP speculative decoding 不可行：权重中 0 个 mtp 张量。
5. 下一步候选：M=64 GEMM split-K/stream-K 特化；GDN decode kernel 提高带宽利用率；
   decode 主机侧 copy/index 开销压缩。

## 6. 限制

- profiler-on 时间仅用于归因；图内 kernel 无 CPU op 形状，shape 来自 eager 实例同批 shape。
- 诊断实例 mml=16384 只影响 KV 容量，不影响 1k/1k workload 的 kernel 形状。
- 宿主存在其它租户负载，无隔离对照。
