# HY4 PPU-03 基线

<!-- e2e:summary:start -->

- 案例：20261027-hy4-ppu03-e2e
- 当前状态：reduced-baselines-complete; formal-reference-canceled-user-priority
- 当前候选：—
- 下一步：原路径C8基线归档；op001的C64三阶段匹配基线在optimize记录；完整参考198题>=90%延期到批次/晋级/最终

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| p1024-d1024-c64-n128 | baseline | output_throughput | — | token/s | not_run |
| p4096-d1024-c64-n128 | baseline | output_throughput | — | token/s | not_run |
| p16384-d1024-c64-n128 | baseline | output_throughput | — | token/s | not_run |
| p32768-d1024-c64-n128 | baseline | output_throughput | — | token/s | not_run |
| p1024-d1-c8-n8-prefill | baseline | total_token_throughput | 1973.5299420026088 | token/s | C8/N8 milestone; median of all 3 measured rounds |
| p1024-d1-c8-n8-prefill | baseline | p99_ttft_ms | 4111.23842054978 | ms | C8/N8 milestone; median of all 3 measured rounds |
| p1024-d1-c8-n8-prefill | baseline | mean_ttft_ms | 2534.154502209276 | ms | C8/N8 milestone; median of all 3 measured rounds |
| p1024-d1-c8-n8-prefill | baseline | duration | 4.154991432093084 | s | C8/N8 milestone; median of all 3 measured rounds |
| p1024-d1-c8-n8-prefill | baseline | total_token_throughput | 1974.1336610707233 | token/s | recovery-v2: shape coverage +12warm/3measure, process median of all rounds |
| p1024-d1-c8-n8-prefill | baseline | mean_ttft_ms | 2531.7335493164137 | ms | recovery-v2: shape coverage +12warm/3measure, process median of all rounds |
| p1024-d1-c8-n8-prefill | baseline | p99_ttft_ms | 4110.341424569488 | ms | recovery-v2: shape coverage +12warm/3measure, process median of all rounds |
| p128-d128-c8-n8-decode | baseline | total_token_throughput | 109.03902356235767 | token/s | recovery-v2 shape coverage+12warm/3measure; median of all measured rounds, round-p99 median not pooled |
| p128-d128-c8-n8-decode | baseline | output_throughput | 54.519511781178835 | token/s | recovery-v2 shape coverage+12warm/3measure; median of all measured rounds, round-p99 median not pooled |
| p128-d128-c8-n8-decode | baseline | p99_ttft_ms | 1800.4370201937854 | ms | recovery-v2 shape coverage+12warm/3measure; median of all measured rounds, round-p99 median not pooled |
| p128-d128-c8-n8-decode | baseline | p99_tpot_ms | 140.86358564634492 | ms | recovery-v2 shape coverage+12warm/3measure; median of all measured rounds, round-p99 median not pooled |
| p128-d128-c8-n8-decode | baseline | p99_itl_ms | 134.4480741303414 | ms | recovery-v2 shape coverage+12warm/3measure; median of all measured rounds, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | total_token_throughput | 428.7115513713904 | token/s | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | output_throughput | 47.63461681904337 | token/s | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | mean_ttft_ms | 2990.3866222593933 | ms | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | p99_ttft_ms | 4339.750054506585 | ms | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | p99_tpot_ms | 158.78210091919408 | ms | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | p99_itl_ms | 622.0671070273966 | ms | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |
| p1024-d128-c8-n8-mixed | baseline | mean_e2el_ms | 21277.887338772416 | ms | recovery-v2 shape coverage+12warm/3measure; all measured rounds median, round-p99 median not pooled |

<!-- e2e:summary:end -->

原路径完整参考198题任务`baseline-reference-001`已按用户性能优先要求取消；52条完成响应及原始证据保留，无正式分数/gate，heartbeat`hy4`已暂停。参考协议、198题与90%阈值不变，完整精度在改动批次/晋级/最终触发。当前候选和新C64匹配基线见[优化记录](../optimize/README.md)。

环境：PPU-03，16×PPU-ZW810E，TP16，BF16，FULL_DECODE_ONLY、11项capture、16rank各>=2次replay且观察器撤除，prefix caching关闭。独立容器镜像谱系verified、挂载parity passed；原hy4容器保留且8010服务获准临时停止。基线源与组件revision/SHA见state.yml，权重身份使用246分片size/mtime/header及小文件SHA，并非738GB全部字节哈希。

| C8/N8 milestone | 总吞吐 token/s | 输出吞吐 token/s | P99TTFT ms | P99TPOT ms | P99ITL ms | 状态 |
|---|---:|---:|---:|---:|---:|---|
| P1024/D1 Prefill | 1974.134 | 1.926 | 4110.341 | — | — | complete |
| P128/D128 Decode | 109.039 | 54.520 | 1800.437 | 140.864 | 134.448 | complete |
| P1024/D128 Mixed | 428.712 | 47.635 | 4339.750 | 158.782 | 622.067 | complete |

均为单实例固定shape覆盖后12预热+3测量，保留全部3轮；P99列是逐轮P99的中位数，非请求合并P99。TTFT/TPOT/ITL含客户端/调度残余，不能当纯设备时间。末3预热吞吐spread分别0.23%、3.09%、0.10%。Mixed meanE2EL21277.887ms；185次16卡采样的显存范围84004–84020MiB，无KV抢占。Decode短输入P99TTFT实际约1.25–1.8秒波动，严格守护波动/漂移仍可能incomplete，不能凭中位数签发B/C/R通过。

初次6轮预热Decode出现额外首token停顿与214项Triton新文件的相关线索，未准入、0测量；保存全部旧证据。恢复版统一预热契约后重测三阶段，不把冷/过渡轮改善当优化收益。

| 正式场景 | baseline性能 | 候选/回退比较 |
|---|---|---|
| P1024/D1024/C64/N128 | not_run | not_run |
| P4096/D1024/C64/N128 | not_run | not_run |
| P16384/D1024/C64/N128 | not_run | not_run |
| P32768/D1024/C64/N128 | not_run | not_run |

初始3smoke/C8/graph与默认task前10题strict10/10已记录。恢复原2048的相同10题复测为9/10，同doc8 C→B；相同payload的C1均C、C8出现B/C/D。该子集不能作为稳定100% oracle或正式参考结果，失败记录保持原样。已知答案9边界和graph均通过；完整参考198题/90%延期；用户已明确允许降低精度频率、优先受控性能探索，不以该不稳定子集阻断。

远端根：`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e`。原始性能在`results/perf/baseline-c8-recovery-002-{prefill,decode,mixed}/run-record.json`；阶段摘要在`manifests/baseline-prefill-recovery-002-summary.json`及`baseline-c8-recovery-002-{decode,mixed}-summary.json`。正式进度从`manifests/baseline-reference-001-native-run.json`映射实际UUID，不假设配置run_id等于wrapper随机UUID。全部服务/任务/数据/控制SHA见state.yml。

<!-- baseline-record-review:start -->
## 正式目标覆盖与历史测量

本节是记录审查：原测量状态与角色保持不变，不是新评测回执。`incomplete` 表示此表未闭合正式基线证据；历史、缩减或有观察器的结果须按原范围解释。

| 正式目标 | 正式基线证据状态 | 已记录指标数 | 边界 |
|---|---|---:|---|
| p1024-d1024-c64-n128 | incomplete | 1 | 已列出原始观测；是否满足正式基线契约仍以原回执和稳态/身份条件为准。 |
| p4096-d1024-c64-n128 | incomplete | 1 | 已列出原始观测；是否满足正式基线契约仍以原回执和稳态/身份条件为准。 |
| p16384-d1024-c64-n128 | incomplete | 1 | 已列出原始观测；是否满足正式基线契约仍以原回执和稳态/身份条件为准。 |
| p32768-d1024-c64-n128 | incomplete | 1 | 已列出原始观测；是否满足正式基线契约仍以原回执和稳态/身份条件为准。 |

数值见上方由 `state.yml/metrics` 生成的指标表；每条新增指标保留 source_pointer，外部原件按原 evidence 查阅。
<!-- baseline-record-review:end -->
