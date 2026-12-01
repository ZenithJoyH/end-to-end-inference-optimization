# profiling-03：优化后单步 host 开细分账（PPU-166 / 非 prefix cache）

状态：diagnostic。日期：2026-11-24。对象：优化后配置（`VLLM_FL_FLAGOS_WHITELIST`）。
目的：把「host 1.77 ms/token」拆到具体 API/算子，并给出闭式预算（wall = CPU + device − 重叠）。

采集：`opt-20261124/commands/34-closed-budget.py`（torch profiler CPU+CUDA、`record_shapes=False`，
同时统计 hggc/CUDA API 调用），batch 1 / 256 decode step、batch 4 / 256 step，物理卡 12。
辅助：`33-host-breakdown.py`（仅 CPU activity，用于 baseline 对照）。

## 1. 闭式预算

| 项 | batch 1（单流） | batch 4（服务 C=4 时） |
|---|---|---|
| step wall（干净计时） | **3.18–3.25 ms** | **3.83 ms** |
| ├ CPU（含 launch API） | **1.93 ms** | 1.60 ms |
| ├ device kernel 合计 | 1.64 ms | 2.39 ms |
| └ 重叠/残差（CPU 与 device 并行） | −0.39 ms | −0.15 ms |
| 折算每 token | 3.18 ms | 0.96 ms |

因此「host ~1.8–1.9 ms/token」是 batch 1 的口径；在真实服务（page 并发 4 → decode batch 4）里
同一份 host 开销摊到 4 个 token，为 **0.40 ms/token**，此时 device 已反超 host（0.60 vs 0.40 ms/token）。

## 2. host 1.93 ms/step 拆到具体项（batch 1）

| 类别 | ms/step | 占比 | 代表项（ms/step × 每 step 调用次数） |
|---|---|---|---|
| **图/内核 launch API** | **0.72** | 37% | `hggcGraphLaunch` 0.489×1、`hggcLaunchKernel` 0.096×12、`hggcMemcpyAsync` 0.075×21、`hgLaunchKernelEx` 0.030×11、`hggcEventQuery` 0.013×4、`hggcStreamIsCapturing` 0.013×28、`hggcEventRecordWithFlags` 0.006×6 |
| **lm_head 调用开销** | **0.573** | 30% | `aten::linear`（[1,896]×[151936,896] 的 dispatch + 输出分配 + launch）0.573×1 |
| **张量搬运/视图管理** | **0.38** | 20% | `aten::copy_` 0.133×25、`aten::slice` 0.062×51、`aten::empty` 0.058×12、`aten::index` 0.046×3、`aten::empty_strided` 0.033×6、`aten::as_strided` 0.027×59、`aten::fill_` 0.020×5 |
| **采样与收尾** | **0.15** | 8% | `Buffer Flush` 0.061×1（kineto/活动缓冲）、`aten::argmax` 0.017×1、`aten::gather` 0.015×1、`CompiledFxGraph` 0.014×0.1、`aten::index_select` 0.012×1、`aten::arange` 0.010×2、`aten::is_pinned` 0.010×2、`aten::resize_` 0.009×2、`vllm::unified_kv_cache_update` 0.009×0.1 |

要点：

1. **最大单项是 lm_head 的 `aten::linear` 0.573 ms/step**。同一个 shape 在 baseline（FlagGems 接管 GEMM）里
   CPU 只需约 0.083 ms/step——原生 hggc GEMM 的 Python/dispatch + 输出分配更贵。
   这与 profiling-02 的发现一致：whitelist 没让 FlagGems 真正接管 decode GEMM，于是省了结构型小算子、
   却在 lm_head 上多付约 0.4–0.5 ms/step。
2. **launch API 0.72 ms/step 是第二大头**（37%），CUDA/HGML 调用次数约 100 次/step（其中
   `hggcStreamIsCapturing` 每 step 28 次、`hggcLaunchKernel` 12 次）。这部分与 vLLM 每 step 的
   eager 侧小算子数量成正比，不是 PyTorch 层能靠算子优化消除的。
3. 张量管理 0.38 ms/step 中，`copy_`(25 次) 与 `slice`(51 次)/`as_strided`(59 次) 基本是
   attention metadata + block table + 输入拼装，属 vLLM 主链路开销。
4. **只做 CPU activity 剖析会漏掉 launch API**（那样量到 1.01 ms/step），所以 1.77–1.93 ms 的口径应以
   本表（CPU+CUDA 同一次采集）为准。

## 3. 与 baseline 的对照（CPU-only 口径）

| 项 | 适配原样 | 优化后 |
|---|---|---|
| CPU ms/step（仅 CPU activity） | 2.521 | 1.012 |
| 其中 `aten::index` | 0.769 | 0.050 |
| `aten::copy_` | 0.439 | 0.132 |
| `aten::fill_` | 0.199 | 0.030 |
| `aten::_to_copy` | 0.203 | 0.009 |
| `aten::zeros`/`arange`/`new_ones` | 0.078 / 0.069 / 0.061 | ~0 / 0.015 / 0 |
| `aten::linear`（lm_head） | 0.083 | 0.496 |
| `aten::embedding` | 0.069 | ~0 |
| `aten::argmax`（采样） | 0.072 | 0.017 |

这就是 1.63× 的来源：结构型算子被 FlagGems 接管时每次调用贵 3–20 倍（index 15×、_to_copy 22×），
代价全在 host；换回原生后这些塌缩，同时 lm_head 反向多付约 0.4 ms/step。

## 4. 下一步候选（按预期收益排序）

1. **让 FlagGems 只接管 GEMM（含 lm_head）而其余走原生**：可回收约 0.4 ms/step（≈12% step time）。
   profiling-02 已指出当前 whitelist 在服务路径未生效；需要的是“结构型算子黑名单”路径
   （`VLLM_FL_FLAGOS_BLACKLIST`）。本轮对该路径做过一次 256-step 单流采样（`results/host-bl-b1.json`），
   其 CPU 为 1.32 ms/step、lm_head 降到 0.103 ms/step，但同次干净计时 wall 反而 6.56 ms/step，
   说明该组合改变了 device 侧路径（不是纯 host 收益），需要单独做 8 页 C=4 的端到端 A/B 才能定论。
2. **减少每 step 的 eager 小算子/lanuch 次数**（0.72 ms launch API + 0.38 ms 张量管理）：
   属 vLLM 主链路，优先级低于第 1 项，且需要 plugin 侧扩展点证据。
3. batch 4 下 host 已只占 0.40/0.96 ms；再往上收益要靠更大 batch 或设备侧（GEMM 0.60 ms/token）。

## 5. 证据

远端 `/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/opt-20261124/`：
`results/budget-b1.json`、`results/budget-b4.json`、`results/host-opt-b1.json`、
`results/host-base-b1.json`、`results/host-bl-b1.json`；
`commands/33-host-breakdown.py`、`commands/34-closed-budget.py`；
`logs/budget-*.log`、`logs/host-*.log`。
