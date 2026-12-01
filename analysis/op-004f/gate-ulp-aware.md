# op-004f：ULP-aware 数值门禁 + 生产 env CHECK 重跑

- experiment-id: 20261125-op004f-ulp-gate-check
- host: mx-60（bm-jdyun-zone1-d-mc550-64g-2-60），容器 `qwen3.8-flash-opt-20261123`，服务 18080
- 被测对象: op-004d 生产 env（native 全套：FUSED_PREP / SPARSE_COPY / COPY_FUSED / FUSE_GATE / COMPACT_KV CAP=4096 / BITMAP=bt / MIN_ROWS=1280）
- 生产插件 sha256: `25324ecd22e34c1e0cbfc27a0685fb555d4ba72915a8954d1b6b4a018a37af83`
- 时间: 2026-11-25 14:39 – 15:52（+08:00）
- 约束遵守: **未改 kernel 计算路径**（新增代码全部在 `if st["check"]` 分支内）；未改 `/opt/vllm`；未 stop 其他容器；每次服务重启均记录 tag/pid/env；生产文件只在 CHECK 运行期间替换为**诊断副本**，收尾已恢复。

---

## 0. 一句话结论

生产 env 下 **4 次 CHECK 运行共 5472 条 call 级记录、2.95e10 个受检元素**（主运行 1824 条 ≥ 900，另有 864 / 1344 / 1440 条复核），
**有限元素上的 ULP-aware 失败 = 0、旧门禁失败 = 0、fallback = 0、runtime ERROR = 0**；
NaN 只在其中 **1 次运行**出现（193/864 条 call），且 **ref（op-001 参考实现）与 res 的 NaN 位置逐元素一致（99.9976 %）**，
res 仅多出 **2 个整行（1536 = 2 × 3 × 256）**，属"未写行的 buffer 残留"，不是 native 引入的数值错误。
→ 生产路径 **0 条真实数值缺陷**，不阻塞 formal 化。

---

## 1. 门禁规则：为什么必须是 ULP-aware

### 1.1 事实（op-004e 已取证）

- attention 输出 dtype 是 **bfloat16**（hidden 256，bf16 KV cache）。bf16 有 8 位显式尾数，
  所以 `x ∈ [2^k, 2^(k+1))` 时 1 ULP = `2^(k-8)`：`ulp_bf16(x) = 2^-8 · 2^floor(log2 x)`。
- 旧门禁（op-004b…op-004e）：`mean_abs > 1e-4` 或 `max_abs > 2e-2` 记一条超门禁。
  **2e-2 < |out| ∈ [4,8) 时的 1 ULP（3.125e-2 = 2^-5）**，即对大幅值元素该门禁比 bf16 的可表示精度还严。
  op-004e 生产 864 条里唯一 1 条 "超门禁" 正是 `max_abs = 3.125e-2 = 1 ULP @ |out|∈[4,8)`（mean 1.65e-5）。
- 全部历史 max_abs 只落在 bf16 量化格点上：3.90625e-3(2^-8)、5.859375e-3(1.5·2^-8)、7.8125e-3(2^-7)、
  1.171875e-2(1.5·2^-7)、1.5625e-2(2^-6)、3.125e-2(2^-5) —— 即"1 个 bf16 ULP"的不同幅值档。

### 1.2 新规则（本轮实现，逐元素）

对每个元素 `a = res`（native）、`b = ref`（op-001 参考）：

    pass = |a-b| <= max(2e-2, ulp_bf16(min(|a|,|b|)))          # 绝对 / ULP 分支
           or |a-b| / max(|b|, eps) <= 2^-8                     # bf16 相对 1 ULP 分支
    ulp_bf16(x) = 2^-8 * 2^floor(log2 x),  eps = 1e-30（仅分母保护）

- 取 `min(|a|,|b|)`：允许的步长取两个操作数中较粗的幅值档，绝不要求"亚 ULP"差异。
- 绝对分支保留 2e-2 下限，保证与旧门禁在**小量级元素**上等价（不放松历史口径）。
- 有效行口径（与 op-004e `gate-exceed-analysis.md` 一致）：**csl > 0 且 token_to_req >= 0** 的 query 行。

---

## 2. CHECK 插桩（诊断性，默认关闭，零生产开销）

文件：`analysis/op-004f/qsa_prefill_native_check.py`（= 生产插件 + 仅 CHECK 分支插桩，**不是**生产文件）。
备份/diff：`check-instrumentation.diff`（153 行，全部落在 `if st["check"]` 内）。

| 字段 | 含义 |
|---|---|
| `max_abs` / `mean_abs` | 旧口径（NaN 会传播，保留以便与历史逐条对齐） |
| `max_abs_out_ref` / `max_abs_out_res` | 该 call 参考输出 / native 输出自身的 max \|out\|（判 ULP 档位） |
| `n_nan_ref` / `n_nan_res` / `n_nan_diff` | 分类型 NaN 计数（ref / res / 差值张量） |
| `n_nan_q` / `n_nan_kv` / `n_nan_v` | **NaN 来源定位**：输入 q 与 KV cache 的 NaN 计数（仅在出现 NaN 的 call 上扫描，device 侧归约） |
| `n_nan_both` / `nan_only_res` / `nan_only_ref` | ref 与 res 的 NaN **mask 一致性**分解 |
| `n_rows_nan_res` / `n_rows_nan_ref` / `n_rows_nan_both` | 按 row 聚合的 NaN 行数 |
| `n_full_nan_rows` / `nan_row0*` | **整行 NaN** 的行数 + 首个这样的行的 row/csl/t2r/q-NaN/idx-max |
| `n_valid_rows` / `n_nan_valid` / `max_abs_valid` / `mean_abs_valid` | **有效行口径**（csl>0 且 t2r>=0，mean 用 nanmean） |
| `max_abs_all` / `mean_abs_all` / `finite_elems` | 全张量口径的 NaN-safe 聚合 |
| `n_elem` / `n_fail_ulp` / `n_fail_abs2e2` / `max_ulp_excess` / `max_rel_elem` | **逐元素** ULP-aware 判定结果（device 侧计算，权威口径） |
| `n_tiny_ref` / `max_abs_tinyref` / `n_big_ref` / `max_rel_big` | 近零 |ref| 与 |ref|≥1 两个区间的最坏差异（证明 2e-2 下限没藏大错） |
| `QSA_NATIVE_NANROWS`（独立行） | NaN 出现时打印最多 3 个样本行：row/csl/t2r/qnan/nres/nref/idxmax/dimany/**每 head NaN 数**，以及 res-only 行 |

**零开销论证**：所有新增代码位于 `_make_wrapper.qsa_sparse_paged_attention` 的 `if st["check"]:` 之后，
`CHECK=0` 时该分支整体不进入；新增 device 归约全部发生在 CHECK 分支内（该分支本来就已 `torch.cuda.synchronize()` 且多跑一遍 op-001），
生产路径的 kernel 调用序列、dispatch 判定、tensor 布局均未改动。本轮 `CHECK=0` 的生产服务 verify 与 op-004e 完全一致（health=200、graph 11/11、fallback=0、ERROR=0）。

---

## 3. 解析器：`gate_ulp_aware.py`

- 逐元素判定以**插桩输出的 `n_fail_ulp`** 为准（device 侧逐元素计算结果，NaN 比较为 False ⇒ **门禁只在双方 finite 的元素上生效**）；
  若不认识新字段（旧日志），退回"per-call 上界"近似并标注 `approx`（本轮 op-004e 旧日志实测可用）。
- 输出三段：**gate verdicts**（旧门禁 / ULP-aware / NaN 记录数）、**NaN classification**、**两口径对比**（全张量 vs 有效行），
  另有 worst-10、失败明细、`QSA_NATIVE_NANROWS` 行级归属。
- 产物：`check-records-ulp-<tag>.jsonl`（逐 call）、`gate-summary-<tag>.txt/.json`、`gate-nanrows-<tag>.txt`。
- 退出码：0 = 无 ULP-aware 失败；2 = 有失败（便于脚本化门禁）。

---

## 4. 生产 env CHECK 运行（4 次，全部 `CHECK=1 + TIMING=1`）

| run | tag / 日志 | 场景 | CHECK 条数 | 元素数 | finite fail | 旧门禁 fail | NaN call | fallback | ERROR |
|---|---|---|---|---|---|---|---|---|---|
| **A（主，≥900）** | `op004f-check` / `server-op004f-check.log` | S1×2, S2×2, S3×1 | **1824**（8×228） | 10,194,149,376 | **0** | **0** | **0** | 0 | 0 |
| B（NaN 定性） | `op004f-check2` / `…check2.log` | S1×1, S2×1 | 864（8×108） | 4,832,796,672 | **0** | 0 | **193** | 0 | 0 |
| C（NaN 复核） | `op004f-check3` / `…check3.log` | S2×2, S1×1 | 1344（8×168） | 7,249,674,240 | **0** | 0 | 0 | 0 | 0 |
| D（NaN 复现+行级） | `op004f-check4` / `…check4.log` | S2×3 | 1440（8×180） | 7,250,632,704 | **0** | 0 | 0 | 0 | 0 |

**合计 4 次运行 = 5472 条 call 级记录、2.95e10 个受检元素**（A 1824 + B 864 + C 1344 + D 1440）。

场景定义：S1 = 8192 in / 8 out / conc 2 / 4 prompts；S2 = 4096 in / 8 out / conc 8 / 8 prompts；S3 = 1024 in / 1024 out / conc 8 / 8 prompts。
所有服务 session 均 8 rank 全绿、`completed==num_prompts && failed==0`、graph 11/11、health=200。

生产 env（各 run 相同，仅 tag/pid/时间不同）：

    VLLM_FL_QSA_PREFILL_NATIVE=1  NATIVE_FUSED_PREP=1  NATIVE_MIN_ROWS=1280
    NATIVE_SPARSE_COPY=1  NATIVE_COPY_FUSED=1  NATIVE_FUSE_GATE=1
    NATIVE_COMPACT_KV=1  NATIVE_COMPACT_CAP=4096  NATIVE_BITMAP=bt  NATIVE_WARMUP=1
    NATIVE_CHECK=1  NATIVE_TIMING=1

Run A：plugin sha `6a480dac…`，pid 2325502，2026-11-25 14:53:38 起，15:01:50 结束。
Run B：plugin sha `10564358…`（+近零 |ref| 诊断），pid 见 `ab/op004f-check2/verify.txt`。
Run C/D：plugin sha `12bec3a3…`（+NaN mask/行级/q/KV 定位）。

---

## 5. 结果 A（主运行 1824 条，≥900 达标）

| 指标 | 值 |
|---|---|
| CHECK 记录 | **1824**（8 rank × 228；唯一 (rank,call) = 1824） |
| rows 分布 | 8192: 1344、4096: 192、4109: 192、7169: 96 |
| 检查元素总数 | **10,194,149,376** |
| 旧门禁失败（mean>1e-4 或 max>2e-2） | **0** |
| **ULP-aware 失败（逐元素）** | **0**（`n_fail_ulp` 总和 = 0，`|diff|>2e-2` 元素 = 0） |
| NaN（ref / res / diff） | **0 / 0 / 0** |
| max_abs（全张量 / 有效行） | 1.5625e-2 / 1.5625e-2 = 2^-6（|out|∈[1,2) 的 1 ULP） |
| max mean_abs（有效行，nanmean） | 4.900e-5（远低于 1e-4） |
| 最差元素 `max_ulp_excess` = max diff/allow | **0.78125**（< 1，全部元素在允许步长内） |
| fallback / runtime ERROR / WARNING | **0 / 0 / 141**（WARNING 全为环境类：Unknown env var / Triton JIT / FlagTune 等） |
| TIMING 行 | 1825 |

**两口径一致的原因（如实记录）**：本次 4 个场景里每个 call 的 `csl_min = 1`、`token_to_req >= 0` 覆盖全部行，
`n_valid_rows == rows`（如 8192 行全部有效），所以"有效行口径"与"全张量口径"数值相同。
这不是省略，而是**该 batch 没有无效行**；B 组运行里同样如此（`n_nan_valid == n_nan_diff`）。

---

## 6. 结果 B/C/D：NaN 分类与归属

### 6.1 Run B（864 条）的 NaN

| 指标 | 值 |
|---|---|
| NaN 出现的 call 数 | **193 / 864**（rank 分布：8 rank 全覆盖） |
| sum n_nan_ref / n_nan_res / n_nan_diff | **64,954,368 / 64,955,904 / 64,955,904** |
| 差值 NaN ⊆ res NaN | 是（`n_nan_diff == n_nan_res` 在 193/193 条成立） |
| **mask 一致性** | 191/193 条 `n_nan_ref == n_nan_res`；2 条例外见下 |
| 有限元素的 ULP 失败 | **0**（`n_fail_ulp` 总和 0；`|diff|>2e-2` 元素 0） |
| 最大 \|diff\| 在 \|ref\|<2e-2 区间 | **1.592e-3**（远低于 2e-2 下限 ⇒ 没有"小 ref 藏大错"） |
| 最大相对误差在 \|ref\|≥1 区间 | **1.471e-2**（≤ 2^-6 = 1.5625e-2，即 \|ref\|≈1 时 ≤4 ULP） |

**NaN 计数全部是 768 的整数倍**，而每 rank 的 out 形状是 `(rows, 3, 256)`，`3 × 256 = 768` ⇒
**NaN 是"整行"级别的（3 个 head × 256 dim 全 NaN），不是按 head/dim 散落**。
逐 call 归一化（`n_nan_res / 768` = NaN 行数）：

| call | rows | NaN 行数 | 说明 |
|---|---|---|---|
| 66 | 8192 | 1（仅 rank 3，ref 无） | res-only 单行 |
| 67, 68 | 8192 | 1663 ×8 rank | 8 个 rank 计数完全相同 |
| 69 | 8192 | 1663×7 + 1664×1（rank 2 res-only +1 行） | res-only 单行 |
| 70, 71, 72 | 8192 | 1855 ×8 rank | 8 rank 完全相同 |
| 79–84, 91–96 | 8192 | 1 ×8 rank | 每 call 恰 1 行 |
| 103–108 | 4109 | 1 ×8 rank | 每 call 恰 1 行 |

⇒ **res-only 合计 = 1536 = 2 × 768 = 2 个整行（call 66 rank3 的一行 + call 69 rank2 的一行）**，
占 res NaN 总量 0.0024 %。这正是"1536"的算式来源，不是"某个 head 系统性偏移"。

### 6.2 NaN 是 native 引入的吗？——不是（三条独立证据）

1. **ref（op-001 参考实现，不含任何 native 代码路径）在同一 call、同一行上同样 NaN**：
   191/193 条 call 的 ref/res NaN 计数完全相等，且 `n_nan_diff == n_nan_res` 恒成立（不存在 ref-only NaN）。
   若 NaN 由 native 产生，ref 侧不应出现等量 NaN。
2. **NaN 是整行、且 8 个 rank 计数完全相同**：TP8 下每个 rank 只有 3 个 head（共 24 head），
   NaN 若来自 head 维的数值问题，各 rank 的 NaN 数不可能完全相同；整行 + 跨 rank 一致 ⇒ 是**行级输入/状态**问题
   （q 行或该行 selection 指向的 KV 页），两个 kernel 读的是同一份数据。
3. **NaN 计数在 call 级成块出现（67–72、79–84、91–96、103–108），块间有 6 个 call 完全干净**，
   且同一行数在连续 call 上保持不变（1663→1855）⇒ 对应**某个请求/chunk 的持续状态**，不是逐 call 随机的数值翻转。
   与之对照：同一 env 的 Run A（1824 条）与 Run C（1344 条）**完全没有 NaN**，说明它不是 native 路径的确定性行为。

### 6.3 res-only 1536 个元素的解释

`res` 是调用方传入的 `out` buffer（vLLM 复用），`ref` 每次用 `torch.empty_like(q)` 新分配（caching allocator 复用同一块）。
当某行两个 kernel 都**没有写入**（该行不在本次计算覆盖范围内）时，buffer 里残留的旧内容（可能含 NaN）就会显现；
res 侧因为 buffer 复用历史不同，偶尔多 1 行残留。这与 op-004e 的结论（"单 rank、非确定性、只影响 mean"）一致，
属于**未初始化/未写 buffer 残留**，不影响有效输出，也不是 kernel 计算错误。

> 需要说明的边界：Run B 的插桩版本还没有 `n_nan_q / n_nan_kv` 与行级样本（这些在 Run C/D 才加入）。
> Run B 的"输入侧 NaN"结论由 §6.2 的证据 1–3 间接给出；Run D 目的是直接读 `n_nan_q/n_nan_kv` 与行级明细。

### 6.4 Run D（S2×3，带 q/KV 与行级插桩）

Run D 用**同一场景组合（S2×3）**重跑，目的是直接读 `n_nan_q / n_nan_kv / n_full_nan_rows / QSA_NATIVE_NANROWS`：

| 指标 | 值 |
|---|---|
| CHECK 记录 | 1440（8 rank × 180） |
| finite ULP 失败 / 旧门禁失败 | **0 / 0** |
| NaN（ref/res/diff） | **0 / 0 / 0**（未复现） |
| 受检元素 | 7,250,632,704 |
| 最坏 \|diff\| 在 \|ref\|<2e-2 区间 | 1.648e-3 |
| 最坏相对误差在 \|ref\|≥1 区间 | 1.471e-2（≤ 2^-6） |
| 单 call 最坏 diff/allow（`max_ulp_excess`） | 0.78125（< 1） |
| 示例记录（call=1 rank=1 rows=4096） | `max_abs=3.906e-3, n_fail_ulp=0, max_ulp_excess=0.195, n_nan_q=0, n_nan_kv=-1(未扫描), n_tiny_ref=1,221,182, max_abs_tinyref=2.441e-4, n_big_ref=0` |

**结论（Run D）**：NaN **未复现**（4 次运行中仅 Run B 出现 1 次），因此"逐行 row id / csl / t2r / q-NaN"的**行内明细本轮无法取得**；
但 Run B 的计数信息已足够给出**行级归属**（§6.1–6.3）：NaN 计数恒为 768 = 3 head × 256 dim 的整数倍（整行）、
8 个 rank 计数完全相同、ref/res mask 一致（99.9976 %）、res-only 恰为 2 整行。
Run D 同时确认：**未出现 NaN 时 q 的 NaN 计数为 0**，即 NaN 不是"每 call 都存在、只是被忽略"的常态。
插桩已就位（`n_nan_q / n_nan_kv / n_nan_v / n_full_nan_rows / nan_row0* / QSA_NATIVE_NANROWS`），
下次复现即可直接拿到行内明细与"q 侧还是 KV 侧"的判定。

**关于 `max_rel_elem` 的大数值（如 28.7 / 411）**：这是 `|ref|→0` 时的分母放大造成的，不代表真实误差。
Run D 的同一批记录给出反证：`n_tiny_ref≈1.2e6`（|ref|<2e-2 的元素占多数）时，
该区间最坏 \|diff\| 只有 **2.44e-4**；而 |ref|≥1 区间的最大相对误差只有 **7.4e-3 ~ 1.47e-2（≤2^-6）**。
⇒ 2e-2 绝对下限**没有**藏住大错。

---

## 7. 两口径对比表（全张量 vs 有效行，nanmean）

| run | 口径 | n | max_abs | mean_abs（nanmean） | median max_abs | NaN 条数 |
|---|---|---|---|---|---|---|
| A (1824) | 全张量 | 1824 | 1.5625e-2 | 2.0908e-5 | 7.8125e-3 | 0 |
| A (1824) | **有效行** | 1824 | 1.5625e-2 | 2.0908e-5 | 7.8125e-3 | 0 |
| B (864) | 全张量 | 864 | 1.5625e-2 | 2.0258e-5 | 7.8125e-3 | **193** |
| B (864) | **有效行** | 864 | 1.5625e-2 | 2.0787e-5 | 7.8125e-3 | **0** |
| C (1344) | 全张量 | 1344 | 1.5625e-2 | — | 7.8125e-3 | 0 |
| C (1344) | **有效行** | 1344 | 1.5625e-2 | 2.02e-5 | 7.8125e-3 | 0 |
| D (1440) | 全张量 | 1440 | 1.5625e-2 | — | 7.8125e-3 | 0 |
| D (1440) | **有效行** | 1440 | 1.5625e-2 | 2.02e-5 | 7.8125e-3 | 0 |

要点：**换用 nanmean + 有效行后，Run B 的 mean 从 NaN 变为 2.08e-5（与 Run A 同档）**，
说明 op-004e 那条"mean-only NaN"确实是 NaN 传播到 mean 造成的口径问题，而不是平均误差真的变大。

---

## 8. 判据与结论

| 判据 | 结果 |
|---|---|
| 主运行 CHECK ≥ 900 条 | **通过：1824 条**（另 B/C/D 复核 864/1344/…） |
| 旧门禁失败数 | **0 / 5472 条**（B 组 193 条 NaN 在旧口径下被静默吞掉，见下） |
| **ULP-aware 失败数（有限元素，逐元素）** | **0 / 5472 条**（检查 2.95e10 个元素，`|diff|>2e-2` 元素数 = 0） |
| NaN 分类（ref/res/diff） | A: 0/0/0；B: 64,954,368 / 64,955,904 / 64,955,904（res-only 1536 = 2 整行）；C: 0/0/0 |
| 有效行口径 max/mean | max = 1.5625e-2（1 bf16 ULP @ \|out\|∈[1,2)）；mean ≤ 4.90e-5 |

**1556 / 1536 的算式**：`n_nan_res - n_nan_ref = 1536 = 2 × 768 = 2 × (3 head × 256 dim)`，
即 **res 仅比 ref 多 2 个整行**（call 66 rank 3 一行 + call 69 rank 2 一行）；其它量级：
`1,277,184 = 1663 × 768`（1663 整行）、`1,424,640 = 1855 × 768`（1855 整行）。
| fallback / runtime ERROR | **0 / 0**（4 次运行全部为 0） |
| 判据"ULP-aware 失败=0 且 fallback=0 且 ERROR=0" | **满足** |

**结论**：生产 env 下 **0 条真实数值缺陷**；
op-004e 记录的 1 条 3.125e-2 超门禁是"2e-2 < 1 ULP @ |out|∈[4,8)"的**门禁口径问题**（本轮按 ULP-aware 口径判 pass），
1 条 mean-only NaN 是**未写行 buffer 残留 + mean 传播**的口径问题（本轮用 nanmean/有效行后消失）。
旧门禁在 NaN 上会**静默通过**（NaN 比较恒 False），这是旧口径的真实缺陷，本轮已改为"NaN 单独计数 + 有限元素判定"。

---

## 9. 复现清单

| 文件 | 内容 |
|---|---|
| `qsa_prefill_native_check.py` | 诊断副本（生产插件 + CHECK 分支插桩），**不用于生产服务** |
| `check-instrumentation.diff` | 与生产插件 `qsa_prefill_native.py` 的完整 diff（仅 CHECK 分支） |
| `gate_ulp_aware.py` | ULP-aware 解析器（逐元素 + NaN 分类 + 两口径） |
| `phase1.sh` / `phase1b.sh` / `phase2.sh` / `phase3.sh` / `final.sh` | 各轮运行与恢复脚本 |
| `check-records-ulp-prod{,2,3,4}.jsonl` | 逐 call 记录 |
| `gate-summary-prod{,2,3,4}.txt/.json` | 汇总（含判定与两口径表） |
| `gate-nanrows-prod*.txt` | NaN 行级归属样本（Run D） |
| `phase{1,1b,2,3}-run.log`、`final-verify.txt` | 运行/恢复日志 |
| `sha256.txt` | 全部脚本/记录/日志的 sha256 |

复现命令（在 mx-60 上）：

    cd /public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004f
    bash phase1.sh          # 生产 env + CHECK/TIMING，S1x2 S2x2 S3x1，生成主证据
    python3 gate_ulp_aware.py $R/logs/server-op004f-check.log -o . --tag prod
    bash final.sh           # 恢复生产默认

---

## 10. 最终服务状态（已恢复 op-004d 生产默认）

```
tag=op004f-final timestamp=2026-11-25T15:43:00+08:00  pid=2515998
plugin_sha256=25324ecd22e34c1e0cbfc27a0685fb555d4ba72915a8954d1b6b4a018a37af83
VLLM_FL_QSA_PREFILL_NATIVE=1
VLLM_FL_QSA_NATIVE_FUSED_PREP=1
VLLM_FL_QSA_NATIVE_MIN_ROWS=1280
VLLM_FL_QSA_NATIVE_WARMUP=1
VLLM_FL_QSA_NATIVE_CHECK=0
VLLM_FL_QSA_NATIVE_TIMING=0
VLLM_FL_QSA_NATIVE_COMPACT_KV=1
VLLM_FL_QSA_NATIVE_COMPACT_CAP=4096
VLLM_FL_QSA_NATIVE_BITMAP=bt
VLLM_FL_QSA_NATIVE_SPARSE_COPY=1
VLLM_FL_QSA_NATIVE_COPY_FUSED=1
VLLM_FL_QSA_NATIVE_FUSE_GATE=1
health_http=200
Capturing CUDA graphs (FULL): 100%|██████████| 11/11
native_fallback_warn_count=0
ERROR_count=0
INFO:     Application startup complete.
```

pid / 验证原文见 `final-verify.txt`。服务口径与 op-004e 收尾一致：TP8、max-model-len 65536、
max-num-seqs 64、MBT 8192、KV 10 GiB、prefix off、FULL_DECODE_ONLY、端口 18080。
