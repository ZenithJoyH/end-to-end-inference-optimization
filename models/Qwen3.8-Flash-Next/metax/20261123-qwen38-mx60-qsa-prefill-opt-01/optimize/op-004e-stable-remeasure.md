# op-004e：干净窗口稳定复测（S1/S2/S3 ×5 + S4 + 全量 CHECK）— 完成

experiment-id: 20261125-op004e-stable；归属 diagnostic/measurement（无代码改动）；父记录 op-004d-fuse-and-s4.md。
日期：2026-11-25。远端：analysis/op-004e/。

## 1. 窗口洁净度

- host load 空闲基线 ≈8.2，vmstat 95–97% idle；GPU 仅本服务 8 worker，无外部容器占用；
- 测量期间 load 12.8–36.1 全部由被测服务自身抬高，未发现外部干扰；本服务测量前无 ERROR/fallback。

## 2. 数值 CHECK（两套路径分开列，不合并口径）

| 项 | Phase 1（compact 路径：SPARSE_COPY=0/MIN_ROWS=512） | Phase 1b（完整生产 env：SPARSE_COPY=1/COPY_FUSED=1/FUSE_GATE=1/MIN_ROWS=1280/CAP=4096/bt） |
|---|---|---|
| CHECK 条数 | 1632（8 rank×204） | 864（S1 384 + S2 480，8 rank 全覆盖） |
| 超门禁（max>2e-2） | 0 | 1（call=26 rank=7，max_abs=3.125e-2、mean=1.65e-5） |
| mean-only NaN | 321 条（max_abs 均有限） | 1 条（call=72 rank=1，max_abs 有限） |
| fallback / runtime ERROR | 0 / 0 | 0 / 0 |
| max_abs 全局 | ≤1.5625e-2 | 3.125e-2（仅 1 条） |
| max mean_abs | ≤5.07e-5 | 5.22e-5 |

超门禁定性（gate-exceed-analysis.md，1728 条行级 CHECKX 复核）：
- 差异出现在有效行（csl>0、token_to_req>=0、q 有限），量级恒为 BF16 量化格点；
  3.125e-2 正是 |out|∈[4,8) 的 1 个 BF16 ULP（2^-5），而 max 门禁 2e-2 < 该 ULP；
- 未复现 3.125e-2（CHECKX max 1.5626e-2、超 2e-2 为 0）、未复现 NaN（0 条）、q 无非有限值；
- 历史 op-004d 的 1440 条全 ≤1.5625e-2 是因为样本中没有 |out|>=4；本轮首次出现大幅值输出 → 首次出现 3.125e-2。
=> 不宣称“生产路径 0 超门禁”；原始 1 条保留在 check-records-prod.jsonl。
按 ULP-aware 口径（max_abs <= max(2e-2, 1 ULP of max|out|) 或元素相对误差 <=2^-8）则为 0 条真实数值缺陷；
NaN 为单 rank、非确定、仅 mean，未复现，列为残余风险（建议 mean 改 nanmean + 有效行掩码）。

## 3. 无 profiler 稳定复测（A = op-004d native on；B = 同日 control native off；交错 5 轮）

| 场景 | 指标 | A 中位 [min,max] | A IQR/中位 | B 中位 | B IQR/中位 | A vs B |
|---|---|---|---|---|---|---|
| S1 8192/8 c2 n4 | TTFT mean | 2999.3 [2564.9,3152.6] | 8.6% | 3933.6 [2816.1,4421.4] | 20.7% | −23.8% |
| S1 | out tok/s | 4.42 [4.24,5.01] | 7.1% | 3.43 [2.96,4.51] | 20.2% | +28.7% |
| S2 4096/8 c8 n8 | TTFT mean | 2680.7 [2665.3,2683.9] | 0.6% | 3157.2 [3131.2,3178.1] | 0.9% | −15.1% |
| S2 | out tok/s | 15.38 [15.36,15.45] | 0.3% | 13.17 [13.11,13.24] | 0.5% | +16.8% |
| S3 1024/1024 c8 n8 | TPOT mean | 43.39 [42.69,43.83] | 1.4% | 43.87 [43.49,44.14] | 1.1% | −1.1% |
| S3 | out tok/s | 166.05 [163.76,172.11] | 1.2% | 161.81 | — | +2.6% |
| S4 1024/1024 c32 n32 | TPOT mean | 96.99 [95.57,106.08] | 5.4% | 97.43 [95.93,97.44] | 0.8% | −0.5% |
| S4 | out tok/s | 313.91 [276.41,316.15] | 6.3% | 308.00 [306.65,317.49] | 1.8% | +1.9% |

收敛结论：主/守护指标 IQR/中位 ≤8.6%，已收敛；方向与历史 A/B 一致（op-004b：S1 −11.1%、S2 −21.2%、S3 TPOT −1.65%）。
未收敛项：S3 TTFT 34.6%、S4 TTFT 42.4%（首 token/排队尖峰，S4 r1=9.92 s），属 TTFT 排队噪声、非吞吐问题；
S1 双峰本窗口未复现（A 单峰 2.56–3.15 s、B 2.82–4.42 s），且与 host load 无同轮对应。
0 无效轮 / 0 重试 / 0 ERROR；S4 每臂 3 轮，其余每臂 5 轮。

## 4. 最终服务

pid 2300325、health=200、graph 11/11、fallback 0、ERROR 0、plugin sha256 25324ecd…a37af83；
env = 生产默认（PREFILL_NATIVE=1 / FUSED_PREP=1 / MIN_ROWS=1280 / CHECK=0 / TIMING=0 /
COMPACT_KV=1 / CAP=4096 / BITMAP=bt / SPARSE_COPY=1 / COPY_FUSED=1 / FUSE_GATE=1），
TP8、65536、seqs 64、MBT 8192、KV 10 GiB、prefix off。

## 5. 对 formal 化的影响与建议

1. 门禁口径需先修订（否则 formal 会因 bf16 ULP 被判失败）：max_abs <= max(2e-2, 1 bf16 ULP of max|out|) 或元素相对误差 <=2^-8；mean 改 nanmean + 有效行掩码（csl>0 且 token_to_req>=0）。
2. 用修订口径重跑一次生产 CHECK（≥900 条），把“1 条超门禁/1 条 NaN”闭合为“0 真实缺陷 + 残余 NaN 风险”。
3. 性能基线可用本轮 A 臂中位数作为 scenario-entry（S1 2999/4.42、S2 2681/15.38、S3 43.39/166.05、S4 96.99/313.91）。
4. 契约漂移需修正：case README §2 冻结契约是 case 起点（MBT2048/seqs32），实际自 op-003 起为 MBT8192/seqs64；formal 前改成“当前服务契约 + 历史 contract”两栏。
5. 未做：文档同口径四场景（1K/4K/16K/64K、C64/N128）与正式精度（GPQA 198）。
