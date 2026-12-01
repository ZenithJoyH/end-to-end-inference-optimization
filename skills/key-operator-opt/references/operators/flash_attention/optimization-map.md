# Flash Attention 优化地图

来源：[MetaX packed GQA 证据卡](case-index.md)。本页为限域诊断规则，不是跨平台默认参数。

| 信号 / 匹配键 | 机制与首个实验 | 通过证据 / 停止条件 | 等级 |
|---|---|---|---|
| H3视频FP16/D64，BHSD `[1,32,1797,64]`非连续转置，普通样本过但幅度压力超差 | 首先按真实Attention类/非affine QK norm/R48/实际caller和V幅度对照native＋分块FP32 reference，固定容差并同时比较SDPA和消费端模块输出；仅匹配shape或QK来源不够 | 任何已冻结有效域样本失败即保留原路/拒绝候选；native自己也超差须单列，不能放宽门槛或把随机压力样例称为模型质量失败 | observation：[H3 op003证据卡](case-index.md)，两个候选拒绝，无整模/性能结论 |
| LightX2V H3 dense Attention已有小head样本通过，但当前C550实际head=D128 | 先按实际head调用公开API并核编译shared需求；布局适配和小shape通过不能替代目标资源准入 | shared196608B>65536B时停止该已装provider的当前shape接入，保留vendor；换实现/tile后独立验证，不能推为硬件数学上不支持D128 | observation：[H3非GEMM接入](case-index.md)，无模型质量/性能结论 |
| GQA打包/转置/Split-KV候选宣称更快；C550/BF16/Q16-KV2-D128/page16 | 固定每rank输入，native Prefill varlen与Decode kvcache分别对完整候选API测graph；保留merge、全部轮次及native回测 | 数值、变化输入replay、稳态通过后仍慢即不部署；不能用历史aggregate或主kernel局部计时覆盖负结果 | micro reproduced：[Qwen3-VL op007](case-index.md)，18shape全部负收益，E2E未测 |
| 已安装FlagGems但trace出现mcFlashAttn；Qwen3-VL/D128/GQA8 | 先分清native varlen Prefill、native kvcache Decode与库内Triton；检查ABI，再做native/库内/候选三路完整API对照 | 无真实命中或paged长度元数据不兼容即停止；packed heads与token tile一起计算，未测不得归因8倍KV收益 | observation：[Qwen3-VL分析006](case-index.md)；候选GPU未测 |
| paged KV 日志页长与候选 guard 命中不一致；需核对 engine/backend revision | 从运行 tensor shape、block table、kernel block size 和 reshape 反向区分逻辑/物理页；按真实映射生成 micro 输入 | 双 rank 实际 dispatch、grid、threads 命中；未命中即停止模型性能比较 | reproduced：本案784→49×16 |
| C550 / BF16 / packed GQA6 / D256 / N16，单 warp 出现 spills | 固定 splits/tile，仅比较 warps；再独立固定 warps 比较 splits，最后测组合，不相加百分比 | 编译资源、FP32、边界、fallback、graph 和完整调用计时；小 batch 退化则缩小 guard | reproduced：本案 W2 去除 spill；N32 负优化 |
| 实际 K 较小但 scheduler 使用大 maxK | 按 batch 分层比较2/4/8/16 splits，保留 merge/copy 开销；小 batch 更依赖 splits 填充设备 | 实际 shape、原/候选/回退同计时；maxK 与 K 不同本身不足以推广少拆分 | reproduced：本案 B16 长 KV 少拆分退化 |
| 独立 graph 探针 queue 创建超时，服务无请求却占设备 | 先检查同设备进程/运行时队列资源；只在授权的专用设备与精确所属服务上隔离 | 隔离后可复现才继续；无精确所属身份不取消进程，不把0测量超时归因 kernel | observation：本案 MACA queue 冲突 |
| kernel 更快，阶段收益小或 Mixed 慢轮 | 以同计划 baseline/candidate/revert、预冻结稳态规则检验阶段与 Mixed；所有轮保留 | 候选未通过准入、无 measured、漂移超限即 incomplete / 回退；健康恢复不证明数值根因 | reproduced：本案 micro18.17%，Mixed18.03%散差失败 |
| 固定seed并发结果漂移；C550/BF16/Q16-KV2-D128，prefix cache命中后query9 | 先确认阈值128下实际走native kvcache；真实batch门禁、同实例探针off/on/off、完整Q/K/V与KV页比较，再按物理storage/stride忠实重放；组件num_splits0/1单变量 | 原输出未逐位还原或输入不等则停止算子归因；默认差异/固定1消除仅是限域组件机制，不能据此直接晋级或替代正式GPQA；不猜自动split数 | reproduced：[Qwen3-VL diag005](case-index.md)；后续op006新增单轮GPQA gate，E2E未测 |

后续第一步是核对当前服务实际页映射和执行路径。测量前逐项核对比较契约的主指标/guard均已在计划required_metrics中声明；本案缺口不得事后补绑。任何新候选仍须正式精度 gate 与原始四场景验收；该案例没有支持放宽门槛或外推默认配置。

Qwen3-VL/C550限域后续：[op006](case-index.md)将固定split1接入独立Plugin服务，保持prefix cache和其他配置，通过数值/graph/C8后唯一一轮完整GPQA 131/198=66.16分，达到64分阈值。该结论不含性能收益、ERQA或其他模型/平台；组件batch对照本身仍不能代替完整模型评测。
