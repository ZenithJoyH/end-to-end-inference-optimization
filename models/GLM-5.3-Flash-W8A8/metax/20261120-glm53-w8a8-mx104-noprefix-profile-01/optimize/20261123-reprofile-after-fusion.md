# 融合后重新画像（2026-11-23，mx-125）：热点已迁移

## 采样方式
- 服务：默认配置 + 两个 patch（FGV mHC 融合、causal-index 去同步）；
- 先跑 2 轮 warmup（触发 autotune/编译），再起 64 请求 / C8 负载；
- `py-spy record --rate 100 --duration 30`，rank0 worker（VLLM::Worker_TP0），3308 样本，0 错误。

（首次直接采样时 96.7% 样本落在 `MACABackend.make_ttgir` → `Autotuner._bench` → `compile`，即 mHC 融合算子的 Triton autotune 仍在编译/选参；py-spy 落后 80 s，说明采样被编译帧拖住。故改为先 warmup 再采样。）

## 稳态 Self（叶子）Top

| 占比 | 位置 | 含义 |
|---|---|---|
| 21.67% | `Event.synchronize`（在 `enqueue_output` 下） | worker→scheduler 输出回传等待 |
| 10.40% | `sched_yield`（vllm/distributed/utils.py） | 自旋 |
| 5.14% | `MacaLauncher.__call__` | kernel launch |
| 1.6-3.5% | shm_broadcast 的 `memory_fence`/`SpinCondition.wait`/`MessageQueue.acquire_read`/`dequeue` | 进程间广播 |
| 1.0% | `KernelInterface.__getitem__`（triton JIT 查表） | 每调用开销 |
| 0.4% | FlagGems `PointwiseDynamicFunction._alloc_output`、`LibEntry.run` | 通用算子开销 |

## 稳态 Inclusive（项目代码）

| 占比 | 路径 |
|---|---|
| 54.63% | `Glm5NextModel.forward` → `BreakableCUDAGraphWrapper` |
| **28.30%** | `Glm5NextMoE.forward` → `MoERunner.forward` 27.1% → `_moe_forward_shared` 26.9% |
| 11.61% | `CompressedTensorsW8A8Int8MoEMethod.apply` → `FusedMoEKernel.apply` |
| 10.43% | `FlagGemsW8A8Experts.apply` → `_flaggems_fused_experts_impl` |
| 8.40% | `moe_kernel_quantize_input`（FGV MetaX fused_moe 内量化） |
| 7.74% | `SiluAndMulWithClamp.forward_native`（激活，eager 实现） |
| 6.08% | `Glm5NextMLAAttention.forward` |
| 4.47% | `_fgv_post_pre`（mHC 融合，已从 43.9% 降到 4.5%） |
| 3.87% | `_int8_quantize`（同上量化路径） |
| 3.51% | `FusedMoERouter.select_experts` → `_fl_grouped_topk` |
| 21.67% | `WorkerProc.enqueue_output` → `AsyncGPUModelRunnerOutput.get_output`（含 Event.synchronize） |
| 17.17% | `MessageQueue.dequeue`（调度↔worker 广播） |

## 结论：热点迁移

| 阶段 | 第一热点 | 第二热点 | 第三热点 |
|---|---|---|---|
| 优化前 | mHC 43.9% | FlagTune 解析 ~20%（含 gzip 11.6%） | indexer nonzero 17% |
| 优化后 | **MoE 前向 28.3%**（其中 W8A8 量化 10.4-11.6%、激活 7.7%） | **输出回传同步 21.7%** + 广播 17% | MLA 6.1% |

- mHC：43.9% → 4.5%（融合生效）；
- indexer causal fill 已不在 top 列表；
- 新的两大块：① **MoE W8A8 路径**（量化 + 激活 + 路由 = 约 28%），② **worker 输出/广播同步链路**（约 30%+）。

## 下一步候选

1. **MoE W8A8**：`moe_kernel_quantize_input`（8.4%）与 `_int8_quantize`（3.9%）可评估合并/换用 FGV 融合量化；`SiluAndMulWithClamp.forward_native`（7.7%）当前走 eager 激活，可接 FGV/FlagGems 的 fused silu+mul；
2. **输出回传同步**：`Event.synchronize` 21.7% 在 `enqueue_output`，属框架层（异步输出 handoff），值得单独看是否有不必要的同步点；
3. **通信/广播**：shm_broadcast 相关 ~17%，与之前的 rank0 主机停顿同源，可结合 NUMA/绑核再看。

## 证据
- 稳态原始折叠栈：`15-indexer/rank0-steady.raw`（3308 样本）；首次（含 autotune）：`15-indexer/rank0-after.raw`（7883 样本）
- 分析脚本：`15-indexer/ana_steady.py`、`ana_kw.py`、`ana_after.py`
