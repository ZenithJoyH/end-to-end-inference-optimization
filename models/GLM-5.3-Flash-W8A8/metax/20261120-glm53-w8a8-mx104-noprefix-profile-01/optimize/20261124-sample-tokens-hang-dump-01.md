# sample_tokens 挂起：hangDump 第一轮解析（2026-11-24，mx-125）

## 已确认事实
1. 用 `MACA_EXT_MONITOR_HANG_TIMEOUT=40` 启动后，挂起可复现且 **SDK 产生告警**：
   - 8 条 `[Alarm] cmd:... (MX_COMMAND_NDRANGE_KERNEL snapshot_id:4622xx isMemcpy:0) submitted for more than 40s. It might hang.`
   - 类型是 **`MX_COMMAND_NDRANGE_KERNEL`（普通 kernel 提交）**，**不是** `MX_COMMAND_GRAPH`；snapshot_id 落在 462224–462249。
2. **hangDump 已落盘**：容器内 `/root/mxlog/snapshot/hangDump.<pid>.<ts>.log`（8 个 worker，含 `_1` 变体，单文件约 31.7 MB）。
3. 但 **dump 被截断**（JSON 在 `snapshots.streams` 段中途结束，尾部不完整），`streams[*].hostQueue.submitedCommands` 在这份 dump 里是空列表，因此**无法从这份 dump 定出队列内的第一个未完成节点**。
4. 从截断 JSON 中可抢救出 112 个 command 对象，**全部 `status=2`（未完成）**，kernel 名包括：
   - `_index_jit_function`（indexer 相关 JIT）
   - `rand_kernel`、`full_kernel_scale`、`_copy_kernel_kernel_rank_3`、`linear_kernel`（典型 sampling/logits 处理链）
   - **`mcclKernel_AllGather_RING_SIMPLE_Sum_int8_t`**（MCCL int8 AllGather）
   - 这些对象的 `waitList` 均为空、`signalTracker` 均为 null（截断段里没有信号等待信息）。

## 判断（阶段性）
- 卡住的命令集合以 **sampling 链路** 为主（rand/full/copy/linear）+ 一条 **int8 AllGather**，与线上表现 `TimeoutError: RPC call to sample_tokens timed out` 高度一致；
- 说明挂起点在生成阶段的采样/集合通信附近，而不是图回放提交失败（也没有 `MX_COMMAND_GRAPH` 告警），**与《双机 DP8 图回放挂起》不是同一问题**；
- 但由于 dump 截断，仍缺"第一个未完成 kernel + 等待信号"的直接证据。

## 下一步（拿到完整证据）
1. **缩小触发规模**：单请求、长输出（降低显存/命令量），使 hangDump 能完整写完；再按 `snapshot_id` 找第一个未完成节点；
2. **并行 py-spy**：重启看门狗（4 小时窗口），复现时抓 8 个 worker + EngineCore 的 Python 栈，定位是哪个 op/集合通信在等；
3. 若确认卡在 `mcclKernel_AllGather_..._int8_t`，重点查：TP8 下 logits/采样相关的 AllGather 与 int8 量化路径是否与某个 shape（长 decode、单 token）组合触发死锁；
4. 可对比 `MACA_EXT_GRAPH_LAUNCH_MODE=0`（已证实对 init 挂起无效）与 `--enforce-eager` 下的复现情况，单变量区分"图相关"还是"kernel/通信相关"。

## 当前状态
- 服务已停，8 卡 858 MiB 空闲；
- 资产：`19-gpqa/serve-hangmon.log`（含 8 条 Alarm）、`/root/mxlog/snapshot/hangDump.*`（8 个截断 dump）、`19-gpqa/launch-32k-hangmon.sh`、`19-gpqa/repro-longgen.sh`。