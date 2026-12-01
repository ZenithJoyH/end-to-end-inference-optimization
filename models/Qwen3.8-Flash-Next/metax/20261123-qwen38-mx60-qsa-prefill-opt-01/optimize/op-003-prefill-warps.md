# op-003：QSA prefill 强制 num_warps=2 + MBT8192 关联实验

experiment-id: 20261123-op003-qsa-warps-mbt8192；归属：`operator/improve`（kernel launch 参数）× `framework`（batch 配置）关联实验。
日期：2026-11-23。远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-003/`、`ab/cfg-a{0,1}/`。

## 1. 假设（来自 cfg-align 的机制发现）

vLLM `_select_config` 在 `base_programs = rows×kv_heads > 2048` 时返回 `(BLOCK_N=32, num_warps=1, splits=1)`。
MBT 2048→8192 后 prefill rows=8192 → 落该分支；op-001 只把 BLOCK_N 改 16、**没改 warps**，
于是实际运行 BN16/**warps=1**（microbench 20.3 ms vs warps2 6.35 ms，慢 3.2×）。
→ 预测：显式强制 prefill `num_warps=2` 后，MBT8192/seqs64 配置应能同时拿到 decode 摊薄收益与 prefill 提速。

## 2. 改动（私有容器 plugin，env 门控）

`qwen4_exp_qsa_metax.py` 的 splitk 包装新增 `VLLM_FL_QSA_SPLITK_PREFILL_WARPS`：
- 默认 `0` = 不干预（保持现状）；设 `2`/`4` 时仅对 `NUM_SPLITS==1`（prefill/verify）强制该 num_warps；
- decode（`NUM_SPLITS>1`）永不干预；launch 与 warmup 同路径；启动日志打印 (BLOCK_N, warps, NUM_TILES)；
- diff：`analysis/op-003/plugin-op003-warps.diff`（+5410 B）；离线 validate 日志 `validate-warps.log`。

## 3. A/B 结果（无 profiler，每场景 warmup 1 + 正式 3 轮，有效轮中位数）

| 场景 | E0（MBT2048/seqs32，warps 未干预） | A0（MBT2048/seqs32 + warps2） | **A1（MBT8192/seqs64 + warps2）** |
|---|---|---|---|
| S1 8192/8 c2 n4 | TTFT 3 489 ms / TPOT 233.3 | 3 500 / 232.9 | **1 675 / 138.0（TTFT −52%，TPOT −41%）** |
| S2 4096/8 c8 n8 | 11 908 / 404.1 | 9 742 / 401.6（−18%） | **8 288 / 235.1（TTFT −30%，TPOT −42%）** |
| S3 1024/1024 c8 n8 | 1 819 / 44.8 | 1 861 / 45.0 | **1 320 / 44.0（TTFT −27%，TPOT −2%）** |
| S4 1024/1024 c32 n32 | 13 384 / 100.6（n=2） | 8 433 / 101.8（−37%） | **8 489 / 97.0（n=3，中位；单轮 4 915–17 425 波动大）** |

- A0 与 E0 基本一致（S1/S3 无差异，S2/S4 TTFT 受波动影响）→ warps=2 在 MBT2048 档位无害。
- **A1 在所有场景的中位数都优于 E0**，且 decode TPOT 明显下降（S1 −41%、S2 −42%），S3 TPOT −2% 在守护线内。
- 注：输出吞吐字段在本轮 bench JSON 中为 0（客户端指标口径问题），故以 TTFT/TPOT 为主。

## 4. 结论

1. 机制验证成立：**MBT8192 的 prefill 损失主要来自 warps=1**；强制 warps=2 后 A1 全面优于 E0。
2. A1 是目前最优组合（op-001 BN16 + prefill warps2 + MBT8192 + seqs64）；相对最初的 production（BN32/warps2）
   叠加收益远超 op-001 单独（op-001 6.34 vs 65.86 ms/chunk；A1 端到端 S1 TTFT 3 489→1 675 ms）。
3. 风险/未关闭：S4 单轮波动大（4.9–17.4 s）；A1 未做正式精度；MBT8192 下 KV 驻留与长上下文（64K）未复测；
   `ab/cfg-a1` 的数值 sanity 以 `ab/numeric-bn16.json` 对照（待确认）。

## 5. 回退

- `VLLM_FL_QSA_SPLITK_PREFILL_WARPS=0`（默认）即回到"按表决定 warps"；
- 配置回退：`bash ab/cfg-align/start_only.sh e0`。

## 6. 与参考文档/后续的关系

- 文档的 MBT8192/seqs64 终态配置在本栈**需要 kernel 参数联动**才成立（本文验证），不能只改配置。
- 下一步优先级：① native paged attention PoC（探针已证 2.35×，叠加后 prefill QSA 相对 production ≈24×）；
  ② 采样尾部融合；③ MoE out alias/去预清零。

## 7. 定稿（执行子 Agent 最终回报）

- 离线：MBT2048 与 MBT8192 的 prefill 均生效 `BLOCK_M=16, BLOCK_N=16, num_warps=2, num_stages=1, NUM_TILES=4200, NUM_SPLITS=1, smem=24576 B（2 blocks/AP）`；
  decode(rows=4) 保持 `BN32/warps4/splits=64`；上游表值对照 `_select_config(8192,1,True,2051)=(32,1,65,1)`（缺陷分支）——证据留存。
- microbench（rows=8192）：**warps1 68.19 ms → warps2 21.08 ms（3.23×）**，warps4 23.74 ms；
  **warps2 vs warps1 逐位一致（max_abs=0.0）**，vs fp32 oracle 4.883e-4。
- 服务 A/B（有效轮中位数；A1 = MBT8192/seqs64 + warps2）：

| 场景 | A1 output tok/s | A1 TTFT | A1 TPOT | vs E0（output / TTFT / TPOT） |
|---|---|---|---|---|
| S1 8192/8 c2 n4 | 6.65 | 1 674.7 ms | 138.0 ms | **+114.0% / −52.0% / −40.9%** |
| S2 4096/8 c8 n8 | 6.40 | 8 288.4 ms | 235.1 ms | **+60.6% / −30.4% / −41.8%** |
| S3 1024/1024 c8 n8 | 176.59 | 1 320.1 ms | 44.03 ms | +2.8% / −27.4% / −1.7%（更快，守护 PASS） |
| S4 1024/1024 c32 n32 | 303.88 | 8 489.0 ms | 98.51 ms | **+8.3% / −36.6% / −2.1%** |

- **归因对照 A1 vs E1（唯一差异 prefill warps 1→2）**：S1 output **+97.6%** / TTFT **−61.4%**、S2 +60.7% / −39.8%
  → 收益来自 warps 修复，不是配置漂移；A0 vs E0（同配置）S1 output +0.0%、TTFT +0.3%，无系统性漂移。
- 守护：health=200、**graph A1 11/11**、ERROR=0、无 OOM/无效轮；A1 数值 3/3 与 `ab/numeric-bn16.json` 逐字符一致。

**最终服务（A1，运行中）**：pid 1002175、start_ticks 838667751、max_model_len 65536、
env `VLLM_FL_QSA_SPLITK_PREFILL_BN=16, WARPS=2`；启动脚本 sha256 `e6306949…`、plugin sha256 `06b30186…`
（备份 `.pre-op003-warps.bak` = 767dcbc2…，diff 130 行）。
回退：unset 或 `VLLM_FL_QSA_SPLITK_PREFILL_WARPS=0` 重启，或恢复备份。

**未关闭**：A1 首轮偏慢后逐轮收敛（按中位数判定）；S4 为 c32/n32 缩减版；正式精度门禁未跑（case 仍 `performance_only`）；
64K 长上下文与 MBT8192 下的 KV 驻留未复测。
