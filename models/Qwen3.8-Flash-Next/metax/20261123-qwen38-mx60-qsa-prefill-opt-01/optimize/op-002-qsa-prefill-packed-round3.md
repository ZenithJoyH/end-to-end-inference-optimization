# op-002 第 3 轮记录：崩溃修复 + TG 重扫 + 逐层 oracle 稀疏离群（未进服务）

状态：**不进服务**。崩溃已修复、TG=4/BN16 单点 1.44×，但真实权重逐层 CHECK 出现稀疏单元素离群（最坏 max_abs 0.31），
数值门禁未过；18080 已回退 op-001（BN16），health=200。

## 1. 崩溃：已定位并修复

- round1 的 `illegal memory access` 在加边界守卫后**不再复现**：守卫版（TG=8/BN16，graph 模式）S2/S1/S3 全部跑通、health 始终 200。
- 根因（推断 + 守卫覆盖）：未 clamp 的索引/计数路径 —— padding 行的 count 列或垃圾 token 把 block id / 位图 word 推出缓冲。现已夹死。
- 新增守卫（保留在 `analysis/op-002/qsa_prefill_packed.py`）：
  `_row_meta` 对 valid_count/nb/tail_count/tail_block 全 clamp；prep 里 block id 夹到 `[0, NB_WORDS*32-1]`；
  union 追加加 `slot < MAX_UNION`；scratch 改为**按形状缓存复用**（不再每次新建 4.3 MB，消除 alloc/free 抖动）；
  新增 `VLLM_FL_QSA_PACKED_TRACE=N` 打印批型与 union_len 统计（本轮定位靠它）。

## 2. TG 重扫（真实 chunk2 索引、生产形状、同 run 对比 op-001）

| 配置 | median | 相对 op-001 |
|---|---|---|
| BN=32 各 TG | — | 0.13–0.86×（退化，排除） |
| TG=2 / BN16 | — | 1.00× |
| **TG=4 / BN16** | **4.178 ms** | **1.44×** |
| TG=8 / BN16 | — | 1.41× |
| TG=16 / warps4 | — | 1.35× |

波数：TG=4 → 512 program ≈5 波；TG=8 → 256 ≈2.5 波。故取 **TG=4/BN16**（原 TG=8 因 chunk2 union 膨胀到 1.42× 不再最优）。

## 3. 逐层 oracle（真实权重，TG=4，S1+S2，8 rank × 288 call）

- 记录 2304 条，call 0…287 全在表，无缺失、无崩溃（S1 4 chunk×12 层 + S2 2 chunk×12 层）。
- **chunk1（call 0–11）：12/12 层 bit-exact**。
- chunk2+：**聚合相对误差 mean/ref 最大 5.7e-4（0.057%）**，但 **91/288 call 的 max_abs > 2e-2、8/288 > 0.1，最坏 0.31（call=229）**
  → 稀疏单元素级偏差，**数值门禁不过**（有改变 token 的风险）。
- 已排除：多请求混合批（8×256 等，max_abs ≤8.7e-4）、union 重复项（真实 chunk2 TG=4：0/512 组有重复）。

## 4. 判定与状态

- 判定：**该版 packed 不进服务**（按预冻结门禁：每 call max_abs ≤2e-2 且 mean/ref ≤1e-4）。
- 18080 = op-001（BN16），health=200、graph 7/7、47 666 MiB、推理正常；容器 patch 目录已恢复，packed 模块移出容器（副本在远端 analysis/op-002/）。
- 下一轮（进行中，45 min 硬停止）：
  1. 用 torch 参考实现**直接消费 prep 产出的 union/mask**，隔离"prep 错"还是"主 kernel 错"；
  2. 在 call=229 等离群 call 上定位 (row, head, dim) 与行 metadata（valid_count/nb/tail/pos/尾组/块集合一致性）；
  3. 假设优先级：漏 tail token(≤3 非 4 对齐) > 同一 token 计两次 > 主 kernel 列掩码/行映射 > 累加顺序；
  4. 若修复局部且时间够：重跑 torch 参考 + 288 call CHECK + graph 三场景；否则保留失败证据与"差一步"的缺口。

## 5. 产物

远端 `/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-002/`：
`op-002-round2.md`、`qsa_prefill_packed.py`（含守卫）、`tg_sweep.py`、`dup_check.py`、`verify_mixed.py`、
`check-tg4-S1S2.log`（2305 条 CHECK）、`trace2-S2S1S3.log`、`ab-aborted-engine-crash/`（round1 崩溃证据，不得作为 A/B 结果）。
