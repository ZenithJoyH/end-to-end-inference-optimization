# mHC 优化地图

## Decode pre backend 替换

| 字段 | 决策 |
|---|---|
| 信号 | 端到端 phase trace 中 `mhc_pre` 是稳定热点，且候选实现能在真实 shape 上复现明显延迟差异。 |
| 匹配键 | stage=Decode、hc_mult、hidden、dtype、residual layout、TP、graph 模式、目标平台和实际 dispatch 均须一致。 |
| 机制 | 替换 pre 实现，减少每层 RMSNorm、mix 生成与 residual 聚合的 kernel 时间；不改变模型语义。 |
| 首个实验 | 先覆盖真实小 M、边界 M 与 Prefill M 的数值和 graph capture/两次 replay，再立即做一个同 workload 的短端到端 A/B；不要仅凭单算子加速扩大实现范围。 |
| 通过证据 | 真实服务 rank 命中目标 impl、direct correctness、graph replay、稳定重复轮，以及端到端主指标达到预冻结门槛且跨阶段 guard 不回退。 |
| 停止条件 | 服务吞吐不升、TTFT/TPOT 回退、图执行改变 overlap/scheduling、或 backend 命中不完整时立即恢复原 dispatch。 |
| 证据等级 | `reproduced`，但仅限 GLM-5.3-Flash/PPU/TP16/hc_mult=4/hidden=4096/P1K-D1K。 |
| 来源 | [GLM-5.3-Flash PPU mHC 负优化案例](case-index.md#glm-53-flash--ppu--graph-decode-pre-backend-替换)。 |

当前反例表明，mHC 属于每层高频小算子时，graph 中的调度、相邻 kernel 和潜在重叠
会使 isolated kernel 时间与端到端收益脱钩。后续相同场景的验证顺序应是“小矩阵
correctness/graph → 最小服务 A/B → 完整 shape 扩展”，而不是在微基准通过后直接做
大范围 backend 切换。

## Identity residual HC: narrow FP32 projection

| Field | Bounded decision |
|---|---|
| Signal | Live trace maps a narrow FP32 projection to HC read and shows repeated high linear activity. Confirm identity streams versus Sinkhorn/combination-matrix semantics first. |
| Match | HY4 four streams, hidden6144, per-rank K24576/N8, M1..2048, BF16 streams/FP32 contiguous projection, thead PPU revision and graph mode. FG mm disabled/linear enabled, highest precision and TF32false are part of the match. |
| Mechanism | Replace general FG linear with existing highest-precision native MM for this projection; preserve norms, gate dtype, sigmoid and final BF16 rounding. |
| First experiment | Isolated real-shape native-vs-FG numerical/graph comparison, then trained HC parameters including gate/collapse and unsupported inputs; require actual16rank hit before three-phase same-workload service B/C/R. |
| Pass | Original/candidate/revert native validation and steady-state main throughput/phase guards; retain all admitted rounds. M0 read equivalence is inherited unsupported, not zero support. |
| Stop | Changed expert/gate semantics, precision-policy mismatch, unproven hit, shape fallback that erases gain, graph incompatibility, or end-to-end guard failure. Isolated speedup alone is insufficient. |
| Evidence | reproduced for short C64/N64 milestones only; formal reference model score and four formal targets incomplete. Do not generalize this result to DeepSeek/GLM HC or other linear shapes. |
| Source | [HY4 PPU evidence card](case-index.md#hy4-identity-hc--ppu--fp32-n8-projection-replacement). |

## Identity HC write: preserve gate and rounding semantics

| Field | Bounded decision |
|---|---|
| Signal | A live identity-residual path repeatedly casts streams/delta to FP32, broadcasts already-computed gates, adds residuals, then casts once to BF16; confirm stage contribution before tuning. |
| Match | HY4/thead,4streams/H6144/M1..2048, BF16 residual/delta, FP32 gates, canonical contiguous or expanded streams; actual revision and graph path required. |
| Mechanism | One kernel can remove intermediate tensors and launches while preserving separate FP32 multiply/add rounding; disable FMA and keep final cast in place. |
| First experiment | Compare current generic mHC/Qwen HC APIs for gate/combination semantics; test exact bits, NaN locations, expanded strides and graph replay before registry integration. |
| Pass | Actual CachedOp/vendor hit on all ranks, minimal regression and same-combination three-phase service B/C/R with all rounds and cross-phase guards. |
| Stop | Gate reinterpretation/downcast, unexpected FMA, invalid strides, unsupported shape, unproven hit, or missing end-to-end benefit. Larger-M numerical support alone cannot override a frozen performance-promotion failure. |
| Evidence | Reproduced in the linked HY4 short C64/N64 experiment; full model accuracy and four formal workloads incomplete. |
| Source | [HY4 identity HC evidence](case-index.md#hy4-identity-hc--ppu--fp32-n8-projection-replacement), op002/op003 links in that card. |

## HC read 中已有 FP32 缓冲区的复用

| 字段 | 有界决策 |
|---|---|
| 信号 | 同一次 read 已创建 flatten 后的 FP32 张量，后续 collapse 又转换相同 streams。先确认值、布局和生命周期相同。 |
| 匹配键 | HY4 identity HC、BF16 streams、4×6144、M1..2048、连续或 expanded，目标 revision/graph/PPU。 |
| 机制 | 复用已有 FP32 view，保持 gate、乘法、归约顺序与输出 cast；不引入新的数值算法。 |
| 首个实验 | 固定 gates 对 collapse 逐位比较，真实参数整条 read/graph，再用相同输入完整 read 配对微基准。 |
| 通过证据 | 实际输入 dtype/stride 命中，三阶段匹配 B/C/R 与全部轮及守护通过。 |
| 停止条件 | 生命周期/别名改变、非目标布局误用、数值差异、无完整 read 或端到端收益；不以移除一次 cast 推定收益。 |
| 证据等级 | reproduced，仅当前短 C64/N64；完整精度和正式目标尚未完成。 |
| 来源 | [HY4 evidence card](case-index.md#hy4-identity-hc--ppu--fp32-n8-projection-replacement)，op004/prof002。 |
