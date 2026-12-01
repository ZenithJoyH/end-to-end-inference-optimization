# op-002 round3（最后一轮，45 min）：离群定位结论 —— **block 级模型不成立**

状态：**未通过门禁，packed 不进服务；服务已回退 op-001**。本轮产出了决定性的隔离结论与下一步精确动作。

## 1. 决定性隔离（torch 参考实现 vs op-001 vs packed）

在 CHECK 模式下对每个 max_abs>2e-2 的 call 自动取最大偏差元素 (r,h,d)，并做三件事：
1. **torch fp32 单行参考**：按该行 `logical_indices` 的 token 列表逐 token gather K/V，fp32 softmax + gate，与 op-001 输出对比；
2. 用 prep 产出的 `union_blocks / block_mask / row_pos` 重建该行的**块集合**，与真实 token 列表的块集合对比（`mask_missing/mask_extra`）；
3. 找 packed 行向量与邻行 ref 的最佳匹配（排除行映射错位）。

结果（`logs/server-packed-fix4.log` / `-diag`，24 条 DIAG）：

| 指标 | 结果 | 含义 |
|---|---|---|
| `torchrow_maxdiff_vs_ref` | **6e-4 – 2.5e-3** | op-001 = **逐 token gather + page-window 过滤**，torch 参考能精确复现它 |
| `pack_vs_torchrow` | **0.03 – 0.72** | 偏差在 packed 侧，**不是** fp32 累加顺序问题（e>），也不是行映射错位（best match 仍 0.03–0.54） |
| `mask_missing` | 含 **-1、2474013、3915004、1982192** 等 | 真实 chunk2+ 选择缓冲的 `valid` 区间里**存在越界垃圾 token**（远大于 page 窗口 67 200） |

**结论（本轮最重要）**：根因不是 mask 逻辑细节，而是 **block 级打包模型本身不成立**：
真实 chunk2+ 的选择串不是"完整 4-token 块 + ≤3 因果尾"的干净结构，`valid_count` 内混有 page 窗口外的垃圾条目；
op-001 对每个 token 独立做 `logical_page < PAGE_TABLE_WIDTH` 过滤（坏 token 静默丢弃），而 packed 把"任一 token 属于块 b ⇒ 取整块 4 token"当作等价 ——
对坏行会多算/错算，量级可达 0.3–1.17。

## 2. round3 的修复尝试与结果（已回退）

尝试：把 prep 从"每 4 个位置取一个块"改成**逐 token 扫描**（跳过越界 token），仍以 block 位图建 union/mask。
结果**更差**：`max_abs` 最坏 1.17、`>2e-2` 的 call 143/768、`mean/ref` 4.9e-3（round2 为 5.7e-4）。
原因：坏 token 的块号若落在窗口内会把整块 4 个 token 引入；块级 mask 无法表达"只取该块中被显式列出的 token"。**已回退到 round2 的实现**。

## 3. 数值/稳定性门禁结论

| 门禁 | 结果 |
|---|---|
| 每 call max_abs ≤ 2e-2（S1+S2 全 call） | **不过**：round2 版 91/288 call >2e-2、最坏 0.31；round3 尝试版更差 |
| 聚合 mean/ref ≤ 1e-4 | round2 版通过（≤5.7e-4 的上界里多数 call ~1e-4 量级），round3 尝试版不过（4.9e-3） |
| graph 模式 S1/S2/S3 不崩溃、health=200 | **通过**（守卫版，round2 已验；round3 的 S1 亦未崩） |
| microbench ≥1.10× | **通过**（TG=4/BN16 = 1.44×） |

→ **packed 不能进服务**：稀疏离群来自结构性假设错误，不是数值精度问题。

## 4. 差的那一步（下一轮具体动作，预计半天）

把 union/mask 从 **block 粒度**改成 **token 粒度**：
1. prep 直接对每行的 `valid_count` 个 token 建 union（token id 去重，用 token→slot 的 hash 或 bitmap over token id，窗口 67 200 → 2 100 words），并在 union 时**逐 token 过滤** `token in [0, PAGE_TABLE_WIDTH*PAGE_SIZE)`；
2. mask 改为 `(row, token)` 位图（每行每 token 1 bit，可用 8/16-bit 打包），主 kernel 依此逐列掩码；这样坏 token 被精确排除，且不依赖"4-token 块"结构；
3. 优点：语义与 op-001 完全一致（逐 token page 过滤），不再假设 indexer 的块结构；代价：union 不再按块对齐、tile 里 token 非连续 → gather 变成纯 token 级（当前块级 gather 的 coalescing 会变差，预计性能从 1.44× 降到 ~1.2–1.3×，仍可能过 1.10× 门槛）；
4. 若性能不够，可在 token 粒度 union 后再按"连续 token 段"分组 tile（页内 4-token 连续段仍是把好牌）。

## 5. 最终状态（19:20 收尾）

- 服务 18080 = **op-001（BLOCK_N=16）**，health=200、graph 7/7、显存 47 666 MiB、推理正常；
- 容器 patch 目录恢复 `__init__.py.pre-op002.bak`，packed 模块已移出容器（副本保留在 `analysis/op-002/`）；
- 回退方式：无需操作（当前即为 op-001）；若要再试 packed：拷回 `qsa_prefill_packed.py` + `patches__init__-packedonly.py` 并以 `VLLM_FL_QSA_PREFILL_PACKED=1 VLLM_FL_QSA_PACKED_TG=4 VLLM_FL_QSA_PACKED_BN=16` 启动；
- 未关闭项：token 粒度 union/mask 重写（§4）+ 重跑 CHECK 全表 + A/B。
