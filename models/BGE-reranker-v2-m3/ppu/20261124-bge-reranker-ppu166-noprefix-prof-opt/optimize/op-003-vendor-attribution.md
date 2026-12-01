# op-003-vendor-attribution GEMM 归属层 2×2 消融

- 状态：**resolved（归因完成）**
- 分类：operator/replace（归因/消融）
- 目标场景：rerank-q64-d512-c64-n128
- 目标阶段：mixed
- 依赖：baseline（FlagGems ATen + Plugin flagos dispatch 全开）、op-002（`USE_FLAGGEMS=0`）

## 结论（先给答案）

1. 服务内 GEMM / 算子收益来自 **FlagGems 的 ATen 注册层（`flag_gems.enable()`）**，
   **不是** Plugin 的 flagos dispatch backend 层。
2. 在 ATen 层内，**只排除 GEMM 相关算子（mm/addmm/linear/bmm）即可复现约 90% 的候选收益**：
   p50 237.9→216.9 ms、rps 203→217–239；完整关闭 ATen 层（=op-002）为 209.9 ms；
   剩余约 7 ms 来自其它 FlagGems ATen 算子。

## 2×2 消融矩阵（主场景 q64/d512、C64、N128、warmup 512、5 轮、无 profiler）

两个可独立控制的开关：
- **ATen 层**：任务私有 Plugin 副本里把 `_initialize_fl_runtime` 的 `flag_gems.enable(...)`
  换成 `flag_gems.only_enable(include=['zeros'])`（几乎不注册 ATen 算子）→ ATen=off；
- **Plugin flagos dispatch 层**：把 `thead.yaml` 的 `prefer: flagos` 改为 `prefer: vendor`
  → dispatch=off（ATen 层不受影响）。

| cell | ATen 层 | Plugin dispatch | FlagTune mm 预热行 | p50 ms | p99 ms | rps | 结论 |
|---|---|---|---|---:|---:|---:|---|
| c1 | on | on | 10 | 239.6 | 304.4 | 203.1 | baseline |
| c2 | **off** | on | **0** | **209.8** | **274.3** | **243.8** | 等同于 op-002 |
| c3 | on | **off** | 10 | 243.7（稳态 233–238） | 1182.9（含 stall） | 155.5（稳态 ~204） | 与 baseline 相同，**无收益** |
| c4 | off | off（`USE_FLAGGEMS=0`） | 0 | 209.9 | 274.7 | 244.0 | 等同 op-002 |

**判读**：只有关闭 ATen 层的两格（c2/c4）出现全部收益；只关 Plugin dispatch（c3）无收益 →
GEMM 的实际注册/提供方是 FlagGems ATen 层；`USE_FLAGGEMS=0` 的收益也来自该层，
Plugin dispatch 层对本模型 GEMM 无贡献（它只有 attention/rms_norm/silu/rotary 等 12 个融合算子）。

路径命中证据：c2/c4 日志 `FlagTune` 行数为 **0**（c1/c3 为 10），说明 ATen 层确实没注册
`flaggems/mm` 变体；c2 日志同时保留 `Op 'attention_backend' using 'vendor.thead'`（dispatch 仍在）。

## 追加单元：ATen 层内只排除 GEMM（c5）

- 做法：`flag_gems.only_enable(include=<_FULL_CONFIG 全量 1820 个算子名去掉 8 个 GEMM 名>)`
  （YAML 列表由容器内 `flag_gems._FULL_CONFIG` 生成），dispatch 层保持 on。
- 结果：`FlagTune` 行数 **0**（GEMM 确实未注册），主场景 p50 **216.9 ms**、p99 282.6 ms、
  rps 216.9（稳态轮次 213.8–215.3 ms、rps 237–239；第 3 轮有 0.49 s stall）。
- 数值：max_abs_error **0.005952**（阈值 0.02），排序 **12/12** 一致。
- 对比：baseline 237.9 → c5 216.9（-8.8%）→ 完整关闭 ATen 层 209.8（-11.8%）。
  即 **GEMM 约占候选收益的 3/4～9/10，其余约 7 ms 来自其它 FlagGems ATen 算子**
  （profile 中的 index/zeros/copy 等小算子与派发开销）。

## 此前三条失败路径的解释

早期尝试 `VLLM_FL_FLAGOS_BLACKLIST` / sitecustomize / `thead.yaml flagos_blacklist` 都没能复现收益，
现在解释清楚：

1. 前两者没生效。补充实测（2026-11-24，后补）：同时设置 `VLLM_FL_FLAGOS_BLACKLIST` 与
   `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 后，EngineCore 进程环境里**只有后者**、前者缺失
   （API 进程两者都有）；具体过滤机制未完全定位（vLLM 未显示 pop/clear 代码）。
   因此可确认：`VLLM_FL_FLAGOS_BLACKLIST` 在本栈上无法可靠到达 worker，不能作为
   控制 ATen 注册的手段；而它“即使到达也无效”的说法不成立，已由本实验第 2 条取代。
2. 第三条（`flagos_blacklist`）虽然被 worker 解析为 8 个 GEMM 名，但它是 Plugin dispatch 层的
   开关，只影响插件自己的 12 个融合算子，不作用于 FlagGems ATen 注册的 `aten::addmm/mm`；
   ATen 层仍全量注册（`FlagTune` 10 行），所以性能停在 baseline 水平。
3. 真正能控制 ATen 层的是 `flag_gems.enable/only_enable` 本身（本次 c2/c5 用私有副本的
   `only_enable` 验证）。

## 决定与后续

- 归因完成：收益归 **FlagGems ATen 层**；`USE_FLAGGEMS=0` 作为已复现候选保留。
- 若要收窄改动面：候选实现应为“ATen 层只排除 GEMM 类算子”（c5），预计保留约 90% 收益；
  但其 p50 216.9 仍比全关（209.8）差约 7 ms，且仍有 FlagGems 小算子引起的偶发 stall，
  是否值得为可维护性/跨模型风险换取这部分收益，需结合 PR 评审决定。
- 平台/Plugin 侧可提交的配置级改动：`thead.yaml` 增加“GEMM 走 vendor、其余按需”的
  dispatch/profile 组合，或在文档中明确 `VLLM_FL_FLAGOS_BLACKLIST` 不覆盖 ATen 层这一边界。

## 环境清理与回退

- 实验后已恢复：`pip install -e /opt/vllm-plugin-FL`（实测导入路径 `/opt/vllm-plugin-FL/vllm_fl/__init__.py`），
  删除 `/root/private-vllm-plugin-FL`、`/root/abl` 与探针脚本；服务停止、端口 18090 释放。
- 记录：`03-opt/cleanup-restore.txt`、`03-opt/cleanup-restore-ablation.txt`。
- 回退方式：候选仍只需去掉 `USE_FLAGGEMS=0` 重启即回到 baseline。

## 外部证据

- 2×2 与 c5 原始结果：`/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/opt-20261124/01-baseline/`
  下 `abl-c1_aten_on_disp_on/`、`abl-c2_aten_off_disp_on/`、`abl-c3_aten_on_disp_off/`、
  `abl-c4_aten_off_disp_off/`、`abl-c5_aten_nongemm/`（各含 `measure.json`、`warm.json`、`service.log`；
  c5 另含 `accuracy.json`）。
- 驱动脚本：`00-control/run-ablation.sh`、`run-ablation2.sh`、`run-ablation-c5.sh`。
- 证据包（5 个 cell 的 measure/warm/service.log + 驱动脚本 + 清理记录）：
  `/tmp/bge-ablation-results.tgz`（sha256 `38819272d80b69dd094c329e59a2d6f4b1995b81c1636e5d0a6362a0c1952a68`，
  本地外部副本：`.cache/bge-reranker-20261124/abl/`，未入库）。