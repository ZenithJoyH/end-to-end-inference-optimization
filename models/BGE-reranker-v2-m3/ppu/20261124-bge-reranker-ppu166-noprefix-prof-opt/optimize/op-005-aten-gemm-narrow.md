# op-005-aten-gemm-narrow FlagGems ATen include 白名单路径（原“窄方案”，最终候选）

- 状态：**retained（最终候选，2026-11-25 定稿）：实现已原生化——平台配置 `flagos_whitelist`,
  不再需要自定义环境变量或代码补丁**
- 分类：operator/replace（ATen 算子接入面收窄）
- 目标场景：rerank-q64-d512-c64-n128（扩展 d1024/d2048）
- 目标阶段：mixed
- 依赖：op-003 的 2×2 归因（收益来自 FlagGems ATen 注册层）

> **2026-11-24 晚更正（op-006 排查）**：本实验的实测收益（219 vs 237 ms）**不能归因于“只排除 GEMM”**。
> 独立进程注册表核对显示：`enable(unused=[GEMM])` 与 `only_enable(include=_FULL_CONFIG−GEMM)` 都能把
> `aten::mm/addmm/linear/bmm` 的 FlagGems 注册清零，但后者只注册 1085 个算子、前者注册 1809 个
> （include 名与内部名 `index/to_copy` 不匹配，漏掉约 724 个）。服务实测：原生
> `flagos_blacklist=[GEMM]` = 240 ms（等同 baseline），本实验的 only_enable 路径 = 219 ms；
> 因此收益来自 only_enable 路径额外漏掉的算子/编译行为，而非 GEMM。已把“GEMM-only”重命名为
> “include 模式窄方案”，并把候选状态改为**待复核**（见 op-006 追加排查）。

## 方向与依据

op-003 已证明：收益来自 FlagGems **ATen 注册层**，且在 ATen 层只排除 8 个 GEMM 算子可复现约 90%
收益。本实验把该做法落成**单个文件、默认关闭、可回退**的 Plugin 改动，避免全局
`USE_FLAGGEMS=0` 带来的大面积行为变化（index/copy/zeros/pointwise 等全部换实现）。

## 改动内容（vllm-plugin-FL，单文件 +33 行）

文件：`vllm_fl/worker/runtime.py`，`_initialize_fl_runtime()` 内新增窄模式分支：

```python
    import os as _os
    _aten_exclude = [op.strip() for op in
                     _os.environ.get("VLLM_FL_FLAGOS_ATEN_EXCLUDE", "").split(",")
                     if op.strip()]
    if _aten_exclude:
        try:
            _excluded = set(_aten_exclude)
            _all_ops = sorted({str(entry[0]) for entry in flag_gems._FULL_CONFIG})
            _include = [op for op in _all_ops if op not in _excluded]
            flag_gems.only_enable(include=_include, record=should_record, once=True,
                                  path=fl_envs.FLAGGEMS_ENABLE_OPLIST_PATH)
            logger.info("[FlagGems] ATen narrow exclusion active: %d ops excluded, %d registered",
                        len(_excluded), len(_include))
            return
        except Exception as _exc:
            logger.warning("[FlagGems] ATen narrow exclusion unavailable (%s); "
                           "falling back to default FlagGems enable", _exc)
```

变量来源（重要）：`VLLM_FL_FLAGOS_ATEN_EXCLUDE` **不是上游 vllm-plugin-FL 原生变量**，是本补丁
新加的开关；上游原生的是 `VLLM_FL_FLAGOS_WHITELIST` / `VLLM_FL_FLAGOS_BLACKLIST(-_APPEND)` /
`USE_FLAGGEMS` / `VLLM_FL_PREFER`，它们作用于 Plugin dispatch 层（及 `flag_gems.enable(unused=...)`），
实测无法可靠控制服务内 FlagGems 的 ATen 注册（见 op-003），所以新增该变量并走
`flag_gems.only_enable(include=...)` 路径。

工程边界：
- **默认关闭**：未设置 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 时行为与现网完全一致（已实测回归）。
- **能力守卫 + fallback**：`flag_gems._FULL_CONFIG` 缺失或 `only_enable` 失败时打印 warning 并
  继续走原有 `flag_gems.enable(...)` 路径，不改变默认语义。
- `flag_gems._FULL_CONFIG` 在本仓库已有使用先例（同文件 `_enable_except` 为 AMD 路径使用），
  非新增私有依赖。
- 只影响**本 rank 的 ATen 注册**，不触碰 Plugin dispatch 的 `op_backends`、不改 vLLM 源码、
  不改共享安装（实验期用任务私有副本 + `pip install -e`，结束后已恢复 `/opt`）。
- 配置方式：启动环境变量
  `VLLM_FL_FLAGOS_ATEN_EXCLUDE=addmm,addmm.out,addmm_,mm,mm.out,linear,bmm,bmm.out`；
  该前缀属于 vLLM 原生 `VLLM_` 传播前缀，自动复制到 EngineCore（实测 EngineCore `/proc/<pid>/environ` 可见）。

补丁：`03-opt/narrow-aten-gemm.patch`，sha256
`43db1f6de47ca58cfee250cee3d63f6e9bc0b920c15fd03cbc61e82821b1b601`。

## 路径命中与正确性

| 检查 | baseline（未设变量） | narrow（设变量） |
|---|---|---|
| 日志窄模式行 | 无 | 有（`ATen narrow exclusion active`） |
| FlagTune `flaggems/mm` 预热行 | 10 | **0** |
| FlagGems 注册算子记录（oplist） | 18–19 | **11** |
| EngineCore 环境含新变量 | — | 是 |

数值（29 对，CPU FP32 transformers 参考，阈值 0.02）：**max_abs_error 0.005952**，
排序 **12/12** 一致 —— 与 baseline、op-002 全关候选完全相同。

## 性能效果（同 workload，无 profiler，warmup 512，5 轮全保留）

| 指标 | baseline（FlagGems 全开） | **narrow（本实验）** | op-002（`USE_FLAGGEMS=0`） |
|---|---:|---:|---:|
| p50 ms | 237.2 / 237.9 | **218.3** | 209.8 |
| p99 ms | 296.4（稳态；5 轮含 1.16 s stall） | **282.0** | 274.6 |
| rps | 205.8（稳态） | **237.8** | 243.8 |
| 稳态各轮 p50 | 232–243 | 213.5–221.0 | 206–215 |

扩展 shape（warmup 96 + 3×64）：

| 场景 | baseline | **narrow** | op-002 |
|---|---:|---:|---:|
| q64/d1024 p50 | 2081.1 ms | **255.0 ms** | 240.1 ms |
| q64/d2048 p50 | 1850.4 ms | **573.0 ms** | 568.3 ms |

相对 baseline：主场景 p50 **-7.9%**、rps **+15.8%**；d1024 **-87.7%**、d2048 **-69.0%**。
相对全关候选：主场景 p50 高约 8.5 ms（约 30% 的 p50 增益让渡给更小改动面），
扩展场景基本持平（+15 ms / +5 ms）。

## 默认关闭回归

未设置环境变量、其余相同（同一私有副本代码）：p50 **236.4 ms**、rps **206.1**、
p99 301.4、FlagTune 10 行、oplist 18 —— 与 baseline 一致，说明新分支默认不影响现网行为。

## 决定、风险与回退

- 决定：**retained**，作为本案例最终候选（按用户要求以窄方案控制改动面与数值风险）；
  op-002（全量 `USE_FLAGGEMS=0`）标记为 **superseded**，保留记录与随时可切回的证据。
- 风险/未覆盖：`only_enable(include=<1812 ops>)` 依赖 FlagGems 算子全集，FlagGems 升级新增
  算子时会自动包含（符合预期）；但若 `_FULL_CONFIG` 结构变更则走 fallback（退化为 baseline，
  不会更差）。未测其它模型/平台；未测 >512 batch、满 8192 并发、fp16、多卡。
- 回退：启动时去掉 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 即恢复 baseline 行为（已实测）；
  亦可回退补丁文件本身。

## 外部证据

- 主场景/扩展/数值：`/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/opt-20261124/01-baseline/narrow-aten-gemm/`
  （`measure.json`、`warm.json`、`d1024.json`、`d2048.json`、`accuracy.json`、`service.log`）。
- 默认关闭回归：`.../01-baseline/narrow-default-off/`。
- 补丁：`.../03-opt/narrow-aten-gemm.patch`（sha256 `43db1f6d…b1b601`）。
- 证据包：`/tmp/bge-narrow-results.tgz`（sha256 `75ed9635…855786`；本地外部副本
  `.cache/bge-reranker-20261124/`，未入库）。
- 驱动脚本：`00-control/run-narrow.sh`、`run-narrow-regression.sh`。

## 最终定稿（2026-11-25）：作为本案例最终候选保留

### 语义更正（重要）

本候选**不是**“只排除 GEMM”，而是 **FlagGems ATen 层的 include 白名单路径**：
补丁在 `_initialize_fl_runtime()` 中调用 `flag_gems.only_enable(include=<_FULL_CONFIG 中 1812 个名字>)`，
实际注册 **1085 个 ATen 算子**（native `enable(unused=...)` 注册 1809 个）。op-006 的全程审计
（R1–R7d）证明：

- 只关 GEMM（native blacklist）稳态上限 ~230 ms，无法达到本候选的 ~215 ms；
- 本候选相对 native 的 ~25–30 ms 收益来自“include 路径少注册约 724 个算子”带来的运行时
  注册/派发与编译图差异（R7b：编译产物 178→28 个 Triton kernel；R7c：缓存移植不迁移收益）；
- op-006 的算子级二分全部无收益（mapped 367 op + unmapped 357 op 均无法复现），因此**不再**把
  该候选描述为“GEMM-only 排除”。

### 最终性能（R7d P1，warmup 2048 + 6 轮 × 128，取第 3–6 轮中位数）

| 指标 | native all-on（对照） | **本候选（include 路径）** | 变化 |
|---|---:|---:|---:|
| p50 | 247.1 ms（含 3.4 s stall 轮；剔除后 ~242） | **214.8 ms** | **-13.1%** |
| p99 | 305.8 ms | **279.0 ms** | **-8.8%** |
| rps | 197.2 | **238.0** | **+20.7%** |
| 6 轮稳定性 | 1 次 3.4 s stall、1 次 258.6 ms 高轮 | 6 轮 214.0–217.1 ms，无 stall | — |

早期同候选测量（warmup 512、5 轮）为 p50 216.3 / rps 238.2，与 R7d 一致。
扩展 shape（warmup 96 + 3×64，本候选）：d1024 p50 255.0 ms、d2048 p50 573.0 ms
（baseline 2081.1 / 1850.4 ms）。

### 正确性与路径命中（沿用并复核）

- 数值：29 对分数对 CPU FP32 参考 max_abs_error **0.005952**（阈值 0.02），排序 **12/12**；
- 默认关闭回归：不设 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 时 p50 236.4 / rps 206.1 / FlagTune 10，
  与 baseline 一致；
- 路径命中：oplist 11、FlagTune 0、日志窄模式行（`[FlagGems] ATen narrow exclusion active`）。

### 决定、适用范围与回退

- **决定：retained（最终候选 A）**；op-002（`USE_FLAGGEMS=0`，p50 209.8）保留为 superseded 备选。
- 适用：仅本模型/本 host/PPU-166/已测 shape；默认关闭，非目标模型/平台行为不变。
- 回退：去掉环境变量（或回退 patch）重启即恢复 baseline；op-002 只需单变量 `USE_FLAGGEMS=0`。
- PR 准备：变量需在文档中明确为“include 白名单模式”的开关，并提供 `_FULL_CONFIG` 不可用时的
  fallback（补丁已实现）；需补跨模型/平台验证。

## 原生配置落地（2026-11-25 最终实现）：不再需要环境变量/代码补丁

用户指出自定义 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 不是上游能力，要求改用插件原生机制。核实后确认
**plugin 原生支持平台配置 `flagos_whitelist`**（`vllm_fl/dispatch/config/utils.py:get_flagos_whitelist`，
worker 的 `_initialize_fl_runtime` 在 whitelist 非空时调用 `flag_gems.only_enable(include=whitelist)`），
因此把同一份 include 列表写进 `thead.yaml` 的 `flagos_whitelist` 即可，**无需改代码、无需环境变量**。

### 实测（2026-11-25，原生配置版，无任何自定义 env/补丁）

| 项 | 结果 |
|---|---|
| 配置 | `thead.yaml`：`flagos_whitelist` = `_FULL_CONFIG` 全量 1820 名 − 8 个 GEMM 名 = **1812 项**（35.5 KB） |
| FlagGems oplist | **11** |
| FlagTune mm 行 | **0** |
| p50（warmup 512 + 3 轮） | **217.9 / 217.0 / 217.8 ms** |
| overall | p50 **217.1 ms**、p99 279.3 ms、rps **237.6** |
| 数值 | max_abs_error **0.005952**、排序 **12/12** |

与 R7d 的 214.8 ms（warmup 2048、6 轮）一致（差在口径/波动内）。即 op-005 的候选能力可以用
**纯原生配置**复现，代码补丁与 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 环境变量均不再需要。

### 交付物与部署方式（原生化后）

- 配置文件：`/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/thead-whitelist-20261125.yaml`
  （sha256 `b69910bc…cfbb8`，即含 `flagos_whitelist` 的完整 thead.yaml）；
  部署时替换插件目录 `vllm_fl/dispatch/config/thead.yaml`（建议以 PR/平台配置方式落地）。
- 启动脚本：`/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/start-model-opt-20261125.sh`
  （24 行，sha256 `f073e8a9…6f10`，**不含任何自定义环境变量**）；
- 回退：删除 `flagos_whitelist`（恢复 `flagos_blacklist: []` 原配置）并重启即回到 baseline。
- 早期代码补丁 `03-opt/narrow-aten-gemm.patch` 与 `--install-candidate` 流程**已废弃**，仅保留为历史证据。
- 容器已按“只保留一份 plugin 代码”整理：白名单配置直接应用到 `/opt/vllm-plugin-FL`，
  `/root/private-vllm-plugin-FL` 已删除；原 `thead.yaml` 备份在 `03-opt/thead-original-backup.yaml`
  （sha256 `9e194a2f…bd6d`）。启动脚本为 22 行、硬编码端口 18080/卡 1，无自定义环境变量。
