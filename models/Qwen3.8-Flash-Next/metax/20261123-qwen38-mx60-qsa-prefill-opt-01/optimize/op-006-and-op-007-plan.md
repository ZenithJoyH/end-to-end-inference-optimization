# op-006 结论 + op-007 计划（decode/mixed 归因 + MoE alias）

## op-006（采样尾部融合）：no-go，未接线

- 本栈 decode 采样**不走** refdoc 描述的三趟 `exponential_/div_/argmax`：V2 runner 走 gumbel kernel
  （`vllm/v1/worker/gpu/sample/sampler.py:344-356` → `gumbel.py:274-390 _gumbel_sample_kernel`，本身已是分块噪声+块内 argmax+归并的融合实现）；
- 生产 kernel+shape（B=64、V=248320）CUDA-event 实测 **0.227 ms/step**（B=8 0.093），占 TPOT 156.9 ms 的 **0.145%**；
  候选 tuned kernel 可到 0.131–0.187 ms（torch.equal 32/32 一致），但只省 ~0.04–0.1 ms/step（≤0.06% TPOT）→ 低于判据，未启用；
- 守护：3 条固定 seed 输出逐 token 一致（ALL_SAME=True）；服务回生产默认，pid 2865827、health=200、graph 11/11。
- 备注：服务内 torch profiler 路径不可用（start 200 但 stop 500 且带走 API server），后续禁止使用；旧 20261120 trace 的 457 µs 被 profiler 放大 3–7.5×，不作准。

## op-007（进行中）：decode/mixed 归因 + MoE 输出缓冲 alias + 去预清零

已知 TPOT vs 并发（1024/1024）：c8 43.39 → c32 96.99 → c64 **156.9 ms**；旧 c8 kernel 分解（linear 13.9 / AllReduce 12.0 / MoE 4.9）。

计划：
1. **Phase A（先做）**：并发扫描 c=1…64 → 拟合 `TPOT(c) ≈ a + b·c`，拆出**固定开销 a** 与**每序列边际 b**；
   若固定开销占 c64 ≥50% → 主攻 launch/同步/通信（op-008 async、AllReduce 合并）；若边际占主导 → 主攻 attention/GEMM shape 效率。
2. **Phase B（按证据）**：MoE 输出缓冲 alias（本栈无 `silu_and_mul_out`，需 plugin/FGV 侧实现）+ 去 `core_attn_out.zero_()`，
   每项独立 env、逐项数值门禁（ULP-aware + 固定 seed 逐 token 一致）。
3. **Phase C**：1K c64 与 S1/S2 A/B，判据 prefill TTFT ≥3% 或 1K c64 out ≥1%，否则不保留。
