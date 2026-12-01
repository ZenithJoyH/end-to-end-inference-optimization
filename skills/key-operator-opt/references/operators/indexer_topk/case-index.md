# Sparse indexer prefill top-k 案例证据

## DeepSeek-V4-Flash W8A8 / MetaX C550 / 2026-10-23

- 状态：op-002 kept；证据等级 reproduced，仅当前平台与版本。
- [实验主记录](../../../../../models/DeepSeek-V4-Flash-W8A8/metax/20261022-thinking-gpqa-metax103/optimize/op-002.md)，[波动定位](../../../../../models/DeepSeek-V4-Flash-W8A8/metax/20261022-thinking-gpqa-metax103/optimize/fw-002.md)。原始产物路径、SHA、完整结果与失败尝试以主记录为准。
- 环境：DeepSeek-V4-Flash W8A8，8×C550，vLLM 0.24.0 empty，Plugin a696859b…，FlagGems 8200f71f…加当前任务补丁，FlagTree 317a0249…。服务 FULL_DECODE_ONLY；独立算子 eager 与 graph 均验证。
- 路径：prefill/mixed，实际导出函数来自 `flag_gems/runtime/backend/_metax/fused/top_k_per_row_prefill.py`。输入是 sparse indexer 的 logits，不是词表采样。生产证据包含动态行 stride 的 rank2 copy IR；完整每 rank shape 分布未做 profiler 采集。独立测试为 FP32、M=1/4/17/64、N=512…16384、top-512，覆盖行 padding、offset 和列 stride=2。
- 瓶颈：原第三轮额外耗时集中在第二批补入的 Mixed 窗口。校准共享盘时钟后，253 个新 copy 变体均落在该窗口；IR 将动态行 stride 固化为常量。同一慢种子在未改服务中重放恢复正常，排除固定输入必然变慢的解释。
- 修改：operator/improve；只改变 wrapper 的物化条件。`stride(1)==1` 且 `stride(0)>=N` 时沿用原 view，下游 kernel 已接收 runtime stride；其他布局保持原 contiguous fallback。Triton kernel AST、选择算法和 dtype 不变。
- 算子结果：预热公共 kernel 后，24 个未见 stride 的原实现生成24个新 copy，候选为0。此结果是编译机制复现，不是端到端加速倍数。
- 端到端：关闭 prefix cache 的 P32768/D1024/C64/N128 三轮均128/128成功、无新增编译、无非法访问/OOM，吞吐 spread 从历史12.913%变为新组1.0385%。这是稳定性验证，不以旧单个慢轮计算总体加速。
- 正确性：8个独立布局/shape 对照 CPU top-k，值一致、索引唯一且合法、padding/canary通过；capture后更换输入的两次replay通过；5个仓库测试及10个模型最小请求通过。未新增完整GPQA，未做四场景最终验收。
- 知识差量 refined：不必要的连续化不仅增加读写，也可能按精确 stride 产生新 JIT 变体，在已跑过多轮的 Mixed 阶段制造长停顿。未来先关联慢窗口、缓存变体和实际 layout，再尝试最窄的 view 保留条件。
- 限制：未测其他平台、任意内部 stride 或新编译器版本；缓存写入时间不是完整编译关键路径时长；原 micro01 超时原因未单变量确定。原始0.20.2镜像对照属于另一项整栈比较，不用于归因本补丁的独立收益。

## HY4-testing / PPU：H32 归约 CTA 分组（20261027-hy4-ppu03-e2e / op009）

- 事实主记录：[op009](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-009.md)、[state](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/state.yml)。status=not-promoted；evidence_level=reproduced，仅数值链micro。
- 模型/环境：HY4-testing-W8A8/PPU-03 TP16，FGV当前私有源码snapshot，普通Triton FlagTree0.6.2a1+ppu3.6，BF16 scores[R,K,32]与BF16/FP32weights，nonNaN逐位/nativeH32加法顺序；R128 K16K32K、R128K4K/R8K32K guard。完整数值链QK使用sharedKeys batch stride0/转置Q，随后公开FGV归约、default.flagos因果TopK2048及生产坐标翻译；非模型E2E。
- 变量operator/improve：每CTA循环2个独立BM4 tile，维持4warps/2stages/fp_fusionfalse，R128K32K grid1048576→524288。真实16组TTIR/TTGIR均保留4x32blocked/H32 reduce/BF16屏障，B/C均32regs/0spill；47数值/offset/特殊/旧反例/fallback/非法输入和12次fresh graph replay通过。
- 结果：对称全warm/measure稳态通过，16K/32K完整链降时0.9443%/1.0322%，4K1.3580%/R8K32K0.5713%。原5%主线failed，stage保留但不生产晋级；未运行候选模型198/E2E，现184/198仅保留op007。
- knowledge_delta=refined：CTA数减半且归约拓扑相同，也不保证完整链显著改善；不能用CTA比或局部活动累计推E2E收益。下一步先核实真实BMM分块累加与scores物化，融合须保留BF16 QK/product/sum barrier；当前BMM`o += tl.dot`不能无证据改为带accumulator的dot。
- 限制：单GPU隔离numericchain、外层torch.matmul广播Pythonwrapper开销两侧同省略；不是生产命中率、全模型或平台通用结论。旧BM8失败未重跑，group2并非BM8；无编译器/依赖升级，TLE-Lite仍未验证。

### 同案补充：NaN-only 特殊值覆盖缺口（acc-nan-001 / op010）

- [op010主记录](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-010.md)记录原型先通过28normal/wide+旧2反例/14组IR，却在special NaN位置停止；未测性能、未接入。
- 7case×2repeat/old&new各14次公开实际launch：NaN-only queryhead native4096个NaN而old/new为finite31.0（NaN计数0），NaN-only keyrow native1NaN而old/new对应输出0；均匹配仅将nativeReLU替换Fmax的反事实。Inf0-only和NaN+Inf0组合均输出NaN，所以旧combined-special通过能掩盖NaN丢失。已保存old/new IR均maxnum。
- 该诊断时status=localized-unfixed，evidence_level=reproduced仅张量语义；最终修复见下方corr001更新；没有模型分数下降或无效198证据，原op007184/198保持原样，不能外推通用NaN兼容。当时新性能/晋级暂停，随后corr001独立修复与复验完成，旧失败保留。
- knowledge_delta=refined：特殊值应NaN-only、Inf*0-only、combined、signedzero/subnormal等分别构造，不能将全部异常放同一归约行后以“NaN位置一致”证明完整语义。API支持标记、finite逐位及graph通过也不代替全定义域。未来先验证tl.maximum具体NaN模式/编译IR和独立对照，再处理融合；不通过排除NaN或放宽断言修复。

### corr001：NaN与负零须独立验证（HY4 PPU-03）

NaN-only暴露默认maxnum；另以全+0 scores/负weights实测原kernel输出-0而native sum为+0，2重复old+0反事实匹配。仅max传播修复仍在此case失败。新隔离stage把maximum设PropagateNan.ALL并保留native sum正零identity，88检查/2actualIR/6新输入graph通过（32regs/0spill）；该stage002当时未安装；最终stage003另经82标准tests/生产布局完整链/8freshgraph/2actualIR验证后安装，新完整182/198通过原90%gate，修复成本两比较通过并恢复修复实例。不能放松零符号或用Inf*0与NaN混合输入覆盖独立域，也不能据有限值或正式分数称全语义等价。证据见模型corr-001与resultSHA`6d7b891e693f23307b479a19eaed739b2eccf56a2f33237dfa3a986855862fd4`；不含新性能收益。

### corr001最终受测范围与修复成本（2026-11-03，refined）

maximum PropagateNan.ALL只解决NaN传播；H32原生sum的+0 identity另需逐位验证，包括零符号，实际IR保留maximumf/fadd0与BF16屏障。最终工程/模型gate/恢复与成本证据见同案corr-001主记录和state。相对本次oldop007有限成本对照，16K/32KD128C8N8吞吐−0.169623%/+0.513851%，4KD64C64N64−0.317150%，63轮有效、两原生比较及p99/稳态/漂移守护通过；仅此PPU版本/缩减Mixed/单实例Cfirst，不推统计置信/最终四场景或累计收益。新正式182比旧184少2题，原因未确认，不能将门槛通过称aggregate未降。旧op010融合未安装且仍待新源码特殊域证明，不能由修复公开reduce通过推融合已修。


### op010新修复融合：BF16 score barrier与H32语义可同时保留（2026-11-03）

- evidence_level=reproduced，仅HY4/PPU FlagTree0.6.2a1+ppu3.6隔离生产布局完整数值链。参见同案op-010/state，新probe002 resultSHA`65eb672cf56a84daf6b83536c62cc7e0b2ba58a29a0061f61afa3f040b3f04b0`；旧probe001失败未改写。
- 从修复后corr001基底构造新FGV公开QKBMM+加权ReLU/H32融合。实际BMM128/32/32G2/4warps/2stages loopacc dot与BF16score barrier先逐位证明；随后maximumALL、weights先BF16/productBF16、逻辑head XOR16/8/4/2/1 FP32与末尾+0、BF16→F32输出，独立NaN/Inf0/signedzero/subnormal等75数值case+10fallback/7error、16IRtriplets、10新输入graph通过。TTIR保持maximumf/6gather/6add与3或4BF16truncf，LLIR保留fadd0，0spill。
- sharedKstride0/transposedQ、causalTopK2048/生产翻译完整单元R128K16K/32K耗时1.135330→0.894646ms（−21.1995%）/2.119109→1.640818ms（−22.5704%），4K/R8守护改善。固定对称全部组/稳态通过，stage842/DB不漂移。两侧同省略外层广播Pythonwrapper，不是模型E2E/当前组合累计收益。
- knowledge_delta=refined：特殊域修复后，保持BF16中间舍入并在寄存器内做H32归约仍可减少scores物化且改善此完整数值链；普通Triton gather为已证对照，未证明TLE必要。最终FGV stage003已另经102标准tests/4生产单元/8新输入graph/2IRtriplets/10标准benchmark验证；仍须Plugin公开dispatch/模型minimum/newsource正式gate/同配置无profilerE2E后才决定模型保留，不能仅因逻辑512MiB流量或micro通过直接安装。


同案plan041工程补充（knowledge_delta=none）：不可变Plugin427文件/7变化通过70标准CPU tests（22新dispatch/25 source-bound metadata/23既有），证明可选API/策略epoch/原路径reference/错误不重试接线；尚无本新Plugin的实际GPU业务入口/graph或模型E2E。当前live仍corr001，不能把FGV数值链micro或CPU接线pass当生产晋级。见同案op-010/state原生结果SHA`5b29dfd0c413ada303cf1123f5b23e855a73ff040b061e65eb0258a9884eaa36`。


同案plan042（执行证据refined）：实际import最终staged hy_v4模块，实际外层Torch matmul广播wrapper经Gems BMM（预查cache无扫描），模型new logits helper/真实_select_topk_block经CachedOp/default.flagos调用公开FGV fusedkernel；75数值/2IRtriplets/5完整业务单元/16新输入graph通过。FP32weights graph为当前模型范围，BF16weights数值/IR通过，不称全dtypegraph或全模型。真实wrapper未省略，但本轮没有计时，不能用其通过重新签发旧micro为E2E收益。结果SHA`2282d66ac23d193f81d0e1316fb5b9f2777fdaa29d80e6e8527476d29cd272c4`，细节见同案op-010/state。


同案plan044（模型执行证据refined，2026-11-03）：相同最终op010 Plugin/FGV14文件已在准确停旧私有服务后接入，新模型fresh3smoke/C8/两不同P4096D2、完整配置/四树核验通过；新QK融合default.flagos、既有reduce和HC3均在16worker实际选用，原生模型graph每rank记录两次replay后移除observer。该observer不记录输入buffer指纹，与隔离真实模块16freshinputgraph的数值/哨兵证据分列；不是模型完整精度或性能通过。模型minimum SHA`10ccfd2bb48bf7e53be7a79c8b7ea3ade17d06b451179f3156cf78ab1974b002`、dispatch SHA`66f6d756f696c7bee1fbd98f09c36485ff4ba9b1bcb1845f58320ee08a2efe85`；新完整198已由原唯一控制器启动，模型分数/E2E待定，见同案op-010/state。
