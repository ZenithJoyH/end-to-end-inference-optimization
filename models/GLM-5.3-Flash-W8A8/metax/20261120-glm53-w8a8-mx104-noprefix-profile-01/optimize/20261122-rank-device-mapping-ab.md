# ③ rank/device 映射单变量实验（2026-11-22，mx-125）

## 变量
只改设备可见顺序：A = 默认 (rank i -> 物理 GPU i)；B = CUDA_VISIBLE_DEVICES=7,6,5,4,3,2,1,0（rank0 -> 物理 GPU7）。
其余全部冻结：同容器/镜像/代码、TP8、max-model-len 8192、block 64、gmu 0.90、FULL_AND_PIECEWISE、max-capture 64、--no-enable-prefix-caching、同一 workload（I512/O8/C8/N8, seed 42）、同一 torch profiler 配置。
映射经 PID 与 mx-smi 核对：A 中 rank0=GPU0，B 中 rank0=GPU7。

## 结果（273 次 allreduce 对齐）

| run | rank | 中位起始 lag | 中位结束 lag | 自身 allreduce 中位时长 |
|---|---|---|---|---|
| A 默认 | rank0 | 0（基准） | 0 | 0.13 ms |
| A 默认 | rank1-7 | -20.4 ~ -20.8 ms（先到） | 0.00 | ~22.0 ms |
| B 反序 | rank0 | 0（基准） | 0 | 0.13 ms |
| B 反序 | rank1-7 | -21.2 ~ -21.6 ms（先到） | 0.00 | ~22.0 ms |

结论 1：所有 rank 的 allreduce 结束时间完全一致（end lag 0.00，p90 0.00）；rank1-7 只是先开始、在 mccl kernel 里自旋等待。不存在 rank1 通信慢。

结论 2：straggler 跟随逻辑 rank0，而不是物理 GPU0。B 中 rank0 跑在物理 GPU7 上，行为完全不变。物理设备/NUMA 位置不是主因。

结论 3：rank0 每次集合通信前的计算间隙显著更长：

| run | rank0 计算间隙中位 | rank1-7 计算间隙中位 |
|---|---|---|
| A | 30.61 ms | 7.40-10.87 ms |
| B | 30.83 ms | 7.38-10.18 ms |

同一间隙内 kernel 数与 kernel 总时长几乎相同（rank0 200 个/6.98 ms vs rank1 200 个/6.95 ms），说明 rank0 多出的约 23 ms 是设备空闲/主机侧停顿，不是多算了算子。

结论 4（**已修正**）：之前写的"rank0 有 2362 次 >2 ms 的 aten::mul"是窗口重叠重复计数造成的错误（同一个跨多个窗口的长事件被每个窗口各计一次）。实际两个 rank 各只有 6-7 个 >2 ms 的 mul，shape 相同、都发生在首请求/预热阶段（t=4.7/7.6/24.2 s），是队列阻塞等待，**与 rank0 每层 23 ms 无关**。详见 20261122-long-mul-shapes.md。

## 排除项

- EP 不会解决：EP 只改 MoE 专家切分，sparse MLA / dense / MLA 的 TP allreduce 仍在；rank0 的 per-step 主机停顿与 EP 无关。
- mccl 算法/拓扑不是首要矛盾：所有 rank 同时完成，真实交换约 0.1 ms 级。

## 证据

- trace：/public-flash/jinghao/glm5.3-flash/12-mapping/traces-A-default/、traces-B-reversed/
- 日志：12-mapping/serve-A-default.log、serve-B-reversed.log
- 分析脚本：12-mapping/analyze.py、endcheck.py、gaps.py、gapdetail.py、hostgap.py
- 运行指标：A 43.65 s / TTFT 40.4 s / TPOT 458 ms；B 34.18 s / TTFT 31.1 s / TPOT 428 ms（profiler 在环，仅归因；A/B 绝对差异含实例间波动）
