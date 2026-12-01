# op-002：QSA prefill 结构级 packed kernel（V4）— 计划与契约

状态：in_progress（实现中，2026-11-23 起）。归属：`operator/improve`。
父记录：`../README.md`；前序：`op-001-qsa-splitk-blockn16.md`（已接受保留，prefill BLOCK_N=16，6.34 ms vs 65.86 ms）。

## 1. 动机（op-001 后残留的结构性浪费）

op-001 已把该 kernel 从 65.86 ms 降到 6.34 ms，但每 rank 每层只有 3 个 Q head（`GROUP_SIZE=3`），
MACA MMA 的 M 维最小 16 → 每个 program 只有 3/16 = 18.75% 有效 M 行，Q@K、P@V 有 5.33× 填充废算；
且每个 query token 独立重读自己的 K/V（逻辑冗余约 524×）。

V4 核心：把**相邻 TG 个 token × 3 head** 打包进 M 维（TG=8 → M=24，补到 32，利用率 75%），
同组 query 共享同一份 K/V tile，用**逐 query 选择掩码**保证每个 query 仍只在自己选择集上 softmax。

## 2. 语义契约（必须保持）

- 与 host 函数 `qsa_sparse_paged_attention` 输入/输出完全一致：q `[rows,3,256]` bf16、
  paged k/v `[blocks,400,1,256]`、logical_indices `[rows,2052]`（升序 + 末列 valid_count）、
  block_table `[32,168]` int32、token_to_req、output_gate；
- 每行 softmax 只在自身选择集；输出 = bf16 舍入 × sigmoid(gate)；
- 仅在 prefill/verify（`use_prefill_config` 且单 split）路径替换，decode 不进入；
- `VLLM_FL_QSA_PREFILL_PACKED=1` 才启用（默认 0 = op-001 路径），异常自动 fallback。

## 3. 分阶段门禁

| 阶段 | 内容 | 通过条件 |
|---|---|---|
| A 可行性探针 | 真实 `logical_indices` 上统计相邻 TG token 的 union/自身、extras、掩码密度 | TG=8 时 union/自身 ≤1.15、掩码覆盖 ≥0.85 |
| B 实现 | prep kernel（union+掩码）+ 主 kernel（packed M、共享 K/V、online softmax） | 编译通过、smem ≤65536、M/N ≥16 |
| C 数值 | 合成 oracle + **12 个 QSA 层逐层 oracle（真实权重）** | max_abs ≤2e-2；固定 prompt 端到端一致或分叉可解释 |
| D 性能 | microbench（TG=4/8/16 × BLOCK_N 16/32）→ ≥10% 快于 op-001 才进服务 | microbench ≥10%；S3 TPOT 退化 ≤2% |

## 4. 风险

- union 去重是正确性前提（重复项会重复计入 softmax）；
- TG 组须同 request（`token_to_req` 相同），尾组 mask 兜底；
- 打包后 grid 变少（2048/TG），AP 数接近 100 时只有 2–3 波，尾部风险；
- 掩码若退化为逐 (query,candidate) 二分会吃掉收益 → 预计算 bit/uint8 mask。
