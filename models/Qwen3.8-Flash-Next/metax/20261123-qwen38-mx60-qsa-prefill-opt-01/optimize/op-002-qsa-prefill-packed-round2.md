# op-002 修复轮记录：bitmap 去重 + 真实 chunk2 校验 + 服务 A/B 崩溃（第 2 轮）

状态：数值通过、性能 2.15×，但**服务 A/B 触发 illegal memory access → 已回退 op-001**；崩溃定位轮进行中。
远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-002/`（`op-002-fix-round.md`、`ab-aborted-engine-crash/`、`check-service-fixed.log`）。

## 1. 根因硬证据（顺序假设不成立）

真实 chunk2（probe 跳过前 12 个 call，抓到 call012–014、rows=2048）：
**99.85% 的行不是 token 升序**（row1024 前 20 个 token：0,1,2,3,16,17,18,19,32,…）。
即选择串按 indexer **打分排名**展开（`block_indices[rank]*4 + offset`），chunk1 因为是前缀才"看起来升序"。

## 2. 修复：与顺序无关的块号 bitmap

- prep 改为 per-row bitmap + shared seen bitmap：`atomic_or` 返回旧值判断是否首次置位，`atomic_add+cumsum` 分槽，行间 barrier；
- bitmap 525 words/行（16800 bit，覆盖 168*400/4 块），scratch ≈4.3 MB/调用；
- 主 kernel / smem（32 768 B）/ env 开关 / decode 回落均未改动。

## 3. 数值（全部通过）

| 用例 | 结果 |
|---|---|
| 合成**非升序**（randperm 打乱块序）× rows {8,64,512,1029,2048} × 单/多请求 | max_abs ≤ **3.05e-5**（升序对照 = 0.0） |
| 真实 chunk2 索引 rows=2048 | max_abs **1.37e-4**、mean_abs 8.7e-7、n_bad=0 |
| 服务内 CHECK（S1+S2，97 条） | chunk1 **12/12 bit-exact**；chunk2 首层 max_abs **1.95e-3**、mean 2.1e-6（mean/ref 7.3e-5）；**无一超过 2e-2** |

注：bf16 输出下"绝对 ≤1e-6"不可达（0.03 量级 1 ulp≈2.3e-4），实测 1–2 ulp 属正常舍入差异。

## 4. 性能（2048-token chunk，同条件 microbench）

| 配置 | median | 相对 op-001 |
|---|---|---|
| op-001（BM16/BN16/w2） | 6.217 ms | 1.00× |
| packed bitmap（TG=8/BN16/w2） | **2.896 ms** | **2.15×** |

## 5. 服务 A/B：崩溃（无效结果已隔离）

- packed=1 启动正常：patch 10 进程生效、graph 7/7、显存 47 666 MiB、health 200。
- S1 warmup 的 **chunk2 步**：`Worker_TP2: CUDA error: an illegal memory access` → engine 崩，completed=0/failed=4。
- CHECK 模式（同代码）能跑完，但每 worker 仅 13 次 packed 调用，覆盖不全。
- 已排除 union 越界（真实组 union max 940 « MAX_UNION 4104）。
- 剩余候选：多请求批型下 gs/gz 与行不匹配、bitmap block 上界、`out=` 直写路径、scratch 生命周期。
- 崩溃证据：`analysis/op-002/ab-aborted-engine-crash/`（**不得作为 A/B 结果引用**）。

## 6. Phase A 乐观值修正（重要）

真实 chunk2 的 union/自身：**TG2 1.174 / TG4 1.321 / TG8 1.420 / TG16 1.475**（chunk1 仅 1.006）→
TG=8 不是最优，下一轮需在 **TG=2/4** 上重扫（K/V 摊薄收益 vs union 膨胀 vs 波数）。

## 7. 当前状态与后续

- 18080 = **op-001（BN16）**，health=200、graph 7/7、47 928 MiB、推理正常；容器 patch 目录已恢复（`__init__.py.pre-op002.bak`），packed/probe 模块已移出容器（副本在远端 analysis/op-002/）。
- 崩溃定位轮（进行中）：enforce_eager + `CUDA_LAUNCH_BLOCKING=1` 复现 → 边界守卫与 fail-safe（越界/超限自动回落 op-001）→ TG=2/4 重扫 → 全量 CHECK → A/B。
- 若崩溃无法在预算内稳定收敛：保留"数值正确 + 2.15× 单点"的证据，packed 留在离线实现，服务继续用 op-001。
