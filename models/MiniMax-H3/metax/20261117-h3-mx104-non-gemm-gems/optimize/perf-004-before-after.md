# opt004：完整Gems/FGV接入版优化与原路径参照

本轮父对象是integration002完整Gems/FGV安全接入版，禁止缩减既有有效接入域。原适配路径只作参照M，不能替代父基线或保留候选。上一轮opt003关闭多数Gems族，虽有其自身实测数字，但不满足当前用户范围，不能计为本目标完成。

## 当前父诊断

真实父`integration-safe`＋FGVaf＋Gems63d、cfg29278：warm97.061006424秒，diagnostic73.207815131秒，均媒体完整CPU解码通过；仅恢复诊断、无稳态measured、CV/精确speedup未建立。详见[父基线](../baseline/perf-004-fullsafe-baseline.md)。

## 保留覆盖的候选

cache-only仅2dispatch文件，避免签名缓存保留request-local fallback owner/tensor，原dense/norm/modelbytes与21策略值不变。真实GPUfixture与父Gems RMS/LN/Embedding、10pointwise(F32/BF16)、FGVSiLU API计数相同；TP embedding collective为stub，SP2RoPE另有实际本地producer/consumer链证据，不能当整模次数。FGV packed SiLU保留DiT/Refiner/Video/T5，域外仍原FGV generic；新增general-v2 FP32 broadcast扩展失败已撤回，不把失败转passed。旧两Gems RMS＋FGV RoPE eligible链融合为FGV row4/W8，guard外保持原dispatch，3QKV投影/Vstorage不变。

局部完整call：DiT .203792→.195078ms、Refiner .196958→.116066ms、Video .210722→.123048ms；T5父不稳，局部性能incomplete，原60sample全留。Norm/RoPE原Gems2+FGVrope1 1.576860→1.115345ms。均为局部筛选，不能相加为整模收益。

## 失败实例与初始化修复

首C cfg39bd/source607b、合同8992，首T5 C6EG…在Qwen Embedding all_reduce(CPU)失败，未进入DiT，后续5条C与6条M均未执行。healthy/queue0与自动注册PASS不能代替功能通过。原failed C/源/任务/trace保留，未跳短回归、未切native。

根因已用baseline/C/fixed三个fresh元数据进程确认：平台init_ai_device加载plugin entrypoint时重入register_ops，新增顶层triton_ops import提前载common.ops，使EmbeddingWeight和WeightModule按值绑定AI_DEVICE=None；global后来cuda不更新旧值，to(None)可留CPU。最窄新私有initfix仅将这一类型import移入_eligible，模块4cac→f2098040…；FGV核8d4/3d84、21策略/cfg39bd/GEMM和四ATen表均未变，设备绑定恢复cuda，autoRegistry仍在。元数据不载模型/权重，不是模型回归通过。

新comparison-initfix按45c086修订保留原失败，原12条（每C2/M：T5reg1＋T20warm2＋measure3）/阈值/输入不变。C2同T5成功97.242260276秒，原故障在此scope解决，之后按序完成全部目标请求；M亦完成六条，均完整CPU媒体解码通过。原失败没有删除或改为通过。正式媒体质量/长期稳定性仍未验。

## 已完成的候选与原路径参照

| 实现 | 三次测量秒数 | 中位数秒 | 用途 |
|---|---|---|---|
| 完整Gems/FGV优化C2 | 68.949636173 / 66.936561293 / 69.567113247 | 68.949636173 | 正确优化对象，sample CV 2.00862%≤5% |
| 原适配路径M | 53.016631199 / 53.182773230 / 53.056904029 | 53.056904029 | 独立参照，不能作为本轮优化父版 |

全部测量保留。C2比原路径参照仍慢约30%，尚未实现超越。C2实际source manifest `46cc5ff49110011cfa6ce235677a2ee83b76ba776312e00fa333499a7708d730`、cfg39bd；源绑定fresh cache在T5出现packed SiLU、首T20出现QK Norm/RoPE融合，并观察到Gems RMS/LN/Embedding及多种pointwise元数据。138是cache文件记录数，不是API次数，不能声称21策略全部动态命中。

为给出正确父对象上的净变化，另冻结[完整接入父版稳态确认](../baseline/perf-004-fullsafe-confirmation.md)，不是把B0单诊断补成三测或改写C2目的。独立窗口增加15分钟至04:31:25UTC，仅该确认与同源C2最终化；正式与漂移控制边界不变。父确认全部六条及媒体通过；三测70.134034508/76.500231535/68.175034947秒，中位70.134034508秒，但sample CV6.07890%>预冻5%，稳态incomplete。全留且不补轮，不能报告相对完整接入父版的精确收益。已按既定门禁恢复同源完整覆盖C2新实例，源46cc/cfg39bd逐文件匹配，独立非测smoke 2YR0…76.336359346秒及媒体解码通过，不加入三次测量；最终readback健康/queue0、双端口正常，原源/库保护与5挂载/镜像谱系一致。

## 剩余差距与复盘

独立复核的原生同步计时（各组3测、rank0中位数，不跨rank求和）：

| 阶段（秒） | 完整父版（不稳） | C2 | 原路径M |
|---|---:|---:|---:|
| Text Encoder | 0.240179 | 0.251068 | 0.066076 |
| 29步去噪和 | 50.558387 | 50.226997 | 40.110566 |
| Video VAE | 15.167147 | 14.392888 | 11.773362 |
| Audio VAE | 0.331820 | 0.327166 | 0.215630 |
| Pipeline | 67.112787 | 66.012020 | 52.962318 |

父版不稳，因此父/C2阶段差只作观察，不能归因到单点或算精确收益。上述计时包含CPU执行与设备等待，嵌套时间不可相加。C2相对M主要差距在去噪（约10.116秒）与视频VAE（约2.620秒）；client−pipeline残差包含初始化/保存/IPC/轮询等，不能直接称纯host开销。最大已观察poll间隔父/C2/M为.228/.232/.234秒，不能把数秒差距归因给0.2秒轮询。

剩余方向排名：去噪完整call与dispatch组织的CPU/设备开销拆分优先，视频norm/layout/consumer链第二，pipeline到client边界第三。静态发现每次policy解析重复验证/遍历，但已缓存defaults和稳定signature、无deepcopy、无关操作有早返，是反对直接认定CPU瓶颈的证据。保留覆盖的预验证dispatch计划只有假设、尚未实现或测量；视频链亦须先明确实际shape/dtype与净成本，不能放宽原数值失败域。通信拓扑、text/audio、poll暂降级；没有新通信/overlap或编译器代码生成瓶颈证据，不因平台支持某特性而盲改。单点整模贡献仍unknown。

本轮保留实验候选的理由是符合用户指定的完整接入范围且已有数值/当前模型必要回归和三次测量通过，不是已证明整模超过父版或M。正式质量、跨workload、长时间稳定性和整模graph均未完成，不晋级生产。经验为observation/refined，单案不足以修改SOP。

## 原件位置

远端run `/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt004-20261118T021550Z-7cf66a/`。B在model-probe/fullsafe-parent，failed C在comparison/candidate，新修复比较在comparison-initfix；定位原件在init-diagnosis。日志/模型媒体/完整原始产物留远端，本地核最小非敏感投影及必要SHA，未宣称完整env/日志字节全回收。

[本轮集成与分配](integration-004-full-gems-coverage.md) · [cache修复](fw-002-fullsafe-scope.md) · [FGV SiLU](op-007-fullsafe-silu.md) · [Norm/RoPE](op-008-fullsafe-norm-rope.md)

最终交付：远端run下 `integration/final-initfix-Plugin.patch`（SHA9bcb8d3b…）和 `final-FGV.patch`（SHAd54ca577…），两者从对应真实父版导出，包含f209修复，native apply-check及scratch逐源SHA通过（proof e003aece…）。启动/精确停止及完整接入父版回退说明为 `integration/native-reuse-and-rollback-v2.md`，旧时间窗start不可直接复用。独立复核final-review JSON SHAf2a49c14…/MD2f5c32a0…；最终readback SHA450f7669…。原件留远端，未复制完整日志/环境。

归档已完成：远端 `/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt004-20261118T021550Z-7cf66a/integration/delivery-index.json`，SHA256 `60d83eeec143e788266379e150e0e136077efb122a71c98886ffa465dc75f4ad`，包含最终补丁、原生运行/回退、source/请求/媒体/失败/测量与独立审阅索引。8卡仍由保留服务占用，不宣称资源释放。主按5.5例外1/3/4/5完成规则/契约/真实diff与原件复核、本地记录维护；具体实现/容器/请求/测试均先分配委派执行。文档与Skill链接校验exit0（1项既有process-artifact迁移warning），git diff --check通过；未运行无关本地业务测试，未提交或推送。
