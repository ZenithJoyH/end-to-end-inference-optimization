# 图模式单变量对照：eager / PIECEWISE / FULL_AND_PIECEWISE（2026-11-22，mx-125）

## 问题
rank0 每两次 allreduce 之间比其它 rank 多约 23 ms，这多出来的主机路径是否随 cudagraph 模式消失？

## 设置
只改图模式，其余冻结：同容器/代码、TP8、8192、block 64、gmu 0.90、capture 64、--no-enable-prefix-caching、同一 workload（I512/O8/C8/N8, seed 42）。
三个配置：C = --enforce-eager；D = cudagraph_mode=PIECEWISE；A = FULL_AND_PIECEWISE（已有）。

## 结果：每两次 allreduce 之间的墙钟时间（8 rank 全部相同）

| 模式 | 每段墙钟中位 | rank0 段内 kernel 合计 | rank1-7 段内 kernel 合计 |
|---|---|---|---|
| FULL_AND_PIECEWISE | 30.98 ms | 10.49 ms | 29.9-30.3 ms |
| PIECEWISE | 30.27 ms | 7.14 ms | 29.4-29.6 ms |
| enforce-eager | 30.47 ms | 6.44 ms | 29.0-30.0 ms |

## 结论

1. rank0 的额外主机路径不随图模式消失：三种模式每段墙钟几乎一致（30.27 / 30.47 / 30.98 ms），8 个 rank 也完全一致。
2. 不是 cudagraph 的问题：图模式只改变了 rank0 段内被计入 kernel 的量（10.49 -> 7.14 -> 6.44 ms），没有改变每段总时长。
3. 也不是通信带宽问题：rank0 自身 allreduce 只有 0.13 ms；rank1-7 的约 22 ms 是等待 rank0 期间在 mccl kernel 内自旋。
4. 真实结构：每段约 30.5 ms，其中 rank0 只有 6.4-10.5 ms 在跑 kernel，其余 20-24 ms 是 kernel 之间的主机侧下发空泡；其它 rank 先把 kernel 发完，然后在集合通信里等 rank0。
5. 可优化目标是每层约 200 次 kernel 的主机下发/同步开销（平均约 100 us/kernel），而不是图模式、mccl 算法或 EP。

## 附：前一轮结论的修正
- rank0 是 pace-setter、别的卡等它仍成立，但更准确的说法是：rank0 的主机下发最慢，其它 rank 的等待被记到了 mccl kernel 上；
- rank0 有 2362 次 >2 ms 的 aten::mul 是统计口径错误，已修正（见 20261122-long-mul-shapes.md）。

## 证据
- A：12-mapping/traces-A-default/，D：12-mapping/traces-D-piecewise/，eager：08-profiling/traces-eager/（104 同代码同 TP8）
- 分析脚本：12-mapping/iter.py（每段墙钟 + kernel 合计）
- 运行指标（profiler 在环，仅归因）：A 43.65 s / TTFT 40.4 s；D 50.03 s / TTFT 45.9 s；eager 首请求极慢且 profiled 轮失败，仅用其 trace 做结构对照
