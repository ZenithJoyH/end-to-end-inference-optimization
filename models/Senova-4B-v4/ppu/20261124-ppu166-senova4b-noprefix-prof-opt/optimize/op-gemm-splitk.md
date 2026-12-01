# op-gemm-splitk — M=64 decode GEMM split-K/stream-K 特化（算子级，未保留）

状态：`not_retained`（实测净收益低于噪声）。日期：2026-11-24。
远端记录：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/07-opt-20261124-noprefix-prof-opt/06-gemm-opt/
（脚本、逐 shape 扫描结果、服务内归因、集成补丁与基准）。

## 1. 契约

| 项 | 值 |
|---|---|
| 目标 | 把 M=64 decode GEMM 的有效带宽从 1.13–1.29 TB/s 提到接近读 roof |
| 环境 | PPU-ZW810E 单卡（64 SM，96 GiB，L2 64 MiB），独立优化容器，PPU9 空闲卡 |
| 测量 | 冷权重 + 128 MiB L2 冲刷；对比服务实际使用的 vendor BLAS（`mm_kernel_ppu` 等） |
| 算子集 | 真实 decode step 的 129 个 GEMM，权重 8.402 GB（含 lm_head） |
| 停止条件 | 全通基准与逐 shape 结论稳定；若 E2E 收益 < 噪声则不接入 |

## 2. Roof 与基准

| 项目 | 结果 |
|---|---|
| 冷权重纯读 roof | **1.68 TB/s**（2 GB 缓冲，自写流式 kernel） |
| copy roof（r+w） | 2.02 TB/s |
| bf16 GEMM 峰值 | 130–137 TFLOPS |
| M=64 算术强度 / roofline 拐点 | 64 / 82 FLOP/byte → **访存受限** |
| vendor 全通（8.402 GB） | **7.35 ms = 1.14 TB/s**（roof 的 68%） |
| Triton split-K 混合全通 | 7.14 ms = 1.18 TB/s（-2.8%） |

服务内（61 step profiler）：mm_* kernel 7.23 ms/step；逐 shape 带宽 0.66–1.19 TB/s。

## 3. 逐 shape 结果（冷权重）

| 形状 | 权重 | vendor | Triton split-K 最佳 | 相对 | 次/step |
|---|---:|---:|---:|---:|---:|
| N=18432,K=2560 gate_up | 94.4 MB | **0.0737 ms / 1.28 TB/s** | 0.0862 / 1.10 | **-17%** | 32 |
| N=2560,K=9216 down | 47.2 MB | 0.0432 / 1.09 | **0.0400 / 1.18**（bn64 bk128 sk2） | **+8%** | 32 |
| N=12288,K=2560 GDN in | 62.9 MB | 0.0555 / 1.13 | 0.0552 / 1.14 | ≈0 | 24 |
| N=10240,K=2560 attn qkv | 52.4 MB | 0.0479 / 1.10 | **0.0465 / 1.13** | +3% | 8 |
| N=2560,K=4096 o/out proj | 21.0 MB | **0.0213 / 0.99** | 0.0229 / 0.92 | -7% | 32 |
| N=248320,K=2560 lm_head | 1271 MB | **0.8495 / 1.50** | 1.0051 / 1.27 | **-15%** | 1 |

split-K 只在 2 个形状小幅胜出；权重最大的 gate_up 与 lm_head 明显落后。
机理：Triton（FlagTree）缺少 vendor 的异步/深流水访存路径（单 CTA 流式带宽约为 vendor 的 85%），
split-K 的 partial buffer + reduce 开销（10–40%）抵消并行度收益。

其它尝试均无收益：
- FlagGems `mm_streamk`：0.22–0.61 TB/s（PPU 未调优）；`flag_gems.mm` 仅 N=12288 略胜。
  stream-K 触发条件 `K>5M 且 K>5N`，本模型 decode GEMM 全部不满足。
- 权重布局 NT/NN/view、转置计算方向 `W@A^T`、vendor 环境开关
  （`IGEMM_SPLITK_MODE/SLICE`、`IGEMM_STAGES`、`ACBLAS_GEMM_*`、`DEFAULT_WORKSPACE_BYTES`）
  全部无效果。

## 4. 端到端集成尝试（graph-opaque custom op）

用 `torch.library.custom_op` + `sitecustomize.py` 只替换命中形状的
`torch.nn.functional.linear`（M≤64、bf16、无 bias），其余回退 vendor，在 c1 基础上启动服务：

| 版本 | req/s | out tok/s | mean TTFT | mean TPOT |
|---|---:|---:|---:|---:|
| c1（基线） | 3.240 | 3318.2 | 2079 ms | 17.25 ms |
| c1 + split-K patch | 3.232 | 3309.6 | 2084 ms | 17.30 ms |

CUDA graph 捕获正常、数值一致，但 E2E **无可测量收益**（理论 0.11 ms/step = 0.6% TPOT，
低于 3 轮噪声 ±0.1 ms）。已停止服务并释放卡；补丁保留为证据，未启用。

## 5. 结论与下一步

- **不保留 split-K 特化**：vendor BLAS 已处于读 roof 68%（整套）/46–89%（逐 shape），
  剩余差距主要是 wave 量化与 kernel 选择，不是 split-K 并行度不足。
- 真正接近 roof 需要 vendor/汇编级实现（ACBLAS 内部 split-K/stream-K + workspace，或手写
  cp.async 深流水 kernel）；建议向平头哥侧提 vendor GEMM 诉求。
- 算子级下一步优先级应转向 **GDN decode（2.73 ms/step，62% roof）** 与
  **3.25 ms/step 主机侧空隙**，收益面大于 GEMM 微调。
- 已保留的优化仍是 c1（`USE_FLAGGEMS=0`：吞吐 +3.3%、TTFT -20.0%）。

## 6. 证据（远端 06-gemm-opt/）

- `REPORT.md`：完整报告与复现命令
- `results/`：`pass_base.json`、`sweep_tail.json`、`sweep_two.json`、`gg3.json`、`gg4.json`、`flagstreamk.json`
- `05-analysis/gemm-in-service.txt`：服务内逐 shape GEMM 表
- `patch/`：custom op 集成补丁；`svc-splitk/`：集成服务 3 轮基准
