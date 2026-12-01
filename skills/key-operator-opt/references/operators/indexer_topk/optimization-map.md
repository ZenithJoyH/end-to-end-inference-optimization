# Sparse indexer prefill top-k 排查地图

来源：[MetaX C550 / DeepSeek-V4-Flash 证据卡](case-index.md)。证据等级 reproduced，保留平台、layout、版本与场景限制。

| 项目 | 首个检查与实验 |
|---|---|
| 信号 | 后续测量轮吞吐下降、TPOT升高，但纯decode代理间隔接近；慢窗口中新出现大量rank2 copy编译变体。 |
| 匹配键 | prefill top-k的实际导出路径、列stride、行pitch、dtype、N变化和Triton版本；不能因名字带top-k就套用sampling知识。 |
| 机制 | 上游wrapper先物化连续张量，而下游本已支持runtime stride；copy对精确stride特化，新增编译落入Mixed请求关键路径。 |
| 首查 | 校准缓存文件时钟与服务时钟，检查新变体IR和实际tensor layout，区分编译、已有kernel执行和其他资源扰动。 |
| 单变量证伪 | 预热公共kernel后，使用未见过的合法行pitch，对比原wrapper和保留view的候选；保持算法、dtype、下游kernel及其他配置不变，同时统计新copy变体。 |
| 适用条件 | 已证明下游按runtime stride寻址；当前验证条件为列stride=1且行stride>=N，其他布局继续fallback。 |
| 晋级证据 | 独立CPU参考、合法/唯一索引、padding与canary、fallback、graph capture及至少两次改变输入replay；随后冻结预热准入并保留全部目标Mixed测量轮，检查TTFT/TPOT/吞吐/错误及新增编译。 |
| 停止条件 | 下游实际要求连续布局、隐式copy仍在、数值或canary失败、graph不兼容，或目标Mixed稳定性未改善。 |
| 结论边界 | 编译产物时间线可支持关联，但不能把文件写入时长当完整编译耗时；微实验的首调倍数不能作为端到端加速。尚未跨平台迁移验证。 |

## BF16 H32 加权归约：先保加法拓扑，再量完整 Indexer 链

- 信号/匹配键：PPU BF16 scores[R,K,32]、weights先BF16、productBF16/H32FP32sum→BF16→FP32，R128K16K32K；小BM4 program数很大，但不能把此计数当launch瓶颈证明。
- 首个对照：保持每次4x32/4warp的H32归约拓扑，仅将2个独立BM4 tile放到同CTA循环；逐shape/dtype实际IR、native非NaN逐位/旧反例、fresh graph先行。不要改BM8后以“数学相同”忽略浮点加法顺序。
- 晋级/停止：计入生产sharedK/转置Q的QKBMM、公开reduce、因果TopK/坐标转换完整数值链。HY4 op009 CTA减半且IR/数值/graph通过，完整链仍仅约1%，未达预冻5%则不自动生产接入；保留原补丁和负门槛回执，不盲扫组数或重跑追分。
- 后续检查：若考虑QK epilogue融合，先核实真实tuned TILE_K与partialdot累加分组，保持QK BF16舍入和H32 native次序；中间矩阵减少只给出流量上限，不是性能结论。
- 证据reproduced仅上述numericchain，模型E2E未运行op009；见[HY4 op009卡](case-index.md)。

## 特殊值：NaN-only 与 Inf×0 必须分开验证

- 匹配信号：同一score/weight归约特殊case里混放NaN、Inf和0，输出都NaN，可能使不同错误相互掩盖。
- 第一检查：独立NaN-only行、Inf×0-only行、两者组合和finite控制；分别检查非NaN位与NaN位置，结合实际maximum/乘法/归约IR定位第一差异，不仅检查最终有NaN。signedzero/subnormal/极值亦应单列，不补猜已通过。
- HY4/PPU acc-nan-001已复现old/current与newfusion的maxnum NaN抑制，combined Inf0仍通过，诊断时尚未修复；后续corr001完成受测域修复。旧184或新182正式分数均非通用张量定义域等价证明。
- 停止条件：域语义不匹配即停候选性能晋级；显式NaN传播需本版本编译/设备验证，禁止排除合法特殊输入或放宽断言。证据reproduced仅该归约与7case最小对照，见同案证据卡。

### corr001：NaN与负零须独立验证（HY4 PPU-03）

NaN-only暴露默认maxnum；另以全+0 scores/负weights实测原kernel输出-0而native sum为+0，2重复old+0反事实匹配。仅max传播修复仍在此case失败。新隔离stage把maximum设PropagateNan.ALL并保留native sum正零identity，88检查/2actualIR/6新输入graph通过（32regs/0spill）；该stage002当时未安装；最终stage003另经82标准tests/生产布局完整链/8freshgraph/2actualIR验证后安装，新完整182/198通过原90%gate，修复成本两比较通过并恢复修复实例。不能放松零符号或用Inf*0与NaN混合输入覆盖独立域，也不能据有限值或正式分数称全语义等价。证据见模型corr-001与resultSHA`6d7b891e693f23307b479a19eaed739b2eccf56a2f33237dfa3a986855862fd4`；不含新性能收益。

### corr001最终受测范围与修复成本（2026-11-03，refined）

maximum PropagateNan.ALL只解决NaN传播；H32原生sum的+0 identity另需逐位验证，包括零符号，实际IR保留maximumf/fadd0与BF16屏障。最终工程/模型gate/恢复与成本证据见同案corr-001主记录和state。相对本次oldop007有限成本对照，16K/32KD128C8N8吞吐−0.169623%/+0.513851%，4KD64C64N64−0.317150%，63轮有效、两原生比较及p99/稳态/漂移守护通过；仅此PPU版本/缩减Mixed/单实例Cfirst，不推统计置信/最终四场景或累计收益。新正式182比旧184少2题，原因未确认，不能将门槛通过称aggregate未降。旧op010融合未安装且仍待新源码特殊域证明，不能由修复公开reduce通过推融合已修。

### QK epilogue融合的下一道门禁

HY4 op010新修复源已以普通Triton保持实际BMM dotacc/scoreBF16、maximumALL、productBF16和H32顺序/+0，92检查/16IR/10freshgraph及生产布局完整数值链21–23%降时通过。优先推进最终标准工程与实际模型公开dispatch；不因micro收益直接改live或套旧gate，不先盲扫TLE/tile。真实模型E2E、其他硬件与最终四场景仍未知，见同案新证据卡。
