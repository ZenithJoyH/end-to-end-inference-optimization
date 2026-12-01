# sample_tokens 挂起：单请求 vs 并发长生成复现（2026-11-24，mx-125）

## 实验设计
- 服务：32K 上下文、TP8、FULL_AND_PIECEWISE、`MACA_EXT_MONITOR_HANG_TIMEOUT=40`；
- 看门狗 v2：`/health` 连续 3 次非 200 即抓 8 worker + EngineCore 的 py-spy 栈（3 轮）。

## 实验结果一：单请求 30K 输出 —— 不复现
- 单请求 `max_tokens=30000` + `ignore_eos=true`；
- 结果：**成功完成，30000 completion tokens，耗时 1133.3 s**，无 alarm、无挂起；
- 结论：**长 decode 本身不足以触发挂起**。

## 实验结果二：C16 × 30K 输出 —— 稳定复现
- `vllm bench serve`：16 请求、C16、input 256、**output 30000、ignore_eos**；
- 约 10–15 分钟后挂起，SDK 告警 16 条：
  - `MX_COMMAND_MARKER snapshot_id:11194199/11194356/11194803/11195260/11195846 ...`
  - `MX_COMMAND_NDRANGE_KERNEL snapshot_id:11193990/11194075/11194147/11194594/11195051/11195637 ...`
  - 提交后 >40 s 未完成（18:58:05 报警 → 实际提交约 18:57:25）；
- 19:00:48 服务日志：`No available shared memory broadcast block found in 60 seconds`（worker 已停止回传）；
- 19:01:47 `TimeoutError: RPC call to sample_tokens timed out` → `EngineDeadError`；
- 16 条 alarm 类型混合 **MARKER（跨流依赖同步标记）** 与 **NDRANGE_KERNEL（普通计算 kernel）**。

## py-spy 抓到的是什么（19:02:43）
worker 主线程已经进入 **shutdown 路径**并卡住：
```
Thread ... (active): "MainThread"
    synchronize (torch/accelerator/__init__.py:262)
    ModelRunnerFL._cleanup_profiling_kv_cache (vllm_fl/worker/model_runner.py:7074)
    ModelRunnerFL.shutdown (vllm_fl/worker/model_runner.py:7055)
    WorkerFL.shutdown (vllm_fl/worker/worker.py:1587)
    WorkerProc.shutdown (vllm/v1/executor/multiproc_executor.py:828)
```
另一个线程：
```
Thread ... (active): "WorkerAsyncOutputCopy"
    Event.synchronize (torch/cuda/streams.py:245)
    AsyncGPUModelRunnerOutput.get_output (vllm_fl/worker/model_runner.py:433)
```
→ 说明**设备侧确实有未完成命令**（synchronize 永远等不到），但看门狗触发太晚（19:02），抓到的是崩溃后的 shutdown，而不是冻结瞬间。

## hangDump 仍然不可用
- 本轮新增 6 个 dump（`hangDump.*1795517887*`，约 31.8 MB），**仍被截断**在同一结构位置（`snapshots.streams` 中途），无法给出队列内第一个未完成节点。

## 结论（阶段性）
1. 触发条件 = **并发长生成（C16 × 30K）**，单请求不触发；
2. 挂起形态：MARKER + NDRANGE_KERNEL 提交后不完成 → worker 不回传 → `sample_tokens` RPC 超时 → EngineDead → shutdown 卡在 `torch.synchronize`；
3. 与《双机 DP8 图回放挂起》不同（无 `MX_COMMAND_GRAPH` 告警）；
4. 下一步需要"冻结瞬间"的栈：看门狗要改为**周期性采样**（例如每 30–60 s 抓一次，滚动保留），而不是等 health 掉下来。

## 当前状态
- 复现进程与服务已清理，8 卡 858 MiB 空闲；
- 资产：`19-gpqa/serve-hangmon.log`（16 alarms + timeout 栈）、`19-gpqa/hang2-watch.log`（py-spy 栈）、`/root/mxlog/snapshot/hangDump.*1795517887*`。