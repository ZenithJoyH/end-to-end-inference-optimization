# async output copy A/B：同步拷贝消除挂起（2026-11-24，mx-125）

## 改动
在 plugin `vllm_fl/worker/model_runner.py` 的 `AsyncGPUModelRunnerOutput.__init__` / `AsyncGPUPoolingModelRunnerOutput.__init__` 两处 `async_copy_ready_event.record()` 后加入开关：
- `VLLM_FL_SYNC_OUTPUT_COPY=1` 时立即 `async_copy_ready_event.synchronize()`（把拷贝等待从 copy 线程挪回 worker 主线程）；
- 默认 0，不改变原行为；备份 `model_runner.py.bak-syncout`。

## A/B 结果（负载：16 请求、C16、input 256、output 30000、ignore_eos）

| 配置 | 结果 |
|---|---|
| async copy（原始） | **永不完成**（0/16），约 13 min 后 SDK 16 条 alarm，`sample_tokens` RPC 超时 → EngineDead |
| **sync copy（本次）** | **完成 16/16**，516.29 s，生成 **118,885 tokens**，Mean TTFT 10.0 s，Mean TPOT **66.8 ms** |

## 细节
- sync copy 下 **仍出现 16 条 alarm**（21:54:31–21:54:33），紧接着出现 `mx_command.cpp:210` 的 Cancel 记录 → 设备侧 stall 仍会发生，但**被取消/恢复**，不再导致 worker 永远不回包；
- bench 结束后 22:03:10 引擎以 `RuntimeError: cancelled` 退出（shutdown 路径，不是 `sample_tokens` 超时），需单独确认是否与收尾/清理相关；
- 说明 **async output copy 是致命放大器**：设备 stall 存在时，异步 copy 的事件永远不会触发，worker 主线程却已空闲等下一批 → 死锁；同步拷贝把这个依赖环打断。

## 结论
1. `VLLM_FL_SYNC_OUTPUT_COPY=1` 是**可用 workaround**，长生成负载不再挂死；
2. 代价：长生成场景 TPOT 66.8 ms（async 版无法完成，暂无同口径对比）；常规 workload 的性能影响需单独测；
3. 根本问题（rank0 设备侧 40 s stall）**仍未消除**，只是不再导致死锁；
4. 与《双机 DP8 图回放挂起》仍不是同一问题（无 `MX_COMMAND_GRAPH`，是 NDRANGE_KERNEL/MARKER）。

## 下一步
1. 用 sync copy 配置重跑 **GPQA 198 题 / max_tokens=30000**，拿到不受截断影响的真实分数；
2. 在常规 workload（512/8）上量化 sync copy 的性能代价；
3. 继续定位 40 s stall 本身（rank0 的 copy/通信流），目标是把 workaround 换成正解。

## 资产
- 开关：`VLLM_FL_SYNC_OUTPUT_COPY`（plugin `model_runner.py`，备份 `.bak-syncout`）
- 启动脚本：`19-gpqa/launch-syncout.sh`；复现：`19-gpqa/repro-syncout.sh`
- 日志：`19-gpqa/serve-syncout.log`、`19-gpqa/repro-syncout.log`
- 服务已停，8 卡 858 MiB 空闲。