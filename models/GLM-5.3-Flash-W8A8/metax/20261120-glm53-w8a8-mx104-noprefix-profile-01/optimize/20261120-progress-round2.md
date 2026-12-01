# 20261120 进展：zero_ 定位、rank 不均衡、sparse MLA 分层（第 2 轮）

环境：mx-104 已不可达（No route to host），全部实验迁到 **mx-125**（经 mx-117 跳板，容器 `glm5.3-flash-w8a8`，与 104 逐字节一致）。

## 1. zero_ 44% 的定位进展（未闭环）

已确认与排除的方法：

| 方法 | 结果 |
|---|---|
| torch profiler `with_stack=true` | 该平台不可用：引擎 init 卡在 `mxkwCreateQueueBlock ... ioctl create queue block timeout` 重试循环，无法产出 trace |
| 运行时 monkeypatch `torch.Tensor.zero_` / `torch.zeros` / `torch.full`（sitecustomize） | 破坏 dynamo fake-tensor 追踪，引擎 init 失败：`Dynamo failed to run FX node ... Tensor on device cpu is not on the expected device` |
| **在 FlagGems 的 aten override 内部打 hook**（`/opt/FlagGems/src/flag_gems/runtime/backend/_metax/ops/zero.py` 的 `_launch_zero` 里调诊断函数打印 numel/shape/traceback） | **有效**：成功抓到调用栈 |

用该 hook 抓到的首批记录（引擎 init 阶段）：

```
[ZP3] numel=8388608 shape=(2048, 4096) dtype=torch.bfloat16
  ... vllm_fl/worker/worker.py:537 init_device
  ... vllm_fl/worker/model_runner.py:958  self.inputs_embeds = self._make_buffer(...)
  ... vllm_fl/worker/model_runner.py:1224 _make_buffer -> CpuGpuBuffer
  ... vllm/v1/utils.py:126  __init__
```

即：init 期存在**插件侧** (`ModelRunnerFL`) 的 `CpuGpuBuffer` 清零（(2048,4096) bf16 = 16 MiB，一次性，属正常）。热点的 128 MiB（67 108 864 元素）清零尚未抓到，因为把判定阈值改成 60M 后引擎在 18:11 完成 graph capture 后卡在 init 尾段（同样的 mxkw queue timeout 症状），请求无法运行。

当前状态：FlagGems 的调试 hook 已回滚（`grep -c zdbg = 0`），服务已停，8 卡回到 858 MiB 空闲。

下一步（一条命令即可闭环）：
1. 干净重启一次（`10-runs-125/launch-smoke.sh`），确认 ready；
2. 发 1 条请求（`10-runs-125/smoke-request.sh`）；
3. `grep -a -A30 ZP3 smoke-01-serve.log` 读栈，即得到 67 108 864 元素的分配点。

## 2. rank 不均衡（已定论）

把 8 个 rank 的 273 次 allreduce 按序号对齐后：

| rank | 平均晚到 | allreduce 时长中位 | 非通信设备时间 |
|---|---|---|---|
| 0 | 59 ms（中位 22.6 ms） | 0.13 ms | 2.677 s |
| 1–7 | 1.7–38 ms（中位 ≈0） | 22.7 ms | 2.668 s |

- 每次 allreduce 各 rank **结束时间几乎相同**，rank0 总是最后到；
- 其余 rank 早到后在 mccl kernel 内自旋等待，故其 allreduce 累计时间被放大到 16–18 s；
- 各 rank 非通信计算量一致（2.677 vs 2.668 s）。

结论：**rank0 是该次运行的 straggler**，瓶颈在 rank0 每层多出的主机侧时间（约 22 ms/层，个别点 1.7–5 s），不是"rank1 通信慢 7 倍"。

新增环境事实：**GPU 0–3 在 NUMA node 0，GPU 4–7 在 NUMA node 1**（`/sys/bus/pci/devices/.../numa_node`），TP8 跨 socket，集合通信天然变慢，也是放大等待的因素之一。

EP 不会解决：EP 换掉的是 MoE 专家切分，sparse MLA/dense层/MLA 的 TP allreduce 仍在，且会新增 dispatch/combine 的 all-to-all 同步对。

## 3. Sparse MLA 适配分层（结论）

`metax/impl/attention/mla/flashmla_sparse.py` 目前同时承担 backend 注册、impl 适配、FGV 调用三件事。按插件既有设计应拆为：
- `dispatch/backends/flaggems/impl/attention.py`（或 `mla.py`）：注册 `FLASHMLA_SPARSE` 的 FlagGems 实现，import `flaggems_vllm.flash_mla_sparse_fwd`；
- `vendor/metax`：只保留 `supports_compute_capability()` / backend 选择，不 import FGV；
- head 16→64 padding、kv/topk view 与 -1 语义下沉到 `FlagGems-vllm.flash_mla_sparse_fwd`（接受 actual_num_heads 自行 pad）。
参照现有 `dispatch/backends/flaggems/impl/mla.py`（已 `from flaggems_vllm import flash_attn_varlen_func, flash_mla`）。
