# 20261124-bge-reranker-ppu166-noprefix-prof-opt / optimize

<!-- e2e:summary:start -->

<!-- e2e:summary:end -->

## 当前进展

- 案例：BGE-reranker-v2-m3，PPU-166，单卡 TP1，graph PIECEWISE，prefix cache off，延迟优先。
- 已完成：源适配事实核验、独立优化容器复刻（image lineage verified / mount parity passed）、
  无 profiler 基线、steady-state profiling（热点算子+shape）、调度与后端两组实验、候选数值与性能复测。
- **当前候选（已定稿）：op-005 —— FlagGems ATen 的 include 白名单路径（原生配置实现）**。
  **plugin 原生平台配置** `thead.yaml` 的 `flagos_whitelist`（1812 个 `_FULL_CONFIG` 名，−8 GEMM）
  使 worker 调用 `flag_gems.only_enable(include=whitelist)`，实际注册 1085 个 ATen 算子
  （native `enable` 注册 1809 个）；**无自定义环境变量、无代码补丁**。
  R7d 最终稳态（warmup 2048 + 6 轮，取第 3–6 轮中位数）：**p50 214.8 ms、p99 279.0 ms、
  rps 238.0，6/6 轮稳定无 stall**；同轮 native all-on 对照 p50 247.1 ms（含一次 3.4 s stall）。
  d1024 p50 2081→**255 ms**、d2048 1850→**573 ms**；数值 max_abs_error 0.005952、排序 12/12；
  未设变量时回归与 baseline 一致（236.4 ms / 206.1 rps）。
- **语义更正（op-006 收口）**：该候选不是“只排除 GEMM”，实现上也不再依赖自定义 env/补丁（2026-11-25 原生化）。op-006 证明纯原生 blacklist（关 GEMM、
  index/to_copy、mapped G1–G8、unmapped 357 op）上限约 230 ms，均无法达到 215 ms；
  收益来自 include 白名单注册集合及其对派发/编译图构成的影响（编译产物 178→28 个 Triton kernel，
  缓存移植不迁移收益）。
- 前一代候选 op-002（全量 `USE_FLAGGEMS=0`，p50 209.8 / rps 243.8）保留为 **superseded** 与最简单回退。

## 实验索引

| 实验 | 方向 | 场景/阶段 | 主要变量 | 性能效果 | 正确性 | 决定 |
|---|---|---|---|---|---|---|
| [op-001-mnbt65536](op-001-mnbt65536.md) | framework/调度 | q64-d512-c64-n128 / mixed | max-num-batched-tokens 8192→65536 | 灾难退化（p50 13.2 s，rps 4.85） | 未测 | reverted |
| [op-002-vendor-gemm](op-002-vendor-gemm.md) | operator/replace | q64-d512-c64-n128 / mixed | USE_FLAGGEMS=0 | p50 -11.6%、p99 -7.4%、rps +18.6%；d1024 -88.5%、d2048 -69.3% | max_abs_err 0.005952，12/12 排序一致 | **superseded**（最快但改动面最宽，保留为回退） |
| [op-003-vendor-attribution](op-003-vendor-attribution.md) | operator/replace | 归因 | 2×2 消融（FlagGems ATen 层 × Plugin dispatch 层）+ GEMM-only 排除 | **归因完成**：ATen off/dispatch on = p50 209.8、rps 243.8；ATen on/dispatch off = 243.7、155.5（等于 baseline）。GEMM-only（ATen 层仅排除 8 个 GEMM 算子）= p50 216.9、rps 216.9，数值 0.005952、排序 12/12 | max_abs_err 0.005952，12/12 | resolved |
| [op-005-aten-gemm-narrow](op-005-aten-gemm-narrow.md) | operator/replace | include 白名单路径（原生配置） | `thead.yaml` 的 `flagos_whitelist`（1812 项，无 env/无补丁） | R7d 稳态 **p50 214.8 / p99 279.0 / rps 238.0**（6/6 轮无 stall）；原生配置复测 217.1 / 237.6；native 对照 247.1；d1024 -87.7%、d2048 -69.0% | max_abs_err 0.005952，12/12 | **retained（最终候选）** |
| [op-006-aten-small-ops](op-006-aten-small-ops.md) | operator/replace + 诊断 | 追剩余 ~13 ms / 归因 | 724 op 注册差分组（G1–G8 + 158 不可映射 base）、native 反向排除二分 R1–R7d、编译产物与缓存移植对比 | **全部算子级排除均无收益**：native 上限 ~230 ms；R7d 稳态 include 路径 214.8 vs native 247.1；编译产物 178→28 kernel，缓存移植不迁移收益 | — | **completed**（支撑 op-005 include 路径结论） |
| [op-004-mnbt4096](op-004-mnbt4096.md) | framework/调度 | q64-d512-c64-n128 | max-num-batched-tokens 8192→4096 | 启动即失败（参数非法） | — | failed |

## 瓶颈与证据

| 阶段 | 结论 | 证据 |
|---|---|---|
| Mixed（本模型唯一阶段） | 稳态 GPU-bound；14-seq step 的 54.3 ms kernel 中 GEMM 42.4 ms（78%）、attention 7.8 ms（14%）、gelu 2.7 ms（5%）、add+layer_norm 1.3 ms（2.4%）；CPU 侧 addmm self 80.6 ms/384 次（≈210 µs/次） | baseline/state.yml profiling、远端 trace（记录在 baseline/state.yml） |
| Prefill | 即全部计算（交叉编码器单趟前向），无独立 decode | — |
| Decode | not_applicable（pooling/classify 无自回归解码） | — |

## 关键对比（主场景 q64/d512，C64，N128，warmup 512，5 轮，无 profiler）

| 配置 | p50 ms | p99 ms | rps | 实例数 |
|---|---:|---:|---:|---:|
| baseline（FlagGems 全开） | 237.2 / 237.9（R7d 同轮 247.1，含 3.4 s stall） | 296.4 稳态（5 轮含 1.16 s stall） | 205.8 | 多实例 |
| **candidate：op-005 include 路径** | **214.8**（R7d 稳态；早期 5 轮 216.3–218.3） | **279.0** | **238.0** | 多实例/多口径一致 |
| superseded：op-002 全量关闭 | 209.8 / 209.5 / 209.8 | 274.6 / 276.9 / 274.6 | 243.8 / 243.7 / 243.0 | 3 |

扩展 shape（steady，warmup 96 + 3×64）：

| 场景 | baseline p50 | **窄方案 p50** | baseline rps | 窄方案 rps | op-002 p50 |
|---|---:|---:|---:|---:|---:|
| q64/d1024 C64 N64 | 2081.1 ms | **255.0 ms** | 18.8 | **119.2** | 240.1 ms |
| q64/d2048 C64 N64 | 1850.4 ms | **573.0 ms** | 11.3 | **53.7** | 568.3 ms |

## 失败经验

- 调大 `max-num-batched-tokens` 超过编译范围（`compile_ranges_endpoints=[8192]`）会触发逐形状
  动态重编译与 mm autotune，延迟灾难性退化（op-001）。
- `max-num-batched-tokens` 不得小于 `max-model-len`（8192），否则启动即 ValidationError（op-004）；
  即 8192 已是本场景可用的最小调度粒度。
- 记录口径教训：以空字符串传 `USE_FLAGGEMS=` 会被判定为关闭（非“使用默认”），一次 revert 因此
  实际跑了 candidate；该运行只作为 candidate 重复，不作为回退证据（见 op-002 外部证据说明）。
- 归因教训（已澄清）：Plugin **原生**的 `VLLM_FL_FLAGOS_BLACKLIST`/`flagos_blacklist` 只作用于
  Plugin dispatch 的 12 个融合算子，不作用于 FlagGems ATen 注册的 `aten::addmm/mm`（实测同时设置
  `VLLM_FL_FLAGOS_BLACKLIST` 与自定义变量时，EngineCore 只保留了自定义变量）；2×2 消融证明收益
  完全来自 FlagGems ATen 层。自定义的 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 是为控制该层而新增的
  **任务私有补丁变量**（op-005），不是上游原有能力。
- 候选复测（清理恢复后第 4 个独立实例）：p50 211.7 ms、p99 275.5 ms、rps 242.7、数值 0.005952、
  排序 12/12，证明实验后环境已回到 op-002 候选状态。

## 下一步

1. op-005 已按窄方案落地并作为当前候选：单文件 +33 行、默认关闭、可回退；未设变量回归不变。
   待办：整理上游 patch（含跨模型/平台验证），并决定是否量化剩余 ~8 ms（非 GEMM FlagGems 算子）。
2. 候选精度守护：多 batch/并发下重复 29 对分数对比与排序检查。
3. 平台/Plugin 侧建议：把“GEMM 走 vendor、Pointwise 走 inductor、attention 走 vendor”的
   组合固化为 thead 平台默认配置或 profile，避免每次用环境变量切换。
4. 如需正式性能门禁：本模型无 chat/completions，结论保持 `performance_only`，不签发 chat 四场景 formal。