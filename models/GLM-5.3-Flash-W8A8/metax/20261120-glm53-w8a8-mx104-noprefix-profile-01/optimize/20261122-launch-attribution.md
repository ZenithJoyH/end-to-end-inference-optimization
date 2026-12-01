# 第 1 步：rank0 每段 launch/dispatch 耗时量化（2026-11-22，mx-125）

## 1. 先排除 rank 专属下发开销
逐 rank 统计整条 trace 的事件总数（A-default，8 rank）：

| 项 | rank0 | rank1 | rank2-7 |
|---|---|---|---|
| kernel 事件 | 186 410 | 186 481 | 186 410 |
| mcModuleLaunchKernel | 52 568 | 52 639 | 52 568 |
| mcGraphLaunch | 8 | 8 | 8 |
| mcPointerGetAttribute | 131 129 | 131 246 | 131 129 |
| mcStreamSynchronize | 58 | 58 | 58 |
| 全部 trace 事件 | 1 192 242 | 1 192 971 | 约 1.19M |

结论：各 rank 的 kernel/launch/runtime 调用总量完全一致，不存在 rank0 专属的额外下发。之前 rank0 每窗口 187 次 launch vs rank1 39 次是相位假象——rank1 在集合通信自旋期间就已把下一段 kernel 发完，这些 launch 落在窗口之外；rank0 作为配速者只能在窗口内发。

## 2. rank0 单段（第 200 次 allreduce 前后，31.56 ms）的时间构成

| 组成 | 时长 | 占比 |
|---|---|---|
| GPU kernel 执行 | 6.98 ms | 22% |
| mcModuleLaunchKernel（launch API 自身） | 2.37 ms | 7.5% |
| mcPointerGetAttribute / ctx / stream 查询 | 约 0.5 ms | 1.6% |
| 175 个顶层小 eager op（aten::to/view/mul/add/einsum 等，每个 0.1-0.6 ms） | 约 21.7 ms | 69% |

整条 trace 尺度：launch API 合计 569 ms / 31.3 s = 1.8%，launch API 本身不是大头。

## 3. 结论

1. 每层（2 个 allreduce 段）约 31 ms，其中真正 GPU kernel 只有 7 ms，GPU 空闲约 3/4；
2. 主要成本是每段约 175 个串行小 eager 主机算子（每层约 350 个顶层 op、约 200 个 kernel），每个 0.1-0.6 ms，合计约 70%；
3. 不是 launch API、不是通信（rank0 自身 allreduce 0.13 ms）、不是 cudagraph 模式（三种模式墙钟 30.27/30.47/30.98 ms 一致）；
4. 与 @eager_break_during_capture 吻合：GDN/KDA 的 _forward 被显式排除在 graph capture 之外，因此这些 Python/eager 段在任何图模式下都不会被捕获，图模式无法降低它们。

## 4. 下一步候选

- 减少每层算子数：mHC comb/Sinkhorn 链（(tokens,4,4) 的 bmm + sum/div/mul 序列）、aten::to/view/as_strided 的 layout 抖动，优先融合；
- 把这些段纳入图：评估去掉 eager_break_during_capture 或对 KDA 段做 piecewise capture 的可行性与正确性；
- 用 py-spy/pyinstrument 抓 rank0 worker 的 Python 栈，确认 175 个顶层 op 的具体归属（模型层 vs plugin vs FlagGems 包装）。

## 证据
- trace：12-mapping/traces-A-default/（8 rank）
- 脚本：12-mapping/launchattr.py、launchcount.py、rankcounts.py、toplevel.py
