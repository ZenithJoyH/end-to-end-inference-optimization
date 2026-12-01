# op-006：Norm→partial RoPE融合与完整调用筛选

最新状态：已纳入opt003获益组合并保留健康实验服务；新B/C/R三测中位数52.5886/51.7143/53.0694秒，组合相对B耗时降低1.6626%。单点E2E贡献未消融，正式媒体质量未验。详见[完整整模对照](perf-003-before-after.md)。以下保留原始分配及阶段记录。

状态：assigned，operator/improve。执行者/root/h3_fgvllm_feasibility。独立于fw001和SiLU方向，初预算40分钟，最多6个机制明确trial，先参考/完整call基线，再实现最小融合。目标实际BF16 Q/K[9662,14,128]、R96、suffix32与FP32freq[9662,96]及真实stride；Q/K norm后BF16舍入须保留，不能将FP32统计直接跨过中间舍入改变语义。已有原Triton RoPE为对照，不能只比FGV裸kernel忽略prefix contiguous/suffix cat。

精确生产者/调用边界先核：如果norm与RoPE中间存在通信/布局变化，或没有足够证据可合法融合，则不强行改变通信；改筛VAE FP32 affine norm→FP16cast邻接链[1,1797,2048]，保留FP32残差/scale/顺序。同方向首次pivot须向主报告输入/依赖/时间剩余，不能扩大预算或更改精度语义。避免重新开启失败的SDPA/FGVD128/conv。

数值计算归FGV私有副本/opt/h3-nongemm/opt003/norm-rope，ATen内部特化才归Gems私有分支；不在Plugin复制kernel，不改默认安装/原FGV/Gems。所有源码与脚本存原remote case commands、patch、results/opt003唯一目录，执行前SHA。公共API/注册/backend命中与独立参考/测试benchmark入口按现有库机制，先核已有能力再新增。与base独立对照，不用目标kernel构造真值，不放宽数值标准。

环境与lease由h3_environment核验；物理GPU1候选资源（同Host2–7可协调替代），未拿独占回执不得设备实验；可先CPU开发。与op005开发/数值可并行，计时仅在宿主CPU/存储/内存互不干扰证据下并行，否则主协调串行计时。数据/cache/source各自隔离。对照含全部norm、layout/copy、RoPE、输出和Plugin必要调用成本，控制输入不变/输出suffix/alias契约。

先完成actual shapes独立数值与变输入/异常/边界/stride/offset；完整调用需稳定胜出。入选者补适用局部graph capture+两次变输入replay，不能用旧图或常量输出；服务仍eager，graph不外推。FlagTree具体TLE/流水能力按实际原语核实，若普通Triton已有机制足够则不增加编译器变量；资源fit与局部kernel快不代替完整call/E2E。

新融合属高风险数值候选，批次集成前需主复核舍入语义及实际公开命中，入服务时立即执行适用模型最小回归/质量验证，未有正式媒体质量门槛不签正式验收。所有tile不逐次跑整模，局部胜出后交唯一生命周期执行者串行批次复测，未验证组合收益unknown。产出私有patch、API/注册/sourcehash、实际shape/path证明、trial表、独立数值/graph/完整call结果、拒绝或待集成结论。

### 实现边界与准入

既有source核实Qnorm→Knorm→RoPE在transformer_infer106–116连续，Ulysses通信140–158之后才发生，无需改拓扑。已有QKV_NORM_ROPE_REGISTER/selector可复用。现有native fused_qkv与FGV fused_q_kv_rmsnorm在affine前缺少原Gems的BF16中间舍入，不能直接作为等价实现；native fused还复制V，不将其配置收益记作FGV。新公开FGV fused_qk_norm_rope仅输出Q/K，保留V原tensor/view，经现有registry薄adapter接入。

必须保留归一化BF16舍入→乘BF16 gamma并再次BF16舍入→FP32 R96 RoPE→BF16输出，非平凡gamma/独立qk eps参与测试。执行者已在试验前冻结combined rtol0.016/atol1e-4；独立显式Torch分段参考并交叉真实Gems norm+原Triton RoPE完整链，另验tail32、输入不变、alias、正stride padding、offset。物理GPU1准入已交，CPU/privateAPI开发进行；首JIT等op005首批短计时slot结束以隔离host/IO扰动，非等待对方全部方向完成。微测计划10warm、6个AB/BA外轮、每role20calls，实际沿库计时入口落盘前核单位/同步与完整边界，不以裸kernel时间结论。

### 六trial与参考契约闭合

t1特定2D gather降为未知maca.shfl.sync，未产数值；不泛化其它gather/TLE。t2显式partner global load row4/W4仍有少量数值反例，保留不晋级。t3 row1/W4与原Gems norm→H3Triton RoPE全链bitexact，但原独立Torchsum v1反例也发生在baseline同点。逐阶段/LLIR/CPU float32证明首分叉为不同FP32归约顺序的1ulp，而非舍入丢失；主针对性审cpu-tree-audit与native-rms-reduction.llir后批准独立reference-v2，使用已核两组64lane XOR32/16/8/4/2/1再相加，作用全部元素、不调用目标/Gems helper，原tol不变、v1失败不覆盖。

实际preNorm布局已由原独立三投影torch.empty+mm(out=…)源链闭合为[9662,14,128]stride1792/128/1 offset0；padded/offset为另测边界，不冒称生产已观测。生产双eps1e-5，Keps1e-4是额外边界。t3性能只作边界eps实际shape诊断。t4统一pointer行1/W4与t5行4/W16数值通过但慢；本方向从40分钟增加15分钟用于有机制实测，不重置总cycle，不超过6trial。

| trial | native完整call ms | fused完整call ms | 结论 |
|---|---:|---:|---|
| t3 | 1.865089 | 2.147371 | 慢15.1%，原v1反例保留 |
| t4 | 1.864666 | 2.147347 | 无净收益 |
| t5 | 1.864892 | 2.266902 | 无净收益 |
| t6 row4/W8 | 1.864266 | 1.099557 | 1.69547×，局部优胜 |

t6复用统一pointer/显式partner load、四row八warp，减少多余线程预算且保原归约tree；没有寄存器/spill计数，未据此声称spill。6个ABBA样本倍率1.6911–1.6976×，完整成本含adapter/公开API/分配/必要转换，固定OPERATOR/sync wall20calls，未与op005正式计时重叠。5数值case（full两seed、amp4/padding/不同eps、两小边界）均原链bitexact、独立v2在原容差内；v2不是全域bitexact。最终source两次changedinput graph1711/1712输出变化且对原链bitexact，CPU13guards过。

原生transformer_infer.py SHA4329e6e8…：三投影if81/else83–88后，normRoPE if90为同级独立条件，故use_fused_qkv=False/use_fused_qkv_norm_rope=True可达，无需融合GEMM/改LightX源。主已审精确片段；actual method AST+actual adapter CPUmock证明成功3MM+1publicAPI、unsupported3MM+2norm+1rope，V同storage view，eps来自module。它不是GPU GEMM数值或真实服务命中证明。

工程额外10分钟仅交付：black/isort/flake8、operatorsyaml通过；新accuracy/benchmark共10项collection、CPU拒绝3项通过，新GPU pytest6项仅collected，不伪增GPU证据。已有实际设备数值/graph/完整call是原冻结harness实测。格式/Apache头前后AST等价，最终vendor c7d2548e8df889dc82960382bfc81617e2e211268392bdf7ba46831ee572d11c，adapter5a7794ad42b08c74471209812ff893a9f973dfb6b6b48cd202734d627cc9d371；patch36756ac8210b2feba2ce1c1d6ece74ca36fe1c6213b9f1e073d2e6ee4072b597。报告report-delivery.md SHA78056bc8e79f4396dd40f853cc5243c729d337ad6573dcaa241805253234871d。

当前local selected/pending组合，原FGV af/default未改，GPU1已归还。服务guard须收窄真实flat[9662,1792] BF16、权重BF16[128]、频率F32[9662,96]、R96、生产eps和原RMS策略；域外返回None后走原norm/RoPE。未进行整模测试，无整模质量/性能收益声明。
