# 冷启动根因确认：FlagTune 缺可选依赖导致 60 s 级回退重试（2026-11-23，mx-125）

## 前情
上一轮发现 `USE_FLAGTUNE=0` 把同一 workload 的中位耗时从 38.8 s 降到 6.9 s，但默认配置偶尔也能跑到 7 s，判断为冷 shape/预热成本而非稳态差异。

## 本轮两步实验

### 步骤 1：FLAGTUNE on + `enable_jit_warmup=true`（失败）
- 启动后 engine 一直不 ready；日志出现 **90 条** 以下错误：
  `FlagTuneDependencyError: FlagTune model loading requires optional dependency 'xgboost' ... AUTO will retry after 60s`
- `enable_jit_warmup=true` 会把 FlagTune 模型加载提前到 warmup 阶段，于是整个启动被 60 s 级重试卡死。
- 结论：**jit_warmup 不能消除冷启动，反而放大它**。

### 步骤 2：补齐可选依赖（xgboost + scikit-learn）后，默认配置复测
安装：`pip install xgboost scikit-learn`（xgboost 3.4.1、scikit-learn 1.9.1）。
复测：同 workload（I512/O8/C8/N8），9 个 seed，无 profiler。

| seed | benchmark 墙钟 | Mean TTFT | Mean TPOT |
|---|---|---|---|
| 42（首轮冷） | 14.34 s | 10.98 s | 468.84 ms |
| 43 | 7.20 s | 5.38 s | 253.80 ms |
| 44 | 7.55 s | 5.70 s | 257.47 ms |
| 45 | 7.22 s | 5.41 s | 253.96 ms |
| 46 | 7.52 s | 5.70 s | 253.33 ms |
| 47 | 7.18 s | 5.37 s | 253.33 ms |
| 48 | 7.48 s | 5.65 s | 255.37 ms |
| 49 | 7.17 s | 5.36 s | 251.60 ms |

- 除首轮 14.34 s 外，**8 轮稳定在 7.17-7.55 s（中位 7.22 s）**；
- 与 `USE_FLAGTUNE=0` 的 6.88-6.90 s 差距约 5%，即 **保留了 FlagTune 的调优，同时消掉了 25-60 s 的冷启动抖动**；
- 本轮日志中 `FlagTuneDependencyError` 计数 = **0**。

## 根因
FlagTune 的 cost model 需要可选依赖 `xgboost` / `scikit-learn`；容器里缺失时：
1. 每次模型解析尝试加载 → ImportError → 抛 `FlagTuneDependencyError`；
2. AUTO 策略回退到默认调优，但**每 60 s 重试一次**加载；
3. 叠加在请求路径上，就形成 25-60 s、且高度不稳定的额外耗时（曾观测到 63.44 s、51.86 s 等），与之前“偶发 7 s”也吻合。

## 结论

| 配置 | 稳态（I512/O8/C8/N8） | 冷启动抖动 |
|---|---|---|
| 默认（缺 xgboost/sklearn） | 7-64 s 不稳定 | 极大 |
| `USE_FLAGTUNE=0` | 6.88-6.90 s | 小 |
| FLAGTUNE on + jit_warmup=true | 无法启动（90 次依赖错误） | 更差 |
| **FLAGTUNE on + 补齐 xgboost/sklearn** | **7.17-7.55 s（首轮 14.3 s）** | **小** |

推荐：**补齐 FlagTune 可选依赖**（首选，保留调优能力），或在无法安装依赖时用 `USE_FLAGTUNE=0` 兜底；不建议用 `enable_jit_warmup=true` 规避。

## 输出健康检查
两条 greedy chat 请求在默认/关闭两种配置下输出逐字相同（长度 204 / 206，BAD=False），确认变的是 kernel config 选择，不是数值。

## 环境变更记录
- 容器 `glm5.3-flash-w8a8` 内新增 pip 包：`xgboost 3.4.1`、`scikit-learn 1.9.1`（及依赖 `joblib`、`narwhals`、`threadpoolctl`、`nvidia-nccl-cu13`）；
- 该变更需同步到 mx-104 与任何重建的容器，否则冷启动问题会复现。

## 证据
- 每轮原始输出：`13-verify/rounds-F1.txt`
- 启动脚本：`12-mapping/launch-A.sh`（默认）、`13-verify/launch-jitwarm.sh`（jit_warmup=true）
- 日志：`12-mapping/serve-A-default.log`、`13-verify/serve-jitwarm.log`、`13-verify/serve-expanded.log`
