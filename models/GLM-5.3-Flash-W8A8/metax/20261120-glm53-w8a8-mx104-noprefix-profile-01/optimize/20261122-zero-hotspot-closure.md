# ① zero_ 热点闭环（2026-11-22，mx-125）

## 结论：44% 的 zero_ 是冷启动/autotune 开销，不是稳态热点

| trace | 设备 kernel 总时长 | zero_persistent_kernel | 占比 | 次数 |
|---|---|---|---|---|
| cold-01（首轮 profiled，冷） | 24.379 s | 10.945 s | 44.89% | 71 643 |
| warm-01（同 workload 第二轮，暖） | 5.301 s | 0.003 s | 0.05% | 912 |
| 干净重启后单条请求（60M 元素阈值 hook） | - | 0 次命中 | - | 0 |

- 同一配置、同一 workload，仅是否冷启动不同，zero_ 从 44.89% 掉到 0.05%；
- 干净实例（caches 已暖）上用 FlagGems _launch_zero 内部 hook、阈值 numel >= 60,000,000，发正常请求后 0 次命中，说明稳态推理路径没有 128 MiB 级 zero；
- 之前看到的 122 009 次 x 159 us 属 FlagGems autotune/JIT 首轮编译期行为（对候选实现 benchmark 时反复清 buffer），是一次性启动成本。

## 采集方法（可复用）

torch profiler with_stack=true 在本平台不可用（引擎 init 卡在 mxkwCreateQueueBlock ioctl timeout）；运行时 monkeypatch torch.zeros/full/Tensor.zero_ 会破坏 dynamo fake-tensor 追踪。

可用方式：在 /opt/FlagGems/src/flag_gems/runtime/backend/_metax/ops/zero.py 的 _launch_zero 里注入诊断（模块顶层 import zdbg.py，避免每次调用走 import lock），打印 numel/shape/traceback，阈值可调。诊断已回滚（grep -c zdbg = 0）。

## 对 ②（黑名单）的影响

- 黑名单 zero_/zero 对稳态吞吐没有收益（0.05% -> 最多省 0.05%）；
- 只可能缩短冷启动 autotune；对症做法是 enable_jit_warmup=true 或预热/持久化 tune 数据库，而不是关算子；
- 同理不建议关 int8 smm/bmm/fused_moe（这些才是稳态热点）。

## 环境状态

- 服务已停，FlagGems hook 已回滚，8 张 C550 回到 858 MiB 空闲基线；
- 125 容器 glm5.3-flash-w8a8 保持与 104 逐字节一致的适配状态。
