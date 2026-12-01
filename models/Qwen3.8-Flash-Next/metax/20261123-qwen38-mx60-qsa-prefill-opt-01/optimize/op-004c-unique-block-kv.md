# op-004c：native QSA 的 unique-block KV 压缩 + 页表改写（**已保留**）

experiment-id: 20261124-op004c-compact-kv；归属 `operator/improve`（数据搬运/页表）；父记录 `op-004b-native-prep-kernel.md`。
日期：2026-11-24。远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004c/`。

## 1. 结论

按页表只搬被引用物理 block 后：**rows=8192 native total 11.83 → 4.632 ms**（目标 ≤5.0 通过），
copy **7.645 → 0.217 ms**（n_unique 中位 43/2056）；对 op-001 20.924 ms = **4.52×**。
服务 A/B 保留 compact（默认开）；S2 TTFT **5933.2 → 2703.9 ms（−54.3%）**、output tok/s **+79%**。

## 2. 实现（plugin `qsa_prefill_native.py`，env `VLLM_FL_QSA_NATIVE_COMPACT_KV`，默认 1）

1. 从 prep 的 `page_table`（vpid=phys*100+off）取引用物理 block，用**位图**（bt 模式）统计并小前缀和得 `compact_idx[nblk]`；
2. 页表改写 `new_vpid = compact_idx[phys]*100 + off`；
3. 只搬引用 block：K `k_cache[:, :, 0, :]`、V `as_strided(+256)` 用 **Triton copy kernel** 拷贝到连续 `[n_unique*100,4,1,256]`；
4. 多请求/mixed 取并集；`n_unique > NATIVE_COMPACT_CAP(4096)` 或异常回退整 cache copy；buffer 按 capacity 预分配复用。

**两个关键坑（本轮修复，均有数据）**：
- 服务内 `torch.index_select` 稳定 **78 ms**（微基准 0.31 ms）→ 改 Triton copy kernel **0.15–0.32 ms**；
- `nu.item()` 设备同步每 forward 触发 **42 次**、打断 prefill → 改 capacity 预分配 buffer + nu 留 device，**零 host 同步**。

## 3. per-call（服务内，torch Event）与数值

| rows | native total | 其中 copy | op-001 | 比值 |
|---|---|---|---|---|
| **8192** | **4.632 ms** | 0.217 | 20.924 | **4.52×** |
| 4096 | 2.513 ms | — | 9.15 | 3.64× |
| 4109（mixed） | 2.368 ms | — | 9.32 | 3.88× |

- CHECK 607 条、**0 超门禁**（max_abs 1.5625e-2 = 1 bf16 ULP、max mean 4.515e-5）；fallback 0 / ERROR 0；
- 离线 compact vs 整 cache reshape **逐元素 max_abs = 0**（页表改写与拷贝语义等价）。

## 4. 服务 A/B（compact vs op-004b 整 cache copy）

| 场景 | 指标 | compact | op-004b native | Δ |
|---|---|---|---|---|
| S2 4096/8 c8 n8 | mean TTFT | **2703.9 ms**（四轮 2704–2751，极稳） | 5933.2 ms | **−54.3%** |
| S2 | output tok/s | 15.2 | 8.45 | **+79%** |
| S1 8192/8 c2 n4 | mean TTFT | 双峰 **1392.9 / 3631 / 3964 / 4330** | 1516.4 | 最好轮 **−8.1%**；双峰抖动未定 |
| S3 | TPOT | 33.5 ms（仅 2 轮、n=4，不可直接与 op-004b 的 42.70/n=8 比） | 42.70 | 待补测 |

- `numeric_match_bn16=True`、fallback warn 0、ERROR 0、graph 11/11、health=200。

## 5. 当前服务

pid 1673411；env：`VLLM_FL_QSA_PREFILL_NATIVE=1 / NATIVE_FUSED_PREP=1 / NATIVE_COMPACT_KV=1 / NATIVE_COMPACT_CAP=4096 /
NATIVE_BITMAP=bt / MIN_ROWS=512 / WARMUP=1 / CHECK=0 / TIMING=0`（A1 同参 TP8/MBT8192/seqs64/KV 10 GiB）。
启动脚本 `analysis/op-004c/run_final.sh`；插件 sha256 `78a3e91b…`（diff 461 行）。
回退：`VLLM_FL_QSA_NATIVE_COMPACT_KV=0`（回 op-004b 整 cache copy）、或全 unset（回 A1）。

## 6. 未关闭

1. **S1 双峰抖动**（1392.9 / 3631 / 3964 / 4330）需安静窗口复测；op-004b 当日同样双峰，疑宿主/邻任务干扰。
2. CHECK 607 < 期望 900（call 覆盖不足）；S3 只有 2 轮且 n=4，需按原 n=8 补测。
3. S4（conc16/32 throughput）与 fp8 KV+ps4 未测。
4. `NATIVE_COMPACT_CAP=4096` 与回退阈值的关系需在更大并发（seqs64 满载）下验证。
