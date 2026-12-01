# rank0 长耗时 aten::mul 的 shape 与时间分布（2026-11-22）

## 先修正一个错误
上一轮报告里的"rank0 在间隙内 >2 ms 的 aten::mul 有 2362 次（8.0 s），rank1 只有 618 次"是统计口径错误：脚本按"事件与间隙窗口相交"统计，一个跨越上千个窗口的长事件被每个窗口各计一次。逐事件重算后结果完全不同。

## 逐事件结果（A-default trace，dur > 2 ms 的 aten::mul）

| rank | t | dur | Input Dims | Input type | 备注 |
|---|---|---|---|---|---|
| 0 | 4.66 s | 2968 ms | (512, 24) x (512, 1) | float, float | 阻塞等待 |
| 0 | 7.63 s | 2.06 ms | (512, 4) x () | float, float | 正常 |
| 0 | 7.64 s | 2429 ms | (512, 4) x () | float, double | 阻塞等待 |
| 0 | 24.17 s | 2634 ms | (512, 256) x () | bf16, double | 父算子 vllm::moe_forward_shared |
| 0 | 31.63 s | 2.11 ms | (2048, 24) x (2048, 1) | float, float | 正常 |
| 0 | 40.34 s | 2.34 ms | (1541, 4) x () | float, float | 正常 |
| 1 | 2.61 s | 2.30 ms | (512, 24) x (512, 1) | float, float | 正常 |
| 1 | 12.47 s | 3316 ms | (512, 24) x (512, 1) | float, float | 阻塞等待 |
| 1 | 15.80 s | 2511 ms | (512, 4) x () | float, double | 阻塞等待 |
| 1 | 18.33 s | 2645 ms | (512, 256) x () | bf16, double | 父算子 vllm::moe_forward_shared |
| 1 | 31.72 s | 2.05 ms | (2048, 24) x (2048, 1) | float, float | 正常 |
| 1 | 40.31 s | 2.39 ms | (1541, 4) x () | float, float | 正常 |

要点：
1. 两个 rank 的长 mul 集合相同：(512,24)x(512,1)、(512,4)x标量、(512,256)bf16 x 标量（后者在 vllm::moe_forward_shared 下）；
2. 都只出现在首请求/预热阶段（t=2.6-24.2 s），不是每层/每 step 稳定现象；
3. 2.4-3.3 s 的时长是阻塞等待（等 device 队列/编译），不是真的在算 512x4 乘法；
4. 因此它们不能解释 rank0 每层多出的 23 ms，上一轮把这条当作 rank0 专属主机路径是错的。

shape 归属推测（待证）：(tokens,24)、(tokens,4) 对应 GLM5 mHC hc_mult=4 相关矩阵；(tokens,256) 在 moe_forward_shared 下，属 MoE 路由/缩放路径。

## rank0 每层 23 ms 的实际落点（本轮新增证据）

对第 200 个 allreduce 前后同一段（同样 200 个 kernel）做窗口拆分：

| 项 | rank0 | rank1 |
|---|---|---|
| 窗口时长 | 31.56 ms | 10.96 ms |
| kernel 数 / kernel 总时长 | 200 / 10.53 ms | 200 / 10.50 ms |
| cpu_op 数 | 706 | 240 |
| cuda_runtime 调用数 | 1142 | 540 |
| user_annotation | 1（CompiledFxGraph） | 0 |

即：同样的 200 个 kernel、几乎一样的设备时间，rank0 多花 20.6 ms，且伴随 3 倍 cpu_op、2 倍 runtime 调用；设备侧最大空闲间隙只有 0.2-0.4 ms，说明时间不在 kernel 之间等设备，而在主机侧下发/图调度路径。

下一步候选：
- 用 --enforce-eager 与 cudagraph_mode=PIECEWISE 对照，看 rank0 额外主机路径是否与图模式/图注解绑定；
- 对比 rank0 与 rank1 的 CompiledFxGraph 调用次数与时长；
- 检查 rank0 是否承担额外的 input/metadata 广播或 sampling 主机工作。
