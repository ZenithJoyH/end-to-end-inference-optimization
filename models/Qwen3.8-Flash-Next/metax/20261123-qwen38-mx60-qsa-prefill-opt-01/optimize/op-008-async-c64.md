# op-008：async-scheduling 在 c64 的复评（完成，不保留）

experiment-id: 20261126-op008-async-c64；归属 framework（调度）；日期 2026-11-25。
远端：analysis/op-008/。

## 结论：c64 无收益，文档 +42% 不可复现；低并发反而明显改善

| 场景 | A（async off） | B（async on） | Δ |
|---|---|---|---|
| 1K 1024/1024 c64 n128 | out 404.79 tok/s、TPOT 153.07 ms、TTFT — | out 393.69、TPOT 157.33、TTFT +4.02% | out **−2.74%**、TPOT **+2.78%** |
| c8 1024/1024 c8 n8 | TTFT 5704.9 ms | TTFT 4175.5 ms | **−26.8%**（历史 +762% 未重现）；TPOT +0.4% |
| S1 8192/8 c2 n4 | TTFT 4898（op-007 同日） | TTFT 4025 | **−17.9%** |
| S2 4096/8 c8 n8 | TTFT 7003（op-007 同日） | TTFT 3205 | **−54.2%** |

- 判据（1K out ≥+3% 且 TPOT ≤−3%）**未通过** → **不保留 async**，未写启动脚本；
- 守护：token 3 条 × 96 token **逐位一致**；ERROR=0、无 OOM；graph 11/11；
- 4K B 臂因预算未测（A 4K r1 = 341.35 tok/s 已留档）。

## 解读

1. 与 op-007 的归因一致：c64 的 TPOT 里 **84% 是随 batch 增长的计算**，固定开销仅约 25 ms（16%），
   async 只能动主机/调度侧的那一部分，所以在 c64 基本无感（−2.7% 属噪声/轻微负收益）。
2. c8/S1/S2 的 TTFT 大幅改善说明 async 对**低并发/首 token 路径**有效——但我们的正式口径是高并发（c64），
   且 S1/S2 的对比基线是跨时段数据，方向可信、幅度不宜当作正式结论。
3. 文档 async +42% 的前提是那个栈 decode 单步有 33 ms 事件间空隙（CPU 跟不上 GPU）；本栈该空隙已被 graph 与既有优化压缩。

## 当前服务

pid 2979579、无 `--async-scheduling`、health=200、graph 11/11、ERROR=0（生产默认：native on + op-004 系列，seqs 64 / MBT 8192 / KV 10 GiB）。

## 对后续的影响

decode 侧三个候选（采样融合/ MoE alias / async）中：采样已融合（op-006 no-go）、MoE alias 只利好 prefill（op-007 归因）、
async 在 c64 无收益（本实验）。**要拉近文档 decode 数字，只能做 decode 计算本身的效率（MoE 小 batch M≈64、专家 M≈10 的 GEMM/tile 与并行组织）**，属新阶段工程。
