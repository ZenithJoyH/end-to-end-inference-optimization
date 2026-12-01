# op-004b：native prep 单 Triton kernel + per-call 计时 + A/B（**已保留**）

experiment-id: 20261124-op004b-native-prep；归属 `operator/improve`（prep 融合）+ `operator/replace`（native attention 已保留）。
父记录：`op-004-native-paged-poc.md`。日期：2026-11-24。远端：`analysis/op-004b/`。

## 1. 结论（3 行）

1. **prep 融合达标**：单 Triton kernel，rows=8192 **0.2698 ms**（目标 ≤0.3 ms），比 op-004 的 torch prep 5.79 ms **快 21.5×**；与 torch prep **逐元素 0 diff**（3 个真实 call + 16 组合成用例）。
2. **per-call 计时找到真瓶颈**：native rows=8192 **11.83 ms vs op-001 20.86 ms = 1.76×**（判据 ≥20% 通过）；
   但 rows=4096 为 9.59 vs 9.15 = 0.95×。根因**不是 FA2**——服务内 KV cache 非连续
   （`(2056,400,1,256)` stride `(2611200,512,512,1)`，K/V 在 5.2 MB 对齐 block 内交错），4-token 虚拟页无法 view，
   只能 `reshape` **整 cache copy 842 MB/层 = 7.6 ms/层（与 rows 无关）**；FA2 本体比 op-001 快 **4.7–5.0×**。
   这推翻了 op-004 的"FA2 冷 HBM 失带宽"归因，也解释了它当时的 A/B 反转（当时每次调用都在偷偷 copy 整个 KV）。
3. **A/B PASS → 保留 native**（同日 control、各 3 轮中位数）。

## 2. prep kernel（fused）

- grid=(rows,)、BLOCK=2048 + TAIL=4、warps=4、**58 regs / 0 spill / 128 B smem**；
- 每行：载入 2051 列 → `valid=(j<vc)&(0<=tok<67200)&(tok&3==0)` → gather `block_table[req, tok//400]`
  → `vpid=page*100+(tok%400)//4` → `tl.cumsum(valid)` → scatter `page_table[row, slot]`，同时 `csl=sum(有效 token)`；
- 性能：rows 2048/4096/8192 = **0.0837 / 0.1467 / 0.2698 ms**（torch prep 1.5/2.9/5.79 ms）。

## 3. per-call GPU 计时（torch Event，无 profiler，8 rank 中位）

| rows | prep | **copy** | FA | **native** | **op-001** | op001/native | 去掉 copy 后 op001/FA |
|---|---|---|---|---|---|---|---|
| **8192** | 0.225 | **7.645** | 3.953 | **11.83** | **20.86** | **1.76×** | **4.99×** |
| 4096 | 0.121 | 7.695 | 1.776 | 9.59 | 9.15 | 0.95× | 4.82× |
| 4151（mixed） | 0.123 | 7.650 | 1.865 | 9.64 | 9.32 | 0.97× | 4.69× |

数值（CHECK 991 条 ≈123 call×8 rank）：0 超门禁；max_abs 1.5625e-2（1 bf16 ULP）、max mean 4.49e-5；fallback 0。

## 4. 服务 A/B（同日 control = A1 同参 native off；各 warmup + 3 轮交错）

| 场景 | 指标 | native | control | Δ |
|---|---|---|---|---|
| S1 8192/8 c2 n4 | mean TTFT | **1516.4 ms** | 1705.8 ms | **−11.1%**（p99 −11.8%） |
| S1 | output tok/s | 7.32 | 6.58 | **+11.3%** |
| S2 4096/8 c8 n8 | mean TTFT | **5933.2 ms** | 7525.8 ms | **−21.2%**（p99 −18.4%） |
| S2 | output tok/s | 8.45 | 6.94 | **+21.8%** |
| S3 1024/1024 c8 n8 | mean TPOT | **42.70 ms** | 43.42 ms | **−1.65%**（守护 ≤2% 通过） |

- 固定 prompt 数值 `numeric_match_bn16=True`；invalid 0、ERROR 0、graph 11/11、health=200。
- 噪声如实记录：同日 control 首轮冷启动偏差（S1-r1 4728 ms，r2/r3 ≈1690/1720），判定只用 3 轮中位数 + 方向一致性；
  S1 的 −11.1% 仅超门槛 1.1pp。

## 5. 当前服务（已保留 native）

A1 同参 + `VLLM_FL_QSA_PREFILL_NATIVE=1`、`VLLM_FL_QSA_NATIVE_FUSED_PREP=1`（CHECK/TIMING=0）；
graph 11/11、health=200、fallback 0、ERROR 0。启动脚本：`analysis/op-004b/launch_native_final.sh`。
回退：unset 这两个 env 即回到 A1（op-001 BN16 + op-003 warps2 + MBT8192/seqs64）。

## 6. 下一步（未实施，收益明确）

**按页表只搬被引用的物理 block**（S1 单请求 ≈21/2056 blocks ≈1%）：去掉 7.6 ms/层的整 cache reshape copy，
预期 native QSA 11.8 → **~4.2 ms**（对 op-001 ≈5×），可把 S1/S2 余量拉大、S4 转正；
需要 unique-block 压缩 + `phys→compact` 映射改写页表（下一个实验）。

## 7. 未关闭

S4（conc16 throughput）未测（单轮 ~3 min 超预算）；mixed 步仅 per-call 4151 行覆盖；fp8 KV + ps=4 未验证；
native 与 op-001 在 S2 的端到端差异大于 kernel 计时差（op-001 split-K 额外 launch/归约与 prep 串行化未拆分）。
