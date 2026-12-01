# sample_tokens 挂起：冻结瞬间栈已抓到（2026-11-24，mx-125）

## 复现方式
- 服务：32K、TP8、FULL_AND_PIECEWISE、`MACA_EXT_MONITOR_HANG_TIMEOUT=40`；
- 看门狗 v3：**每 45 s 周期采样** 8 个 worker + EngineCore 的 py-spy 栈（滚动写入 `19-gpqa/hang3-samples.log`）；
- 负载：`vllm bench serve`，16 请求、C16、input 256、output **30000**、`ignore_eos`；
- 挂起复现时间：约 20:49:40–20:50:26（启动后约 13 分钟）。

## 冻结瞬间的栈（关键证据）

采样时间轴（每 45 s 一条）：
```
SAMPLE 5  20:42:05 health=200 alarms=0   TP0 copy: Condition.wait
SAMPLE 6  20:42:50 health=200 alarms=0   TP0 copy: Event.synchronize  <-- 开始卡住
SAMPLE 7..15 (20:43:36 - 20:49:40) health=200 alarms=0   TP0 copy: Event.synchronize
SAMPLE 16 20:50:26 health=200 alarms=16  TP0 copy: Event.synchronize
```

SAMPLE 15（挂起前最后一个正常采样，20:49:40）的形态：
- **Worker_TP0** 的 `WorkerAsyncOutputCopy` 线程：**(active) `Event.synchronize (torch/cuda/streams.py:245)`**，对应
  `AsyncGPUModelRunnerOutput.get_output (vllm_fl/worker/model_runner.py:433)`；
- **其余 TP1–TP7** 的 MainThread 全部 idle，卡在 `shm_broadcast.SpinCondition.wait → MessageQueue.acquire_read`（等下一批输入）；
- **EngineCore** MainThread idle，卡在 `FutureWrapper._wait_for_response`（等 worker 回包）。

即：**rank0（TP0）的输出拷贝事件永远不触发** → TP0 不回传采样结果 → EngineCore 等不到响应 → 15 分钟后 `sample_tokens` RPC 超时 → EngineDead → shutdown 卡在 `torch.synchronize`。

## SDK 告警（20:50:26 出现，16 条）
- `MX_COMMAND_MARKER snapshot_id:11194199 / 11194356 / 11194803 / 11195260 / 11195846 …`
- `MX_COMMAND_NDRANGE_KERNEL snapshot_id:11193990 / 11194147 / 11194594 / 11195051 / 11195637 …`
- 均为提交后 >40 s 未完成；**无 `MX_COMMAND_GRAPH`** → 进一步排除《双机 DP8 图回放挂起》同因。

## 结论
1. 触发条件：**并发长生成（C16×30K）**；单请求 30K 不复现（1133 s 正常完成）；
2. 冻结点：**TP0（逻辑 rank0）的 async output copy 事件不完成**，不是全部 rank 的集合通信超时；
3. 与之前"straggler 跟随逻辑 rank0"的现象一致（设备映射 A/B 实验里换卡不改行为），说明问题绑定 **rank0 的流/事件**，而不是某张物理卡；
4. hangDump 仍被截断（`snapshots.streams` 中途），且告警 snapshot_id 在 dump 中检索不到，暂无法从 dump 拿到 kernel 名。

## 下一步建议
1. **给 async output copy 加埋点**：在 `AsyncGPUModelRunnerOutput.get_output` 的 `Event.synchronize()` 前后打印 step id / stream id / event 状态，定位是哪一步的事件不触发、事件记录在哪个流上；
2. **A/B 关掉 async output copy**（plugin 内改成同步拷贝）验证是否消除挂起——若消除，即可作为 workaround，并把问题精确定位到该机制；
3. 结合 `_cleanup_profiling_kv_cache` 里的 `torch.accelerator.synchronize` 卡死，检查是否存在 **流/事件复用**（例如 profiling KV cache 与 output copy 共用流）导致的依赖环。

## 资产
- `19-gpqa/hang3-samples.log`（周期采样，含冻结瞬间 8 worker + EngineCore 栈）
- `19-gpqa/serve-hangmon.log`（16 条 alarm + sample_tokens 超时栈）
- `19-gpqa/watchdog3.sh`（周期采样看门狗）
- 服务已停，8 卡 858 MiB 空闲。