# op-006：采样尾部融合（exponential_/div_/argmax 三趟 → 分块融合）

experiment-id: 20261125-op006-sampling-tail；归属 operator/improve（候选）+ framework（接线）；日期 2026-11-25。
远端证据：analysis/op-006/。
**结论：Phase A 判定 no-go —— 采样尾部在当前栈已经是分块融合 kernel，实测 0.227 ms/step ≈ TPOT 的 0.15%，
低于 0.3 ms/step 门限；未接生产开关，插件改动已回退，服务恢复生产默认（health=200、graph 11/11）。**

## 1. 静态：当前实际采样链（回答"到底走哪条"）

生产服务（18080）关键 env（/proc/<pid>/environ 实测）：`VLLM_USE_V2_MODEL_RUNNER=1`、
`VLLM_FL_USE_FLAGGEMS_VLLM=1`、QSA native 一组、`VLLM_FL_QSA_SPLITK_PREFILL_BN=16/WARPS=2`；
cmdline：TP8 / max-model-len 65536 / max-num-seqs 64 / MBT 8192 / KV 10 GiB / no-prefix-caching / FULL_DECODE_ONLY。

| 层 | 位置（vLLM 0.32，只读） | 说明 |
|---|---|---|
| V2 runner 采样入口 | `vllm/v1/worker/gpu/sample/sampler.py:236-356` | apply_sampling_params（温度/penalty/top-k/top-p）→ _sample_random |
| 是否有 fused sampler | `sampler.py:344-356` | use_fused_sampler 只在 flashinfer / XPU 可用时成立；MetaX 两者都不可用 → 落到 gumbel_sample() |
| 实际抽样 kernel | `vllm/v1/worker/gpu/sample/gumbel.py:274-390` | _gumbel_sample_kernel：每块 murmur3 噪声 → logits+gumbel → 块内 max(return_indices) → 块间 .argmax 归并 |
| top-k/top-p | `vllm/v1/sample/ops/topk_topp_triton.py:1613` apply_top_k_top_p_triton | top-k=20 + top-p=0.95 的 mask，mask 值 float("-inf") |
| refdoc 描述的三趟 | `vllm/v1/sample/ops/topk_topp_sampler.py:546-577`（sample_with_exponential_noise / random_sample） | **本栈 decode 不经过**：属 TopKTopPSampler（非 V2 runner）路径 |

回答：**(b) —— gumbel kernel，而且它本身就是"分块 + 局部 argmax + 归并"的融合实现**。
`q.exponential_() → probs.div_(q) → argmax` 三趟在本栈不存在（静态确认 + 20261120 decode trace 里
只有 `_gumbel_sample_kernel`、没有 exponential/div 相关 kernel）。因此 refdoc §2.3 的
`ratio_argmax(probs, noise)` 改造**在本栈没有落点**：目标优化已经由上游 vLLM 0.32 完成。

## 2. 分段计时（先量再做）

### 2.1 生产 shape 的直接计时（权威口径）

脚本 `kernel/mb1.py`（上游函数原样调用）、`kernel/mb2.py`（候选对比），原始输出 `kernel/mb_results.txt`。
口径：MetaX C550；V=248320（真实词表）；apply_temperature=False（温度已在 apply_sampling_params 原地施加）；
temperature=1.0 / top_p=0.95 / top_k=20 生效后的 masked logits；median of 20 次 CUDA-event 计时。

| decode batch | 上游 gumbel_sample（= 采样尾段全部 GPU 时间） |
|---|---|
| B=2 | 0.097 ms |
| B=8（S3 c8） | 0.093 ms |
| B=64（1K c64 文档口径） | **0.227 ms** |

占 op-005 正式口径 TPOT mean 156.9 ms 的 **0.145%**。块间归并 `.argmax` 另计 ~0.003 ms/step（旧 trace 实测）。
即 `noise+div+argmax`（本栈等价段）≈ **0.23 ms/step < 0.3 ms/step 门限 → no-go**。

### 2.2 服务内 profiler：尝试过，但该口径不可用（如实记录）

- 第一次：用 `VLLM_TORCH_PROFILER_DIR` env 启动，`POST /start_profile` 返回 **404** —— 该 env 在本版本不再自动挂载
  profiler 路由（`vllm/entrypoints/serve/profile/api_router.py:attach_router` 要求 `profiler_config.profiler != None`）。
- 第二次：用 `--profiler-config '{"profiler":"torch","torch_profiler_dir":...}'` 启动，`start_profile=200`，
  c64/1K n=64 窗口正常跑完（bench 中位 ITL 154.42 ms），但 `stop_profile` 返回 **500**（`Call to profile method failed: cancelled`）
  并把 API server 一起带走（health 503），最终只落盘 async_llm 的 CPU trace，worker 侧 kernel trace 未写出。
- 因此放弃服务内分段，改用两条独立证据互相校验：
  1) **profiler 会显著放大该 kernel 的计时**（同一 build、同一 shape 实测）：CUDA-event 0.093 ms ↔ torch.profiler 报文
     **0.260 ms**（B=8，2.8×）；B=64：0.228 ms ↔ 1.692 ms（7.4×）。见 `kernel/mb3.py` 输出。
     所以 20261120 那份 decode trace 里 `_gumbel_sample_kernel` 457–490 µs/step 是**被打点放大**的值，
     且来自旧 profiling 容器（TP4/EP4、20261120 镜像），不能当作生产实测；
  2) 生产 shape 上直接事件计时 = 0.227 ms/step（§2.1），与"profiler 放大后 1.7 ms"的关系一致。

结论：采用 §2.1 的 0.227 ms/step 作为采样尾段实测值。

### 2.3 判定

- 门限 0.3 ms/step：**0.227 < 0.3 → no-go**。
- 收益上限校验：即使把 kernel 时间砍 42%（见 §3 候选最好一档 0.131 ms），也只省 ~0.096 ms/step ≈ **0.06% TPOT**，
  远低于 A/B 保留判据（≥0.5%）。**做与不做在端到端上不可分辨。**

## 3. Phase B：候选 kernel（已实现并做数值验证，但按任务要求未接线）

为不留空白并给后续平台复用，实现了与上游**逐 bit 一致**的候选（`kernel/gumbel_tuned.py`，env
`VLLM_FL_GUMBEL_TUNED=1` 才启用，默认关；本次最终服务未开启，且插件侧改动已回退）：

1. `murmur3_hash32` 中与元素无关的 seed/pos 前缀（4 次 `_murmur3_mix`）提为每 token 标量，每元素只剩 1 次 mix + fmix32；
2. 块内若 `max(logits) == -inf`（top-k/top-p mask 后绝大多数块），直接写 -inf 与块首索引，跳过噪声计算；
3. BLOCK_SIZE 1024→4096、num_warps 4→8。

数值一致性（`kernel/mb2.py`）：随机 dense + 生产 top-20 masked、B=8/64、V=248320，与上游
`torch.equal(tokens)` **全 True**（32 组组合全过）。

| shape | 上游 | 候选 blk4096/w8 | 候选 + masked-block skip |
|---|---|---|---|
| B=8 | 0.093 | 0.090 | 0.089 |
| B=64 masked | 0.227 | 0.195 | **0.131** |
| B=64 dense | 0.227 | 0.194 | 0.204 |

## 4. A/B

未执行正式 A/B：§2.3 已判定 no-go，且收益上限（0.06% TPOT）低于保留判据。控制组沿用 op-005 正式口径
（1K c64 n128：out 394.65 tok/s、TPOT mean 156.9 ms）。为记录周期性噪声本底，本轮仍在服务上抓了
token 一致性与 profiler 窗口 bench（ITL 154.42 ms），未作为 A/B 结论。

## 5. 服务最终状态

见 `final-state.txt`（pid/health/graph/smi）与 `logs/token-check-final2.txt`：
health=200、graph 11/11、ERROR=0、OOM=0、preemption=0；3 条固定 seed（1000/1001/1002、T=1.0/top_p .95/top_k 20）
输出文本与改动前 **完全一致**（ALL_SAME=True，见 `tokens-baseline.json` / `tokens-final*.json`）。
插件目录已恢复 pristine：patches/__init__.py 无 gumbel_tuned 引用、gumbel_tuned.py 已删除（diff 见 `diff/`）。

## 6. 后续建议

1. 采样尾部**不是**当前栈的有效瓶颈（<0.15% step），不要在 op-006 上继续投预算。
2. 预算转向 **op-007 / op-008**：decode 主链路 kernel 时间分布（20261120 c8 trace，per-step）为
   linear_kernel 14.0 ms、mccl AllReduce(FC8) 9.3+6.9 ms、fused_moe 2.9 ms、topk_gating 0.77 ms …，
   GEMM + AllReduce 合计约 70%，且 1K c64 TPOT 156.9 ms 是同栈文档值 40.9 ms 的 3.8×。
3. 若将来仍想做采样方向：可把 top-k/top-p 已算出的 ≤20 候选索引复用给 gumbel kernel，把 O(V) 噪声计算降为 O(k)，
   但需要改 sampling pipeline 且上限仍是 <1% step，优先级低。