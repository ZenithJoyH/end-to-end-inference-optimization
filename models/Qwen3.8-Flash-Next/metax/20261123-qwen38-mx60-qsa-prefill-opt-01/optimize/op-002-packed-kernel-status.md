# op-002：QSA prefill packed kernel（V4）— 状态与结论（2026-11-23 17:25）

结论：**Phase A 通过、kernel 实现完成、单点数值与性能达标；服务内逐层验证在 chunk2+ 暴露一条顺序假设错误 → 未进服务，服务已恢复 op-001（BN16）现状。**
完整材料：`op-002/`（本目录）与远端 `/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-002/`。

## 1. Phase A（真实数据）

抓取：服务内 hook `qsa_sparse_paged_attention`，S1（8192 token）前 8 次 prefill 调用，每 call rows=2048、`logical_indices` [2048,2052]。
样本：`op-002/tensors/*.pt`（8×16.8 MB = 134 MB，只存索引/元数据，不存 KV cache）。统计：`phaseA-probe.md` + `phaseA.json`。

| TG | union/自身 | 块级 union/自身 | 掩码覆盖率 mean | extras |
|---|---|---|---|---|
| 2 | 1.002 | 1.000 | 0.998 | 1.0 |
| 4 | 1.006 | 1.000 | 0.995 | 2.0 |
| **8** | **1.012** | **1.006** | **0.990** | 4.0 |
| 16 | 1.024 | 1.018 | 0.980 | 8.0 |

门槛（union/自身 ≤1.15、覆盖率 ≥0.85）→ **PASS，取 TG=8（M=24→BLOCK_M=32）**。
限制：抓到的 8 个 call 全是 **chunk1**（前缀型，`prefix_fraction=1.0`）；chunk2+ 真实索引未抓（见 §3 的后果）。

## 2. kernel 与数值/性能

- 文件 `op-002/qsa_prefill_packed.py`（新文件，env 门控 `VLLM_FL_QSA_PREFILL_PACKED`，默认 0；仅单 split prefill/verify 接管，decode 走回落）。
- prep kernel：row0 块列表作 union 种子 + 其余行去重追加（atomic + cumsum）+ 每块 TG 位成员掩码；
  主 kernel：grid=(groups, kv_heads)，M=TG×3，沿 union 4-token 步长载入 K/V 一次共享，逐 query 掩码 + exp2 online softmax + 原输出口径（bf16 舍入→fp32×sigmoid(gate)）。
  smem = 32 768 B（BM32/BN16/HD256），num_stages=1。
- 数值：合成 chunk1/chunk2+/尾组/短 chunk + **真实 chunk1 索引（rows=2048）** 全部 `max_abs = 0.0`（与 op-001 逐位一致）；decode 分支逐位一致。
- 性能（单卡 microbench，2048-token chunk，与 8 卡服务共卡）：op-001 6.223 ms → **packed 3.514 ms（1.77×）**。

## 3. 服务内逐层验证（关键发现）

`VLLM_FL_QSA_PACKED_CHECK=1` + S1，1536 条记录（8 rank × 192 call）：

| call | 对应 | max_abs |
|---|---|---|
| 0–11 | chunk1 的 12 个 QSA 层 | **全 0（bit-exact）** |
| 12+ | chunk2 及之后 | 1.4 – 16.6（失败） |

根因：`_expand_qsa_indices_kernel` 的展开顺序是 **top-k 打分排名**，不是 token 升序；chunk1 因为选择集恰是前缀才"看起来升序"。
本实现用升序二分做成员判定 → chunk2+ 失效。合成 chunk2+ 用例因按升序构造而掩盖了该假设。
修复方向（局部）：成员判定改为与顺序无关的块号 bitmap（16800 bit/行）或线性查找；主 kernel 不用改。

## 4. 下一步建议

1. 修成员判定 → 复用现有 CHECK 通道验证 chunk2+（12 层 × 4 chunk），预计 ≤1 小时。
2. 抓一份 chunk2+ 真实索引 + 多请求混合批（S2 场景）补 Phase A 表。
3. 通过后进服务 A/B：S1/S2/S3 + S3 TPOT ≤+2% 守护，回退 = unset `VLLM_FL_QSA_PREFILL_PACKED`。

## 5. 回退

服务当前 = op-001 现状（BLOCK_N=16），18080 health=200、graph 7/7、每卡 47 666 MiB；
容器 patch 目录已恢复（`__init__.py.pre-op002.bak`），`qsa_prefill_probe.py`/`qsa_prefill_packed.py` 已从容器移除（副本在远端 analysis/op-002/）。
