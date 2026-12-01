# op-002 记录：QSA prefill packed kernel（V4）—— 第 1 轮实现

状态：in_progress（第 1 轮实现完成：chunk1 真实数据 bit-exact、单点 1.77×；**chunk2+ 真实索引失败已定位根因，修复轮进行中**）。
实验：`20261123-op002-qsa-packed`；归属 `operator/improve`；实现文件（私有容器）
`/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qsa_prefill_packed.py`（env 门控，默认关闭）。

## 1. 设计与开关

- 仅接管 `use_prefill_config=True and rows>=512 and num_splits==1 and bf16`；其余（含全部 decode）回落 op-001 实现。
- prep kernel：按 `token_to_req` 连续段切 TG 行组，构造 union 块列表（row0 全量 + 后续行去重追加，上限 TG*(NB+1)），
  并写每 (union 项, 行) 的 uint8 位掩码、每行 pos 与 tail_block。
- 主 kernel：grid=(num_groups, kv_heads)，M = TG*GROUP_SIZE = 24 → BLOCK_M=32（**M 利用率 18.75%→75%**），
  沿 union 以 4-token 步长流式载入 K/V 一次、TG 个 query 共享（**K/V 读取摊薄 ~8×**），
  逐 query 掩码 + online softmax（exp2，与现实现同口径），输出 bf16 舍入 × sigmoid(gate)。
- smem（BM32/BN16/HD256）= 16 384 + 8 192 + 8 192 = **32 768 B ≤ 65 536**；num_stages=1。
- env：`VLLM_FL_QSA_PREFILL_PACKED`(0/1)、`_PACKED_TG`(8)、`_PACKED_BN`(16)、`_PACKED_WARPS`(2)、`_PACKED_MIN_ROWS`(512)、`_PACKED_CHECK`(验证用)。

## 2. Phase A：真实选择集重叠度（S1 8192-token prefill、rank0、8 个真实 call）

抓取 `logical_indices/valid_count/block_table/token_to_req`（134 MB 样本，`analysis/op-002/tensors/`）。

| TG | union/自身 | 块级 union/自身 | 掩码覆盖率 mean (min) | extras mean |
|---|---|---|---|---|
| 2 | 1.002 | 1.000 | 0.998 (0.750) | 1.0 |
| 4 | 1.006 | 1.000 | 0.995 (0.625) | 2.0 |
| 8 | **1.012** | 1.006 | **0.990** (0.562) | 4.0 |
| 16 | 1.024 | 1.018 | 0.980 (0.531) | 8.0 |

判定（预冻结：TG=8 时 union/自身 ≤1.15 且掩码覆盖 ≥0.85）：**PASS → 取 TG=8**。
限制：该 8 个 call 全部是 **chunk1（前缀型）**；chunk2+ 未落在抓取窗口内，作为未关闭项。

## 3. 数值验证（第 1 轮）

| 用例 | 结果 |
|---|---|
| 合成 dense（chunk1 型）rows 8..2048 | max_abs = 0.0（与 op-001 逐位一致） |
| 合成 block（升序构造的 chunk2+ 型）rows 64/256/512/1029 | max_abs = 0.0 |
| 真实 chunk1（rows=2048，3 个 call） | max_abs = 0.0 |
| 极小 valid_count（1/2/3，含 nb=0 仅尾块行） | max_abs = 0.0 |
| decode 守护（use_prefill_config=False） | 逐位一致（回落分支） |
| **真实 chunk2+（服务内 CHECK=1，12 层之后）** | **失败：max_abs 1.4–16.6** |

根因（已定位）：`_expand_qsa_indices_kernel` 的展开顺序是 `block_indices[rank]*4 + offset`，
其中 block_indices 是 **top-k 打分排名**，因此 chunk2+ 的选择串**不是 token 升序**；
本实现用"升序 + 二分"做块成员判定，在该前提下失效（chunk1 恰好是前缀才看起来升序）。
合成用例失败未暴露，是因为构造时按升序生成。

服务内 CHECK 证据：call 0–11（chunk1 的 12 个 QSA 层）**全部 bit-exact**；call 12+ 失败。

## 4. 单卡性能（与 8 卡服务共卡，仅同条件相对比较）

| 配置 | smem | median | 相对 op-001 |
|---|---|---|---|
| op-001（BM16/BN16/w2） | 24 576 B | 6.223 ms | 1.00× |
| packed TG=8/BN16/w2 | 32 768 B | **3.514 ms** | **1.77×** |

超过进服务门槛（≥10%）。但这是用升序构造数据测的，修复后需重测（bitmap prep 有额外成本）。

## 5. 修复轮（进行中）

- 用**与顺序无关的块号 bitmap** 做去重与成员判定（不用 concat-不去重方案，那会让 union 膨胀 TG 倍、失去共享收益）；
- 补抓**真实 chunk2+** 索引（跳过前 ~48 个 call 或用 S2 场景）；
- 补齐**12 层 × 多 chunk 的逐层 oracle 表**；
- 通过后进服务 A/B（S1/S2/S3 + S3 TPOT 守护），否则回退 op-001 并留失败证据。

## 6. 未关闭项

1. 真实 chunk2+ 的 union 重叠度未测（预期比 chunk1 差，决定 TG 是否仍取 8）。
2. 多请求混合批（S2，conc8）的真实分组未验证。
3. TG=8 时 prefill grid 只有 rows/8=256 program（AP≈104 → ~2.5 波），尾部/波数风险待 A/B 观察。
4. 逐层 oracle 完整表（12 层 × 4 chunk），待修复轮补齐。

## 7. 产物

- 远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-002/`
  （`phaseA-probe.md`、`phaseA.json`、`op-002-qsa-prefill-packed.md`、`qsa_prefill_packed.py`、`qsa_packed_bench.py`、`perf_packed.py`、`tensors/`）
- 服务当前：已回退 op-001（`VLLM_FL_QSA_PREFILL_PACKED` 未设），18080 health=200。
