# op-102 DSA indexer prefill microbench 方案

- 状态：proposed
- 分类：operator/improve
- 场景：4K1K C64，indexer prefill
- 当前热点：mqa_logits 21.72 s / 29.4%，p50 15.57 ms/call

## 目标

在 rows=4096 的 prefill chunk 上，找到一个在真实 kv_start/kv_end 分布下比当前 `backend='maca_c'` 快 >=10% 的 indexer logits 实现；否则明确拒绝，不进入整模 A/B。

## 生产调用矩阵

- rows：4096（每 chunk 一个），另测 512/1024/2048 观察 scaling
- kv 范围：真实 4K1K chunk 的 kv_start/kv_end 覆盖约 2048/4096/8192；至少测 kv_len=4096 与 8192
- H=64，D=128，topk=2048，FP8 q/kv
- q [M,64,128] FP8；kv [N,128] FP8；kv_scales [N] f32；weights [M,64] f32；cu_seq_len_k_start/end int32 [M]
- 输出 logits [M,N] f32，随后 top_k_per_row_prefill

## 候选

A 基线：deep_gemm.fp8_mqa_logits(..., backend='maca_c', clean_logits=False)

B tilelang 默认：backend='tilelang'（现 heuristic：H64 时 block_q=1、block_n=64、threads=256、preload_q=True）

C tilelang 手动变体：直接调用 tilelang_non_paged 的 _fp8_mqa_logits_q1_kernel，扫：
- block_n 64/128/256
- threads 256/512
- num_stages 1/2
- preload_q True/False
- block_q 1/2/4（H64 默认禁用 >1，但强制测一次）

D triton：backend='triton'，并开 TRITON_AUTOTUNE=1；另手动扫 triton_non_paged 的 BLOCK_M 64/128、BLOCK_N 64/128/256、BLOCK_K 128、warps 8、stages 2/3

E maca_c 行拆分：M=4096 拆成 2x2048 / 4x1024 多次调用，比较总耗时与单次 4096；用于判断 occupancy/launch 影响

F 预处理/布局：kv_scales 直接 [N] f32 vs rank2/packed；weights BF16 提前转 f32；输出 buffer 预分配；clean_logits False vs True

G 只测 top_k_per_row_prefill（tle 融合 kernel）单独耗时，确认 fusion 上限（profile 里仅 0.55 s，预计不是主收益）

## 计时与正确性

- 每个配置 5 warmup + 20 次 CUDA event，报 median/p10/p90，重复 3 个进程
- 同一输入对比 A 的 logits：max_abs、mean_abs、相对误差；top-k 结果集合逐行对比
- 覆盖 kv_start!=0、不同 kv_len、-1/越界 index、topk_length 变长
- 图兼容：确认候选可在 torch.cuda.graph capture 中 replay，无 host 同步/动态分配

## 判定

- 至少一个候选在 rows=4096、kv_len=4096/8192 上比 A 快 >=10%，且 top-k 集合一致 -> 进入 plugin sparse_indexer.py 单点集成，做 4K1K C64 N128 no-profiler A/B/A。
- 全部候选 <10% 或正确性失败 -> op-102 rejected_no_win，回到 op-103 EP 通信/MoE overlap。

## 已知基线（op-004 单 shape 参考，非本轮生产矩阵）

| backend | rows=4096, kv=4525 |
|---|---:|
| maca_c | 6.23 ms |
| tilelang 默认 | 7.30 ms |
| triton 默认 | 8.62 ms |

因此本轮重点不是“换 backend”，而是 tilelang 手动 tile、行拆分和预处理布局；默认 backend 已经较慢。

## Microbench 结果（2026-11-23）

单卡 BF16/FP8，M=4096，H=64，D=128，full kv range，5 warmup + 15/20 次：

| N | 配置 | 延迟 µs | 相对 maca_c |
|---:|---|---:|---:|
| 4096 | **triton_default** | **7,784.6** | **1.31× 更快** |
| 4096 | tilelang bq4 | 9,884.2 | 1.03× 更快 |
| 4096 | maca_c | 10,183.4 | 1.00 |
| 4096 | tilelang bn256 | 12,380.9 | 0.82 |
| 4096 | tilelang 其他 | 14,034–14,639 | 0.70–0.73 |
| 8192 | **triton_default** | **15,314.1** | **1.30× 更快** |
| 8192 | tilelang bq4 | 19,772.6 | 1.01× 更快 |
| 8192 | maca_c | 19,948.4 | 1.00 |
| 8192 | tilelang bq2 | 23,988.8 | 0.83 |
| 8192 | tilelang bn256 | 25,140.2 | 0.79 |
| 8192 | tilelang 其他 | 28,073–29,464 | 0.68–0.71 |

varlen（starts 0..N/2，ends 在 N/2..N）复核：

- N=4096：maca 10,179 µs vs triton 7,782 µs，**1.31×**
- N=8192：maca 19,926 µs vs triton 15,317 µs，**1.30×**

full-range 输出对比：triton vs maca max_abs 约 1.5e-4；varlen 下 clean_logits=False 会在合法区间外留下未初始化值，直接全量 diff 会到数百，属于预期，不是有效区间数值错误。

## Microbench 结论

- **triton_default 是唯一稳定超过 10% 门槛的候选**：两个 kv_len 都是约 1.30×，且 full-range 数值差在 1.5e-4 量级。
- tilelang 手动 tile 最好的是 block_q=4、block_n=128、threads=512，只比 maca 快 1–3%，不达 10% 门槛；其他 tile 更慢。
- maca 行拆分更慢（split2/split4 约 10.5/11.0 ms N=4096），不采用。
- 下一步：把 sparse_indexer.py 的 prefill indexer logits 从 backend=maca_c 改为 backend=triton，decode 的 fp8_paged_mqa_logits 保持 maca_c；做 4K1K C64 N128 no-profiler A/B/A，并核验 top-k 集合一致与 trace 中 mqa_logits 时间下降。


## 集成与整模 A/B/A（2026-11-23）

### 补丁

- 文件：`/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/impl/attention/sparse_indexer.py`
- 只把 prefill 分支的 `deep_gemm.fp8_mqa_logits(..., backend="maca_c")` 改为 `backend="triton"`；decode 分支 `fp8_paged_mqa_logits(..., backend="maca_c")` 保持不变
- 原始 SHA：`c98435ddc3b049c944c25bbf627bbdaabd776ba451e11e42293ff4c6880740a6`
- candidate SHA：`a7f013a0f9b174ba1e9b98e75759a4a2e4a58a9a3103ebcb478d37766b200457`
- 备份：`analysis/sparse_indexer.py.orig` / `analysis/sparse_indexer.py.triton`
- 已验证模块实际加载路径就是该文件；candidate 服务日志出现 `Triton kernel JIT compilation during inference: fp8_mqa_logits_kernel`，说明 triton 路径确实被执行

### 生产 shape microbench（补充）

M ∈ {256,512,1024,2048,4096}，N=4525，H=64，D=128：

| M | maca_c µs | triton µs | 加速 |
|---:|---:|---:|---:|
| 256 | 888.8 | 632.5 | 1.41× |
| 512 | 1,699.7 | 1,202.5 | 1.41× |
| 1024 | 3,200.2 | 2,157.2 | 1.48× |
| 2048 | 6,002.2 | 4,268.2 | 1.41× |
| 4096 | 11,647.7 | 8,609.2 | 1.35× |

即 kernel 级收益在所有生产 shape 都成立（1.35–1.48×）。

### 整模 A/B/A（4K1K，C128，D1024，no-profiler，TP4×DP2×EP8）

第一轮（runs=2，warmup=1）：

| 角色 | throughput tok/s | TTFT ms | TPOT ms | ITL ms |
|---|---:|---:|---:|---:|
| baseline（orig） | 426.79 | 13,853.9 | 127.90 | 67.69 |
| candidate（triton） | 361.06 | 45,991.3 | 125.81 | 67.44 |
| revert（orig） | 422.03 | 16,903.3 | 136.46 | 67.81 |

candidate 的 measured 轮被首次 triton JIT/autotune 污染（日志在 16:41 出现 `fp8_mqa_logits_kernel` JIT 警告与 69 s 的 `mul_scalar_kernel` autotune），该轮无效。

第二轮（runs=3，warmup=2，保证 JIT 在 measured 前完成）：

| 角色 | throughput tok/s | TTFT ms | TPOT ms | ITL ms |
|---|---:|---:|---:|---:|
| candidate（triton） | 428.22 | 18,429.7 | 132.68 | 68.21 |
| baseline（orig） | 428.52 | 17,589.7 | 133.41 | 68.23 |

第二轮同样条件下 candidate 与 baseline 差异在噪声内：throughput **-0.07%**，TTFT +4.8%，TPOT -0.55%，ITL -0.03%。

### 结论

- kernel 级：triton 稳定快 1.35–1.48×，收益真实。
- 整模级：4K1K、C128、D1024 下 **没有可测收益**，A/B/A 全部落在 422–429 tok/s 的噪声带内。
- 原因判断：该 bench 的 C128 + D1024 使 decode 占比升高，prefill indexer 在总墙钟时间里的份额远小于 profile-001（C64 的 29.4%），indexer 的 30% kernel 收益被稀释到 1% 以内。
- 因此 op-102 记为 **kernel_win_model_neutral**：不保留到默认配置；若要兑现，应在 prefill 占比更高的场景（更短 decode、更长 prompt 或更低并发）或只对 prefill 阶段生效的配置下再验。
- 已恢复原文件，SHA 与原始一致；服务已停，八卡回到 859 MiB。


## 复验：prefill 占比更高的场景（P4096 / D64 / C64 / N64）

在该场景下 prefill 占绝对主导（TTFT ≈ 44–50 s，输出仅 64 token），若 indexer 真在关键路径上，triton 的 1.35× 应能体现。

| 角色 | throughput tok/s | TTFT ms | TPOT ms |
|---|---:|---:|---:|
| baseline（orig） | 43.13 | 44,125.3 | 794.90 |
| candidate（triton） | 42.32 | 46,256.7 | 790.03 |
| revert（orig） | 41.37 | 49,661.2 | 771.07 |

结论：candidate 落在 baseline 与 revert 之间，且 revert 本身比 baseline 慢 4%，说明该场景单轮波动大；triton 相对 baseline -1.9%、相对 revert +2.3%，**仍在漂移噪声内，无可测收益**。

两次独立 A/B/A（C128/D1024 与 P4096/D64/C64）都未兑现 kernel 级 1.35×，因此 op-102 判定为 model-level null。

可能原因（按证据强度排序）：

1. indexer kernel 的 GPU 时间与其它工作重叠或不在关键路径；profile-001 的 29.4% 是 kernel 时间占比，不等于墙钟占比。
2. 生产 chunk 里 `cp_gather_indexer_k_quant_cache`、`top_k_per_row_prefill` 与 logits 之外的开销一起构成 indexer 段，单独换 logits kernel 只影响其中一部分。
3. 需要一次 candidate 的 trace 才能确认 `mqa_logits_q_shared` 是否真的消失、以及其时间是否下降；本轮未做该 trace，属于未闭环项。

结论：不保留 op-102 到默认配置；若要闭环，下一次应直接对 candidate 抓一次 trace，对比 `mqa_logits` kernel 名与时间。


## Trace 闭环：candidate 是否真的换了 kernel、时间是否真的降了

同场景（P4096 / D1024 / C64 / N64）重新抓了 candidate（triton prefill indexer）的 torch trace，与 profile-001 的 baseline trace 同 rank0 对比。

### kernel 确实换了

- baseline：`void maca_tile::kernels::mqa_logits_q_shared_b_swapped4...`，1395 + 45 + 45 = 1485 次，合计 **22.16 s**
- candidate：`fp8_mqa_logits_kernel`，**1485 次，合计 20.92 s**
- 调用次数完全一致，说明替换生效且未改变调度次数。

### 时间只降 5.6%，不是 microbench 的 35%

| | baseline | candidate | 变化 |
|---|---:|---:|---:|
| indexer logits kernel | 22.16 s | 20.92 s | **-5.6%** |
| indexer 占比（kernel 时间） | 30.0% | 20.6% | — |
| 全部 kernel | 73.81 s | 101.69 s | +37.8% |

microbench（连续 KV、N=4525）里 triton 快 1.35×；进入生产路径后只剩 **1.06×**。原因：生产用的是 `cp_gather_indexer_k_quant_cache` 之后的 `chunk_values/chunk_scales`（变长、非微 bench 的连续布局），以及 `q[start:end]`/`weights[start:end]` 切片；triton 在该布局下的优势基本消失。

### 这一轮 trace 里通信反而更慢（重要）

| kernel | baseline | candidate | 调用次数 |
|---|---:|---:|---:|
| AllGather RING int8 | 3.18 ms/call，8.49 s | 6.11 ms/call，16.31 s | 2672（相同） |
| ReduceScatter RING bf16 | 0.27 ms/call，0.36 s | 9.47 ms/call，12.73 s | 1344（相同） |
| AllReduce RING bf16 | 无 | 37.0 ms/call，8.29 s | 224 |
| sparse_attn prefill | 12.37 s | 12.37 s | 相同 |
| fused_moe | 7.58 s | 7.56 s | 相同 |

计算 kernel（sparse MLA、MoE）完全一致，只有通信 kernel 显著变慢，说明这两次 trace 的通信批组成/环境不同，不能把 101.7 s 全部归因于 triton；但可以确定的是：**indexer 自身只省 5.6%，远不足以抵消任何通信波动**。

### 结论

- op-102 的 kernel 替换确认生效，但生产布局下收益从 1.35× 衰减到 1.06×，整模不可测。
- 该方向可以关闭：microbench 的连续 KV 形状不能代表生产的 gathered 变长 KV。
- 后续如果还要动 indexer，应直接在 `cp_gather` 之后的生产布局上做 microbench，而不是用合成连续张量。

### 证据

- candidate trace：`traces-triton/dp0_pp0_tp0_dcp0_ep0_rank0.1795438359276368839.pt.trace.json.gz`
- candidate 分析：`analysis/dp0-triton.txt`
- baseline trace：`traces/dp0_pp0_tp0_dcp0_ep0_rank0.1795414165581133647.pt.trace.json.gz`
- baseline 分析：`analysis/dp0.txt`
- profiler 表：两边 `*.profiler_out.txt`

## 外部证据

/public-flash/jinghao/xing4.1-preview/09-profiling-mx119/xing41-mx119-tp4-dp2-4k1k-prof-20261123-01/
- analysis/dp0.txt（indexer p50 15.57 ms）
- profile-001.md
- deep_gemm/kernels/mqa/fp8/{maca_c_backend,tilelang_non_paged,triton_non_paged}.py