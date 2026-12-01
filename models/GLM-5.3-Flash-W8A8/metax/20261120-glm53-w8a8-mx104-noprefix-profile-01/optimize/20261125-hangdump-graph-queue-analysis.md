# hangDump 解析突破：卡住的是 compute 队列上的 MX_COMMAND_GRAPH（2026-11-25，mx-125）

## 方法
之前 dump 整体 JSON 被截断无法 json.load；改为按 submitedCommands 数组做花括号配对局部解析，从最新完整 dump（/root/mxlog/snapshot/hangDump.3898136.1795571438_1.log，无 patch 的 GLM5 运行）中恢复队列内容。

## 关键发现
卡住的 compute 队列（deviceId=5，hostQueue 342）在挂起瞬间有 155 条命令全部 status=2（未完成），前 16 条顺序：

```
#0  NDRANGE_KERNEL  fill_scalar_func_kernel_rank_1
#1  MX_COMMAND_GRAPH                    (无 waitList，replay 不返回)
#2  NDRANGE_KERNEL  _index_jit_function
#3  NDRANGE_KERNEL  linear_kernel
#4  NDRANGE_KERNEL  _Z31mcclkernel_AllGather_FC8_int8_t6fcinfo   (MCCL int8 AllGather)
#5  NDRANGE_KERNEL  _copy_kernel_kernel_rank_3
#6  NDRANGE_KERNEL  _to_copy_func_kernel_rank_1
#7  NDRANGE_KERNEL  true_div_func_kernel_rank_2
#8  NDRANGE_KERNEL  zeros_kernel
#9  NDRANGE_KERNEL  compute_global_hist_kernel        (MoE topk/align 类)
#10 NDRANGE_KERNEL  reduce_then_scan_root_scan_kernel_row
#11 NDRANGE_KERNEL  softmax_kernel_inner
#12 NDRANGE_KERNEL  fused_exponential_kernel_opt
#13 NDRANGE_KERNEL  argmax_kernel_inner
#14 NDRANGE_KERNEL  _to_copy_func_kernel_rank_1
#15 MX_INTERNAL_MARKER  objId=3807510   (async output copy 的 MARKER 在等它)
```

另一条队列（hostQueue 1827）：
```
MX_COMMAND_MARKER objId=3807237 waitList=[MX_INTERNAL_MARKER 3807236 (queue 342)]
MX_COMMAND_COPY_BUFFER objId=3807238
```
即：输出拷贝的 MARKER 依赖 compute 队列 342 的 internal marker，compute 队列不推进导致拷贝永不完成，Event.synchronize 永远卡住，最终 sample_tokens 超时。

## 判读
1. 头号嫌疑是 MX_COMMAND_GRAPH（#1）：它没有 waitList，但排在它后面的 150+ 条命令全部未完成，说明 graph replay 没有返回；
2. 这与用户提供的《双机 DP8 图回放挂起》是同一类问题（graph replay 不完成）。此前我们因为 alarm 文案是 MX_COMMAND_NDRANGE_KERNEL 而误判为不同问题——实际是 graph 卡住后，后续 kernel 提交了但永远执行不到，才触发 NDRANGE 的 40 s 告警；
3. 之前 MACA_EXT_GRAPH_LAUNCH_MODE=0 那次无效测试实际发生在启动挂起场景，且当时 dump 被截断、没有队列信息，不能作为该 workaround 无效的证据；
4. eager 模式（无 graph）下命令被 Cancel 后恢复，也印证了 graph 是致命环节；
5. 队列里同时出现 MCCL int8 AllGather 与 MoE topk/align 类 kernel，说明该 graph 段包含 MoE 通信；但根因是 graph 级的执行不返回，而非单个 kernel 的数学错误。

## 下一步（高优先级）
1. 在图模式下重测 MACA_EXT_GRAPH_LAUNCH_MODE=0（C16x30K，hangmon 打开）——这是 DP8 报告验证过的 workaround，现在有了 graph 卡住的直接证据，值得正式复测；
2. 若无效，再试 MACA_GRAPH_LAUNCH_MODE，或降低 capture 尺寸 / 关闭 FULL graph 只保留 PIECEWISE；
3. 把 graph 卡住 + 后续 kernel alarm 的因果链整理给沐曦，附 deviceId=5、queue 342 与 snapshot_id 3807191。