# op-001：按 shape 选择 vendor BLAS 与 FlagGems 的 MM 派发（narrow decode 投影）

- experiment-id：`op-001-shape-vendor-mm`
- 方向：operator/replace（接入更合适的已有实现，shape 白名单 + fallback）
- 状态：**failed（full-fidelity 离线 A/B 无收益，未进入 e2e；不保留）**
- 日期：2026-11-24

## 假设与依据

AREX-2 decode 阶段 89.6% 的 kernel 时间是 GEMM。逐 shape 微基准（PPU，bf16，**重复调用同一权重**）显示：
对 M≤16 的窄输出 decode 投影，FlagGems 的 `mm_small_m_*` 家族单次耗时几乎与 M 无关（并行度受限），
而 vendor BLAS 在同 shape 上快 1.9-2.3x；宽输出（MLP N=34816、lm_head N=248320）则 FlagGems 更快。
据此假设：按 shape 混合两种实现，可让批 8 decode 每 step 少 ~5 ms。

证据：`02-profile/gemm-probe-decode.txt`（同卡微基准）。

## 实现（默认关闭，env 门控）

- 捕获 vendor kernel：`torch.library.get_kernel(torch.ops.aten.mm.default, "CUDA")`，在 `flag_gems.enable()`
  之前调用（FlagGems 自身在 enflame 后端使用同一机制）。
- FlagGems 侧（`/opt/FlagGems/src/flag_gems/runtime/backend/_thead/ops/mm.py`）：新增 `_VENDOR_MM`、
  `set_vendor_mm()`、`_prefer_vendor_mm()`；`mm()` / `mm_out()` 入口命中白名单时直接调用捕获的 vendor kernel，
  否则保持原 FlagGems 路径（天然 fallback）。
- Plugin 侧（`/opt/vllm-plugin-FL/vllm_fl/worker/runtime.py`）：`_initialize_fl_runtime()` 中在 enable 前捕获并注入；
  由 `VLLM_FL_PPU_SHAPE_MM=1` 门控，未设置时零行为变化。
- 白名单：`M <= 32` 且 `5120 <= N <= 10240` 且 `K >= 1024` 且 bf16/2D/连续。
- 补丁：`00-control/patches/apply_shape_mm_patch.py`（幂等）；修改后 `mm.py` SHA-256
  `2eccd794…4a98`、`runtime.py` SHA-256（含 `import torch` 修正后见容器内 git diff）。
  回退：`git -C /opt/FlagGems checkout -- src/flag_gems/runtime/backend/_thead/ops/mm.py`、
  `git -C /opt/vllm-plugin-FL checkout -- vllm_fl/worker/runtime.py`，或直接不设 env。

## 结果：full-fidelity 离线 A/B 否证假设

按 shape 微基准的预测被一个**保真度更高**的离线 harness 否证。该 harness 按真实 64 层结构分配
**64 套互不相同的权重（45.3 GiB，与线上权重流量同量级）**，顺序做一次完整 64 层 GEMM 流水，
避免“重复调用同一矩阵”带来的 L2 偏置；同一进程内 A/B（仅 hook 开关不同）：

| 配置 | 每 step 时间 | 有效带宽 |
|---|---:|---:|
| plain（纯 FlagGems 派发） | **28.23 ms** | 1724 GB/s |
| hook（shape 白名单 → vendor BLAS） | **28.16 ms** | 1728 GB/s |

证据：`02-profile/full-sim-hook-plain.txt`、`02-profile/full-sim-hook-cand.txt`（同一脚本
`00-control/full_sim_hook.py`，M=8）。

**结论**：真实权重流条件下 FlagGems 已达到 1.72 TB/s ≈ 89% 的拷贝带宽上限（1.93 TB/s），
逐 shape 微基准里的 1.9-2.3x 差距主要来自小矩阵反复命中 L2 的测量偏置，不是线上可兑现的收益。
因此 shape 派发没有可测收益。

另一处重要修正：由 trace 反推，批 8 decode 的 **GEMM 部分就是 ~28.3 ms/step**（与上述 harness 一致），
并非 40 ms；服务 TPOT 37.6 ms 与 GEMM 28.3 ms 之间的 ~9 ms 来自非 GEMM 算子（attention/GDN/norm，
约 2.7 ms）与主机侧 step 开销（约 6 ms），**不是 GEMM 派发问题**。这也解释了 fc-001（async scheduling）
为何无收益：这类开销不在调度重叠可消除的路径上。

## 服务集成状态（未完成 e2e）

- 首次带 `VLLM_FL_PPU_SHAPE_MM=1` 启动时失败：patch 中 `torch` 未在 `runtime.py` 导入
  （日志 `[FlagGems] shape-MM vendor hook unavailable: name 'torch' is not defined`），已修正。
- 修正后重启受“旧 EngineCore 未退出 + 卡被离线 harness 占用”影响再次 OOM/EngineCore init 失败；
  因离线 A/B 已否证收益，**未继续 e2e 复测**。若后续复用该 patch：确认卡空闲、旧 EngineCore 已退出，
  再启动并核对日志出现 `shape-based vendor MM hook installed (N in [5120, 10240], M <= 32)`。

## 决定

- **reverted（不加入候选组合）**：离线保真 A/B 无收益，且 e2e 集成未完成。
- 保留 patch 与记录用于复现否定结论；容器内代码默认不生效（无 env）。
