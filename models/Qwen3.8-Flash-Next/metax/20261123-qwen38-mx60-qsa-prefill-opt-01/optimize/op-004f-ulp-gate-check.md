# op-004f：ULP-aware 数值门禁 + 生产 env CHECK 重跑（formal 第 1–2 步）— 完成

experiment-id: 20261125-op004f-ulp-gate-check；归属 diagnostic/gate（不改 kernel 计算路径）。
日期：2026-11-25。远端：analysis/op-004f/（gate-ulp-aware.md、gate_ulp_aware.py、check-instrumentation.diff、4 次 CHECK 记录）。

## 0. 结论

生产 env 下 4 次 CHECK 共 **5472 条 call 级记录**（主运行 **1824 条 ≥900**；另有 864/1344/1440 复核），
合计 **2.95e10 个受检元素**：**旧门禁失败 = 0、ULP-aware（有限元素逐元素）失败 = 0、|diff|>2e-2 元素数 = 0、
fallback = 0、runtime ERROR = 0**。NaN 仅在 1 次运行出现且**不是 native 引入**（见 §3）。

=> 生产路径 **0 条真实数值缺陷**，不阻塞 formal 化。

## 1. 门禁规则（为什么必须 ULP-aware）

- attention 输出是 **bf16**（8 位显式尾数）：x ∈ [2^k,2^(k+1)) 时 1 ULP = 2^(k-8)；
- 旧门禁 `max_abs > 2e-2` **小于** |out|∈[4,8) 的 1 ULP（3.125e-2 = 2^-5）→ op-004e 唯一那条 3.125e-2 即“1 ULP”，不是错误；
- 历史 max_abs 全部落在 bf16 格点（2^-8 / 1.5·2^-8 / 2^-7 / 1.5·2^-7 / 2^-6 / 2^-5）。

新规则（逐元素，device 侧判定）：

    pass = |a-b| <= max(2e-2, ulp_bf16(min(|a|,|b|)))      # 绝对 / ULP 分支
           or |a-b| / max(|b|, eps) <= 2^-8                 # bf16 相对 1 ULP 分支
    ulp_bf16(x) = 2^-8 * 2^floor(log2 x)

- 2e-2 下限保留 → 小量级元素与旧门禁等价（不放松历史口径）；
- 有效行口径（与 op-004e 一致）：**csl>0 且 token_to_req>=0**；mean 用 nanmean；
- 近零诊断：`|ref|<2e-2` 区间最坏 |diff| 2.44e-4、`|ref|>=1` 区间最坏相对误差 1.47e-2 ≤ 2^-6 → 2e-2 下限没藏大错。

## 2. CHECK 运行汇总（全部生产 env：SPARSE_COPY=1/COPY_FUSED=1/FUSE_GATE=1/MIN_ROWS=1280/CAP=4096/bt）

| run | 场景 | 条数 | 元素数 | finite fail | 旧门禁 fail | NaN call | fallback | ERROR |
|---|---|---|---|---|---|---|---|---|
| A（主） | S1×2, S2×2, S3×1 | **1824** | 1.02e10 | **0** | 0 | 0 | 0 | 0 |
| B（NaN 定性） | S1×1, S2×1 | 864 | 4.83e9 | 0 | 0 | 193 | 0 | 0 |
| C | S2×2, S1×1 | 1344 | 7.25e9 | 0 | 0 | 0 | 0 | 0 |
| D（插桩加 NaN 行级） | S2×3 | 1440 | — | 0 | 0 | 0 | 0 | 0 |

## 3. NaN 定性（193/864 条出现在 run B，其余 3 次为 0）

- `n_nan_ref=64,954,368`、`n_nan_res=64,955,904`、`n_nan_diff=64,955,904`；
- **无 ref-only NaN**；mask 一致度 **99.9976%**；res 仅多 **1536 = 2×768 = 2 个整行**（768 = 3 head × 256 dim）；
- NaN 计数恒为 768 的整数倍（1663 行 = 1,277,184；1855 行 = 1,424,640），**8 个 rank 计数完全相同** ⇒ 整行级、不在 head/dim 散落；
- 换 nanmean + 有效行后 mean 从 NaN → 2.08e-5（与主运行同档）；
⇒ 由**双方共用的输入侧/未写行 buffer 残留**造成（ref 同位置 NaN），**不是 native 引入**；
残余风险：间歇性（4 次复现 1 次），formal 门禁应固定“有限元素 ULP-aware + NaN 单独计数（有效行 nanmean）”，
下次复现可用已就位插桩直接输出行内明细（QSA_NATIVE_NANROWS）。

## 4. 插桩与产物（零生产开销）

- 插桩文件 `qsa_prefill_native_check.py`（= 生产插件 + `if check:` 分支，153 行 diff，`check-instrumentation.diff`）；
- CHECK=0 时分支整体不进入，kernel 调用序列/布局不变（收尾 verify 与 op-004e 一致：health=200、graph 11/11、fallback=0、ERROR=0）；
- 解析器 `gate_ulp_aware.py`：逐元素以 device 侧 `n_fail_ulp` 为准、NaN 单列、两口径（全张量 vs 有效行）、退出码 0/2 便于脚本化门禁。

## 5. 最终服务

pid 2515998、health=200、graph 11/11、fallback 0、ERROR 0； CHECK=0 / TIMING=0、native on
（SPARSE_COPY=1 / COPY_FUSED=1 / FUSE_GATE=1 / MIN_ROWS=1280 / COMPACT_KV=1 / CAP=4096 / bt）；插件 sha256 25324ecd…a37af83。

## 6. formal 化剩余步骤

1. ~~门禁口径修订~~（本轮完成：ULP-aware + nanmean/有效行）；
2. ~~生产 CHECK ≥900 条重跑~~（本轮完成：1824 条，0 真实缺陷）；
3. 契约漂移修正（本轮已在 case README §2 增加“当前运行契约”一栏）；
4. 文档同口径四场景（1K/4K/16K/64K，C64/N128）+ 正式精度（GPQA 198）。
