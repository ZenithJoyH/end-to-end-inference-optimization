# gdn-001 — GDN decode 2.73 ms/step 归因与可行方案（第 1 轮）

状态：`diagnostic_completed`（归因 + 方案；未改代码）。日期：2026-11-24。
远端记录：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/07-opt-20261124-noprefix-prof-opt/07-gdn-opt/

## 1. 结论

- 服务内 profiler：`fused_recurrent_gated_delta_rule_packed_decode_kernel` **24 次/step ×
  120.6 µs = 2.895 ms/step**（56 个满 batch step，117–123 µs 极稳定），占 profiled decode
  GPU 14.14 ms 的 **20.5%**；加 conv1d_update（0.175 ms）与 launch（≈0.10 ms）后 GDN decode
  路径 **≈3.17 ms/step（22.4%）**。
- 同 shape 隔离复测（PPU9，B=64/H=16/HV=32/K=V=128，4 GB paged state）仅 **84.5–91.5 µs/layer
  （2.03–2.20 ms/step）= 1.59 TB/s**（冷读 roof 1.68 的 **95%**、copy roof 2.02 的 79%）。
- 服务内比隔离慢 32–43%，但其它 kernel（lm_head 1.07 vs 0.85 ms、gate_up 92 vs 73.7 µs）
  同样慢约 25% → 主要是**服务上下文（时钟/L2/TLB）的全局放慢**，不是该 kernel 配置问题。
- 每层 state 读+写 134.2 MB，24 层 **3.22 GB/step**，是唯一不可压缩的大项；bf16 已确认
  （fp32 state 隔离实测 180.4 µs/layer，与服务值不符）。
- launch 配置已最优：BV=32/num_warps=1/num_stages=3（FLA 硬编码）；BV=64/w=2、BV=128/w=4、
  w=4 等全部更慢（-2~-12%）；paged 随机访问只慢 2–8%。**调参方向无收益。**

## 2. 已执行并否决：切换非 packed（update）路径

`VLLM_ENABLE_FLA_PACKED_RECURRENT_DECODE=0`（fused_post_conv_prep + update kernel），3 轮：

| 版本 | req/s | out tok/s | mean TTFT | mean TPOT |
|---|---:|---:|---:|---:|
| c1（packed 路径） | 3.240 | 3318.2 | 2079 ms | **17.25 ms** |
| update 路径 | 3.073 | 3147.4 | 2036 ms | **18.34 ms（+6.3%）** |

→ 明显更慢，packed 路径保留；服务已停，卡已释放。

## 3. 可行方案（按收益/成本）

| 方案 | 内容 | 预期收益 | 风险 |
|---|---|---|---|
| **P1** conv 融合（推荐先做） | 私有 Triton kernel 内联 conv1d_update + l2norm + gating + state 更新，graph-opaque custom op 替换调用点（机制已在 split-K 实验验证） | **-0.14~0.175 ms/step（0.8–1.0% TPOT）** | 低（需与 causal_conv1d_update 语义逐位对齐） |
| **P2** FP8 state（最大杠杆） | state 用 e4m3 存储，流量 3.22→1.61 GB/step；现成 FLA kernel 传 fp8 编译失败，需私有 kernel（uint8 存储 + 显式量化） | 理论 **-0.9~1.0 ms/step（TPOT -5~6%）** | 高（1024 步递推误差累积，须验收样本重放门禁；建议先离线数值仿真） |
| P3 gating 预计算 | 合并 4 个 v-split CTA 重复的 l2norm/gating（q/k 重复读 4×） | <0.05 ms/step | 低 |
| P4 vLLM CUDA 融合内核 | `VLLM_GDN_DECODE_KERNEL=cuda` 需 `torch.ops._C`（PPU 未编译），plugin 无 GDN 实现 | 不可用 | — |

## 4. 下一步

1. P1 实现 + 隔离数值/性能对比 → 服务 3 轮 A/B + 精度重放。
2. P2 先做离线 fp8 state 1024 步误差仿真，再决定是否实现 kernel。

## 5. 证据（远端 07-gdn-opt/）

- `REPORT.md`：完整归因报告
- `gdn_kernel_info.py`、`gdn_step_stats.py`：服务内几何/逐 step 统计（输出 `05-analysis/gdn-in-service.txt`）
- `bench_gdn.py`、`bench_gdn_scatter.py`、`bench_gdn_dtype.py`、`bench_gdn_fp8.py`：隔离调优/依赖验证
- `svc-updatepath/`：非 packed 路径基准（已回退）
