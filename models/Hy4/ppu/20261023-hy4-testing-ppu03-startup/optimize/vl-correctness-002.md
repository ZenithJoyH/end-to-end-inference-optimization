# vl-correctness-002：重复图数量与 tiny64 颜色

用户明确要求继续适配并定位这两类错误，性能优化和旧 heartbeat 继续暂停。该问题阻止完整多图功能验收；未执行正式精度、性能或 GPQA。没有已验证的多模态参考服务，不能将错误直接归为模型能力或平台实现。

固定原始请求与图片字节、温度0、原始最大输出长度及停止行为；不通过改图、改提示、后处理答案或挑选重跑使测试通过。远端证据根为 `/mnt/nfs/users/jinghao/hy4/20261023-hy4-testing-ppu03-startup`。

## 真实 TP16 与 worker 交接

`live-tp16-11/` 直接观测实际服务全部16个 worker，没有增加集合通信或修改 tensor 值。原始 red64 单图和 tiny64 双图颜色错误复现。四张重复96px图在两图合批冷编码、全缓存命中时均回答四项；该结果未关闭历史的五项失败。

- 实际已加载视觉参数：16 rank ×489参数，共7824项 SHA 与原始 checkpoint 的对应分片一致，零差异。`weight-audit/result.json` SHA `1943cdad5bf1c08f529bbffc6f15dd00c2a6f481d70fc58596e087d9cd20dd52`。
- 6991项同输入算子与映射比较均满足冻结阈值；最大相对L2为0.00710424。部分 LayerNorm 中间值哈希跨rank不同，但各层最终残差、最终视觉输出、缓存和文本回填逐位一致。`analysis/result.json` SHA `b2a75895b12974e4db615cf3f38506a1a4afde5af4c8c8890e8397ad3e6df358`。比较阈值通过不等于完整链路语义正确；该 CPU 求和参考也不等同于每步真实集合通信舍入。
- 请求、捕获和回答：`requests/result.json` SHA `9ae7310a5d4850545ee7f5cbecf1d5db997e9b4a094686490f0f1fc7759b0443`。

## 只改变视觉 embedding 的参考对照

`live-tp16-12/` 使用原始 checkpoint 和捕获的归一化像素，在CPU以完整FP32运行视觉网络，最后转为BF16。仅在显式诊断请求的 gather 返回处替换视觉行；原生缓存、文本行和模型请求字节保持不变。该参考不是已验证的语义基线，也不是生产修复。

| 原始用例 | 原生视觉输出对应回答 | FP32视觉参考对应回答 |
|---|---|---|
| 四重复96px，先分别编码红/蓝单图 | 红、蓝、红、蓝、红（失败） | 红、蓝、红、蓝 |
| red64 + blue64×96 | 蓝、蓝（失败） | 红、蓝、蓝（失败） |
| red64 单图 | 紫（失败） | 蓝（失败） |

重复图原失败已在实际服务、原请求下重新复现。单独编码与两图合批编码的原生96px embedding 相对L2差异为红2.76945%、蓝2.16803%；说明输出存在数值／编码历史敏感性，尚未证明所有错误的共同根因。

独立1600项检查通过：实际16rank请求与GPU上的MRoPE坐标、delta、token IDs、mask、cache、scatter、文本行及参考行一致；对照确实仅改变视觉行。各请求原生cache未被替换。`analysis/result.json` SHA `28525fec62860aa449470b856d7977d8b3c6436951c7d448bda93db641371ae9`；请求结果 SHA `5152b6e5346b5360d43dfe62b39e5f0eb3cf573ac528184387e8a54a671bd0ca`。

FP32参考没有同时解决 tiny64 和重复图问题，因此不保留视觉升精度补丁。

## 最后一次有界执行模式对照

`eager-diagnosis-13/contract.json` 固定：原始7请求、每请求300秒、请求总预算900秒、零自动重试。撤掉所有临时观察器，恢复原v12 `vl_model.py` SHA `36f5e71e75fab41862b94abdbdfc8472106fe7b7a4d1c944f7b5e1cbcc04f893`；仅追加原生 `--enforce-eager`，其余TP16参数保持一致。实际vLLM源码确认该标志关闭 torch.compile 和 CUDAGraph。服务09实际日志确认16rank及CompilationMode.NONE/CUDAGraphMode.NONE，原始7请求全部完成：重复图返回六项、tiny64双图返回三项、单图返回洋红色，三项仍失败；96px单图、文本和视频通过。初版原回执的颜色子串检查误将洋红色算为红色，原回执保留未改；独立65项证据检查按完整颜色名称纠正该假阳性，结果SHA `c891759339ab6eabd6f9d10c0c62eeae41f76edd0b161197614258a83b0f0645`。因此eager不构成修复。服务09已精确停止；无观察器／参考替换的原graph服务10已健康。`clean-graph-revalidation-14/` 单次原样7请求完成，结果SHA `a8fe66064bbfc5723e2bc14585c8bcaa6fe211a80088ba035f80912b3b542332`：重复4图→5项、tiny64双图→蓝／蓝、red64→紫色，3项仍失败；文本、96px单图和视频共4项守护通过。独立65项原始证据核验通过，SHA `054cc7d0b67ca332f441c218af7fffe503f1face82ae098013363a533595a631`。这次为回退复核，不是新补丁。

如果原失败仍在，则不能将 graph 单独认定为根因，不继续叠加推测性补丁；保留全部证据并恢复原graph配置。若全部通过，仅标为执行模式 workaround，仍需机制二分和目标graph复验，不能直接宣称根因确认或恢复性能优化。

所有脚本、SHA、服务PID/start_ticks及当前状态以相邻 `state.yml` 为准。原失败、诊断参考和服务停止回执均保留，旧007冻结证据不变。正式验收仍为 incomplete。


## 归档与剩余边界

当前服务10（API1271494/start_ticks549060420）健康空闲，running/waiting/preempt均0；观察器和oracle替换已移除。三类原失败继续开放，root cause为unconfirmed。没有保留新的数学修复，也没有更改原图、提示、生成设置或答案。

`diagnostic-evidence-14.json` 冻结658项、949199527字节，含旧诊断服务固定日志和当前服务日志固定前缀，SHA `44bdbf5035dbcc4a0e72387530840a935db96a72efa7dd295f9efa871f6f2dd4`。第二次完整独立复核回执SHA `938af8f7efb9bd244678b2a8f6b4604dde26d5cc903e6cd94ae53ea009ae13f6`。归档位于原适配容器，不是独立备份；没有改写旧007冻结证据。

剩余证据缺口是语言侧数值／量化语义参考及尚未实际取证的completion-token执行边界。既有1600项MRoPE检查覆盖视觉／prefill交接，不能冒充完整decode位置回归。没有已验证同权重语义参考，不能据此断言是权重表现或适配错误。下一步先做有界语言侧参考审查，建立可证伪见证后再改变服务；不继续无依据改视觉代码。性能优化、自动跟进和正式验收保持暂停／incomplete。


2026-10-24 language15：5份原始请求单次完成，三个失败输出与 clean graph14完全相同。全部16rank实际Decode位置、采样交接、首层INT8权重/scale/norm切片与checkpoint一致；160组语言头同输入FP64 CPU点积对照无超阈值差异及top翻转。首层attention Python观察点被graph绕过，量化投影数值尚未覆盖。日志在请求结束后仍有尾部写入，旧回执保留，不能把SHA采集竞态当数值失败。准备有界16诊断：精确停11，新12仅追加enforce-eager，原始5请求取首层投影/RoPE实际输入输出；不作为修复或性能结果。合同、脚本SHA和预算已写state；随后CPU8项检查通过，精确停11后单次启动诊断12（1284133/ticks552404695），正在加载。

语言15稳定归档：`language-decode-15/final-stable-evidence.json` SHA `c426f351d86d437a099e6257e5c4f0646b206ec4159a6b764e9047695b9f964b`，245项固定文件和80原日志回执前缀第二次读取通过。4个回执的事件数与SHA采样之间多出1–2事件，原回执SHA仍逐项匹配原文件精确前缀，不修改旧证据。单独补充语言头checkpoint核验SHA `bf0024a555990bc88d1f04b30fc57d36837d5d0ca9eb3ee54672cdca1187bee7`，160组/2560行、1119唯一全局行全部逐位相等。不是对旧245项重新冻结。


2026-10-24 language16：原始5请求单次完成，结果 `b10f5bdfa244bdacf09e6b282f442c54eaa2e5a6a9b4dae6a9df1d97847b7d8c`；重复图在本eager/observer诊断中返回4项，但pair64返回红/蓝/蓝、red64返回蓝，仍非修复。实际全16rank首层Prefill/首Decode量化+RoPE共1360组/2005项CPU检查全部passed，SHA `8984ffe7c7bbad0bcd5991c77a85c5d9878a4a863d50cac73238dfbd5afdf0de`。早期RMS单次舍入参考0.336%差异由实际BF16乘权重前舍入契约解释，原结果保留，不放宽阈值、不改模型。
随后发现配置swiglu_limit10在routed-expert W8A8 adapter/backend被忽略：vLLM INT8量化配置未传播limit，FL adapter普通SiLU调用也未读取FusedMoEConfig。准备clamp17可手算PPU反例及Plugin最窄组合修复，复用现有两GEMM/量化/路由/裁剪激活，无两库修改。当前仅源码证据，未部署、未跑probe、未宣称是三失败根因。合同和SHA先写state。


clamp17器件反例：四组小形状与最终v2的真实TP16专家分片E256/K6144/I128/top8、M1/3均与CPU裁剪参考逐位相等；无limit保持旧结果逐位一致；正limit实际clipped分支graph capture+两次replay通过。可手算反例旧adapter32768/所需1600，修复1600。CPU8项可选依赖/策略/非法limit检查passed。属于已确认W8A8裁剪语义缺陷；与三项多模态原失败的因果联系仍待原graph验证。
精确停止service12，不停容器；备份`installation-13/`后仅增加Plugin `quantization/w8a8/clamped_moe.py`和修改`moe_experts.py`，恢复无observer原v12。service13的argv逐项等于旧干净graph10，PID1360861/ticks552574610，启动中。新helper SHA361f1eb3f32ccca593269a1c87347ca0d668c4d5859f6e753626b8ca8c7a7357，adapter SHAb3c831e4657cd2162ea741cbf90fbd723997737326982663c454d87bf7b6a613；FGV/FG/vLLM保持不变。原7固定序列、精确答案解析和条件C8共8请求已准备；首项失败即停止晋级，不重复改图/改阈值或自动重跑。


2026-10-24 clamp17原graph回归：7个原始请求各执行一次，三个主失败中duplicates96与pair64已passed，red64仍为紫色三项；文本42及红蓝96守护通过。视频输出“红色→蓝色（先红色，后来变成蓝色）”，原严格计数解析标failed；保留原判定与原文，不修改通过标准补绿。原生result SHA7302064a1e73132b3ae58347dee2fc9a019cf46ae38484546c9f827b8a7095c9，80项独立核验SHA2314418c62f86163a5792bc147c0405ca0bd529714a882ae96d35d8ee24b9b16。C8因主失败未全过未运行。下一步MoE18临时eager+只读观察器，首个稀疏层prefill/firstDecode实际INT8两GEMM与裁剪、路由及checkpoint分片对照；先冻结72MiB/rank/case和8GiB总量、五原始请求、1200s/300s/零重试。不能以genericclamp修复冒充完整根因。性能继续暂停。


MoE18实际16rank五请求完整采集，10325项/1440组数值核验passed，225项固定证据双读SHA b39e808b0484790d5156afc0af91fc7c4322724cee38ce16ad78fdcb0220e2d8，原始MoE权重/路由/两INT8GEMM/合并未见错误。所选首层值无实际超10，因此不推及所有77稀疏层。eager14重复四图仍多一项、pair64及red64正确；eager不是保留修复。14已精确停止。

编译舍入20：实际IR RMSNorm明确要求BF16中间舍入，默认Inductor对同输入相对L2差0.25%–0.335%，emulate_precision_casts=True与CPU及原eager逐位一致。12条记录实际仅4种相同首token操作数，不能膨胀成12独立输入。19/20初始控制错误地比较capture尚未执行缓冲与replay；失败和原报告保留，20新CPU审计41项核验两次真实replay均逐位匹配参考，SHA37065c282ffd1a0231e359de3895d7c41a9a34d178bd8e19fef7a0914a82a20b。该证据只证明孤立表达式舍入机制，尚未证明完整模型根因。

21单变量候选：撤掉观察器与eager，clamp17源码不变，正常FULL_AND_PIECEWISE仅新增inductor_compile_config.emulate_precision_casts=true。新service15 API1407039/ticks552965627启动中，原始7请求与条件C8已准备但未执行；原请求/图像/采样保持原样，性能与自动跟进继续暂停。不因探针通过提前宣布三个失败解决。


21完整原始七项回归：red96/blue96/重复四图/文本/视频passed；tiny64双图为“红色，蓝色，蓝色”、单红64为“紫色，蓝色，红色，红色，红色，蓝色”，均failed，未运行C8。原生SHA895269ffd01ddc96b2b59b1524b3deee922d39c9955a728a4bc190ef20d3a166；80项独立审计SHA49556cf800e287a2c6b95a67733739600e20fe49458e5f7d01d9908d33b0461b，41项固定证据双读freeze4c2c8696f59d554ce1fbe3e3e37fa0755b7560ea8ef197980940b65dfa569d55。结论：舍入差异存在，但不是已证实的剩余语义根因；不因探针零误差保留该候选。15已精确停止（日志SHA db0e88e8a0a9828d1e8c6ae609c88553da6d5cb23b4c808a2e7f16bcbfa6c91e）。22恢复原13graph配置到新service16（1660573/ticks553105649），保持clamp17源码、无观察器/eager，启动中。后续先只读核对MLA量化权重吸收与cache/物理索引，尚未实施新算子或新请求，性能继续暂停。


### 2026-10-24 MLA25 有界控制修复（执行前）

23观察器误用 `first.attn`，实际为 `first.mla_attn`，实例17在readiness前退出，0请求；冻结该失败，不改旧证据。24只读分析旧18：Prefill首MoE输入/归并跨16rank逐位一致，首Decode不一致；归并确实发生，尚不能判定为collective根因。新25改正实际成员并记录首层o_proj本地量化输出和TP归并返回值，5个原始请求各一次，原预算/阈值不变；不新增数学替换或collective。命令与SHA见state。性能继续暂停。

25请求控制v1仍引用旧observer23文件名，被身份guard在dispatch前拦截，0请求，服务18健康。原回执保留于requests/result.json。仅修正控制文件名及新输出目录requests-v2，单次有界控制修复，不重复任何已发送模型请求；修复SHA写state。


### TP27 修复执行前契约

25首层MLA全部23253项/640组通过，重复四图仍答五项，另两原始失败当前eager通过，不视为完整修复。首层输出投影Decode BF16归并最大跨rank相对L2=0.752939%，Prefill逐位一致；旧18同token firstMoE已有6个rank把专家254换成89。26以25真实局部张量在原生PyNccl22703独立复现：BF16两轮均分叉，FP32两轮转回BF16后全部rank逐位一致且等于CPU参考。

修复限定私有HY4模型THead BF16 TP归并：量化GEMM仍原provider，RowParallelLinear子类保留加载和bias/return契约；FusedMoE通过runner_cls仅改原runner拥有的late reduction，保持SP/EP/DP/非目标平台原路径。新helper不按权重路径/服务名选择；不改vLLM或FG库。先CPU9策略/ABI检查及原生graph两次实际replay，再新clean graph19原始7例一次；三原始例全通过才执行C8守护。原positions动态轴−1保持。预算/回退/资产SHA见state，PR experimental；性能暂停。


### 2026-10-24 TP27原graph原始回归未全通过；有界组合28

新graph19全部16rank capture与新cache5440fd4acf通过，原始7例各一次：重复四图答4项通过；tiny64双图答红/蓝/蓝/蓝（4项）和red64答红/红（2项）失败；红96、蓝96、文本42、视频均通过。81项独立原生复核通过，正确性scope仍failed，C8未执行。TP跨rank数值缺陷修复不能单独宣称解决全部语义问题。

下一个有界复验只组合两项已有独立反例：保留TP27，单独加入此前native20证明可恢复显式BF16舍入的emulate_precision_casts。21单独失败不被改判；旧回执不重跑。新20服务/新28根，除一个配置字段外等于19全部argv，源码、权重、tokenizer不变。原始7例一次，全部通过才C8，任一失败停止晋级，不继续无证据flag枚举；性能暂停。

28组合原始7例完成：重复四图、红蓝96、文本42及视频passed；pair64输出红/蓝/蓝三项，red64输出六项红色，均failed。81项独立原生证据核验passed（15dcf50f6bb58b89049b5f7d88c0c4a0192fee4f6dbfebae3f9915761549af88），C8未执行。16rank实际编译产物CRC32/代码审计确认显式BF16舍入已恢复（df358f49582bb44c20cf1c121c00ad27674c8d5755fa10ebe70d3af8df15405e），但不是全部语义根因。原始媒体bytes/数量/RGB检查有效；小图视觉pad数与错误项数接近仅为假设。原始ZIP中处理器同样使用newline列+imagepad，暂无证据改视觉拼接。按冻结合同29精确停20、冻结28、以19原argv启动新21，撤回新增编译开关，保留已独立器件验证的TP27/clamp17；随后只读全层量化/加载审查，不追加无依据参数试验。命令和SHA先记录于state，性能继续暂停。

29恢复完成：21（2183411/ticks553895702）health200，源码与19一致，原graph配置、16rank cache5440fd4acf及mixed10/full6 capture确认；readiness SHA7658c679791fdb4661503f0fdc17a2a1f070afc85c3594ad12070f0b44c671ff。准备30固定序列因果对照：3原始prompt/images保持字节一致，Decode仅返回token IDs/logprobs并限定首32token；选择预冻结的初始canonical前缀K<=32/K>=8，CPU和实际tokenize完全匹配后做teacherforced Prefill。最多6诊断请求/每请求300s/总2100s/零重试；差异仅定位不自动认定根因，不当原始语义回归或性能结论。旧15序列的CPU控制先因BPE重分词/renderer换行未通过，0请求；修正后3例全部精确匹配，SHA160a8776b008796900ba747194cb716217c44f13988df3c9c15232f4b3dfdbbe。旧失败控制回执保留，未改任何模型源码。

30部分数值证据：实际expanded token准入3例通过（8524e3bf9b166b90037005e4e817daa4683b78e9335a0cfa053c73289c7e2bd2）。固定序列red64的32token对照完成，首输出token logprob差0.616904/teacher rank2；最大差0.949384、均值0.129746，3处teacher非rank1。首输出token本身来自Prefill，不能唯一归因Decode位置。第二例最初32token存在非canonical BPE分段，找不到预设K>=8的精确text roundtrip前缀，按合同停止；不放宽阈值，重复四图诊断未发。共3次模型请求，其中首个Decode保存后复用，未重发；75项独立复核passed（80fe2f115e7e764970d55e15215b0e8bf275c7b3ee5de84d0acf25aa842be5a6），33文件+21日志固定字节前缀冻结a6523e26f7ce415610ba843cfa79e45ffdfb4894c246595e5945f74822a95d31。媒体bytes/tokenIDs严格一致，但没有取证两请求实际vision activation相等；差异只作为数值敏感性线索，不证明语义根因。21健康/idle/0preempt，性能暂停。

31单次有界算子检查执行前：LMhead15数值参考只覆盖M1；30在Prefill首输出即漂移，先检查真实UnquantizedEmbeddingMethod.apply→default_unquantized_gemm→F.linear，避免直接假定F.linear provider。rank0完整7552×6144 FP32实际checkpoint分片、旧15真实head输入6组，M1/32/85重复同一输入，全7552输出比较批量/M1；选取真实top16与前32输出通道做CPU FP64同输入参考。保持WorkerFL实际注册及highest/TF32false；480s/allocator2.5%/free>=3GiB/peak<768MiB/零模型请求/无源码变更。通过也不证明全模型正确；失败先保存原生counterexample再讨论修复。合同与SHA见state。

31原生18组语言头M1/32/85均通过，最大批量差5.91278e-5；21项固定证据和旧15实际M1 logits交接独立复核SHA6a1bb0eb63bd7612b507b7220fcef46f343641b958b896f8cab21e83a1439b3f。32首层W8A8实际adapter计算54组全部完成；末尾CachedOp没有__dict__导致元数据vars导出失败，原失败保留。仅CPU读取已保存完整quant/scale/output张量独立重算：INT8、scale、selected64 CPU INT64输出、所有输出通道批量缩放及旧16实输出均逐位一致；3种独立输入/投影，不夸大为54独立输入。独立0e103504b216244b3f060a4ac57ab8f66f1c1fb2cab61e727637384ef6ccdd75，58文件freeze ce0fb1a9272542a99824cfa0f4c9dd6bfab8d11506c3557a18fc299eb4d0166d；没有GPU重跑或新模型请求，原生总回执仍因metadata失败缺失，精确peak未导出。

33设计归属：仅修复已有TP27 helper在真实Inductor图中BF16舍入被移除的问题。保留FP32 collective及Row/MoE归并所有权、Thead/BF16/TP等策略与fallback AST不变，将FP32→BF16变为带fake shape/dtype的幂等Plugin customop。此为计算语义/graph边界模型shim，不改vLLM/FG/权重，不按路径/服务名路由，不加公共配置或环境开关。先以旧26真实16rank求和向量，在PPU0编译“BF16 round→FP32 residual加”最小反例：选择负的已舍入值，正确结果为0；比较default旧表达式与opaque新表达式，再capture/两次真实replay及重复导入。最多480s、allocator2.5%/free>=3GiB/peak<768MiB、零模型请求/零新collective/零重试。通过仅是边界primitive证明，不能冒充新全16rank模型回归或剩余语义根因；未安装当前源码，后续部署仍须精确停21/backup/helperSHAguard/new22graph与原始7例/C8条件门禁。PR状态experimental，非目标平台仅静态策略不变，硬件未测。

33原生反例确认：16份旧26真实FP32求和向量均在旧default编译consumer留下5665个非零（max0.000915527），正确两段舍入参考为零；opaque新边界均逐位为零，两个实际graph replay均为零。60项独立CPU/fake/空输入/非连续/输入dtype拒绝/幂等及不变fallback策略检查passed，独立SHA8d73aa8496f4bf9d138cdeb3f3afbb42a0e0c0c1145497880129b0e38c056523。原生SHA60b445e0336f1db9d85e4033a58bed2a6b53745cc3fbedbb2383a2bd2ea69e3b，candidate helper0d4700af5da54fc4735aad18b1d795a21ae732a5a7d5de66e2f71371ba9ea5db；尚非新全16rank模型或语义根因证明。

34部署前冻结合同：4500秒总预算（startup1800/original7 1500/每请求300/conditionalC8 600/reserve600），只改33 helper，精确停止21、备份旧1463helper、核验三库HEAD/status/全部sourceguard，再新22沿21 argv原样启动。仅新VLLM_CACHE_ROOT隔离缓存，避免旧编译产物重用，不变dispatch/模型参数；须16rank FX中见opaque op、graph capture/健康/0preempt/fresh零请求后方可原始7例一次。JSON请求bytes、顺序、温度、max_tokens与解析标准不变；三个主例及其余守护全passed才C8。任一既有passed守护或重复图变failed则精确回退新helper并新建恢复服务；若只有既存pair/red64仍failed，仅以实验性数值修复保留、不宣称语义完成/C8notrun。命令、预算和SHA见state，性能持续暂停，无GPQA/性能/新profiling。

34 live TP16: all16 fresh FX graphs contain opaque rounding op; mixed10/full6 capture completed. Original7 ALL passed, including duplicates96, pair64 and red64. Native e1ed4025bb113ce5ce3536ce3f2be620e2e612108d069e96eb7ca9e24220b5ff. Conditional C8 still failed pair64 (red/blue/blue) and red64 (red/red), other6 passed; native a9acf698eaff9502d9fe2fcac8f13d98e2a16c695b6e0a37ac07f0991c0e8af5. Independent122 evidence checks passed 68de9057d9ae2809eba4eec3fadf93c3cc7e3b5cbe96327eeda888ca6afe3f63, not a C8 correctness pass. Freeze97 files 8ff39e70066aecc596f9c53463d242379ed4ddf25a11969d07fb1ccb77b890cb plus fixed log prefix. Helper33 retained experimental numerical correction; NO functional promotion or full semantic root claim. Service22 idle15success/0preempt. Performance PAUSED. Next: compare exact serial/C8 input embeddings, all Decode positions/token handoff and head inputs; no34 retry.

35 boundary diagnosis: temporary init-only observer, same mathematical AST and graph key7c27d1c305/mixed10+full6. Original10 once completed; serial tiny pair/red passed, C8 pair and duplicates failed (nativebbc6571ef33ce429277971df4617e5e1d88b24f67caf21a1745512cce30fbeb6). Real maxworkerbatch8. All16 image serial/C8 inputs (including image rows) bitwise identical, but first prefill head x differs23.5247%/20.9551% relativeL2. All16 firsttwo head states agree within eachstep. Actual8832 position rows and8672 sampled-next-input handoffs pass; first output difference already Prefill, not explained by Decode-position offset. Initial fullfile SHA audit reported63findings and is retained (fddbf728...); all48 native receipt fixed prefixes independently match e3d8e314171b4c0bc30c1a2654c590675c482c34959773ad9f6352ab6185abed, trailing unused async head/sample events append after receipt. CPU prefix audit56fcc671e8582d7249ec70dde923b1ad96843a3bf7ee561800620349c6a84f53 has zero structural/mapping failures, preserves15 video-input-rank numeric findings at120124 rows. Independent58 checks2fcc23390e6c1e47ccc1fb4baf3d531143d144d96689c9fa490acd3a40155531 validates ONLY scoped image boundary evidence, not a full video or C8 pass. Remaining boundary is inside language model; no first divergent layer/root confirmation. Performance stays paused; no retries or threshold changes.

36 native prefix probe (no inference, PPU0 peak332753408bytes): same first HC/RMS last-token output bitwise acrossM1/M54/M66/M485; compiled-vs-CPU2.9469e-3relL2 rounding deviation same across shapes. FP32 writegate variations<=1.61e-6 retained. Two logical cases share ONE unique last-token vector; do not inflate coverage. Native0aab2184b3c628363fd35134454842dbe8f9a42151fdcba4ce7f9379c2d682c8, independent31checksd639a2d11033cdb43139eb41b44855b558d750b422ccf916ccbbb324458857ba. No new source fix, no semantic resolution; first language sublayer divergence still unknown. Next bounded diagnostic: deliberate eager all-layer selected-state bisection plus actual C8 MLA/KV metadata, compare same original requests; no performance.


37 eager reference completed11 exact original bodies once: pair and duplicates failed identically serial/C8, red64 passed. All16 selected78-layer Prefill/firstDecode states bitwise exact serial/C8; 11536 actual causal MLA query rows,608 numerical comparisons and target KV values passed. This does not cover full graph model or full37 input embedding equality. Independent240 checks; frozen416 files SHA153711edfdcc37c5e3d9c7bff703de86b3786a2b93b7cd6584c7604565c929a4, second read passed. Diagnostic24 was found idle past7200s deadline; no new inference was sent, original budget/overrun preserved, exact process tree stopped and clean init restored. No eager retention.
38 actual graph-witnessed padded sizes M64/128/512 added to native W8A8 checks.45 comparisons plus18 actual CudaGraph replays passed; CPU262 independent checks include all target output channels INT64. Frozen107 files SHAee6f43248c472ceecb9f06dd640c3b4085cb93cd079f0f1a50bf6bd94c6bc221, second read passed. Native kernel coverage cannot prove compiled fused fullmodel operands. No semantic fix claimed.
39 new bounded contract5400s prepared: original graph argv, init-only observer firstMLA existing opaque runtime boundary; no HC/norm/layer hooks, mathematical AST unchanged. Full image inputs/q/kv/cache/head Prefill witness all16; callback presence mandatory on first serial before further dispatch. Same original11 bodies/max counts, no retries. Clean graph recovery required. Performance remains paused.


39 actual graph boundary completed11 exact requests once, all16 true firstPrefill MLA callbacks, actualmaxbatch8. Full image inputs/IDs/positions bitwise serial/C8, firstq/KV already differ before MLA.11360 causalquery rows/320numerical comparisons passed; allselectedtarget KV covered,528 prior guard KVvalue rows unavailable retained. Firsthead drift max29.6832percent. Independent178checks81d404f17123e48dca926e4c2245f16dfef148fc924bc7b248e1fd85aa893d2d.25 precisely stopped and initobserver removed beforebudget;286-filefreeze1a990d4e820c930dc6cf5b4239493a161242525d3d73c984cb01d7649328bd32 secondreadpassed.
40 ordinary torch.compile prefix=eager butnotlive (q_nope~0.88percent); initial missingVllmConfig error preserved, corrected contextCPUvalidated. Independent35checks5d0548be8f5ee144e0f86758fb3ded3cbf027e067b0132e3f4985148206a5352.41 soleadditional actualVllmIRLoweringPass reproduces every live39 q_nope/KV value bitwise at64/128/512. NativeSHA d2293d408ab5346b12940e7b205ce12f859024764411bc411d18e04f62b27ed2 proves nativeBF16 rounding loss in firstprefix, not allsemantic errors.
42 narrow model shim retains original IR RMS/runtimepriority behind opaque boundary (TheadBF16/2D/weighted/native-forward only; fallback unchanged).18CPUchecks inclpositivehit, fullprefix42native matches41eager and batch-equivalent realimages,2actualreplays withchangedinput passed. Native37fa4218aceaac6db4c58b3bd50c2f90e9da67a822db47c08969746fb7c0f7e3, independent43checks1d3f09511d06afc20d37a5cbc8c2000bb9d79a81e296c450c0cf4c8a4e4469d2. Stageargv-limit/runpy import/probe monkeypatch failures preserved; no live requests or installation untilfinalboundedv3passed before22:27:30. Only5RMScalls/helper installed; ASTreverseproved allothermathematical nodes unchanged. No vLLM/FG/FGV/weights/tokenizer changes. Newclean26 PID3093821/ticks556800833 starting originalgraph/noobserver; original7/conditionalC8 pending. No semantic-root closure or functionalpromotion; performance PAUSED.


2026-10-24 23:20+08 HC43-45 native numerical diagnosis (performance PAUSED):

- RMS42 original7: duplicates96 passed; pair64 red/blue/blue FAILED; red64 purple/blue FAILED. Four guards passed. No C8. Independent82 passed;117item freeze `025cdb9cd54287b6d2ee1d60f222b4804cda7d470f238d074d97fd0564779c51`, allSHA and688692byte service logprefix verified twice. No semantic root closure.
- HC43:6 real firstlayer Prefill/firstDecode operands, M1/64/128/512, four read/write boundary modes (96outputs). Write-only remained numerically different. Read-only normalized24rows exact, but3paddedred64 FP32gates differ1ULP. Both boundaries made both outputs exact. Independent218 retained gate differences;31item freeze `e92d577c889aad4cb05a4c291190708440e6cc5e11da570963802d27d1ecd6ce`. First overbroad gateexact verifier failure preserved.
- HC44 read-only native candidate failed independent gateexact assertion, never installed/no modelrequests.37item freeze `d9ca1debc197ebb8cf976a33fe28dc4912f8ac843fa5932a9544571ee2afeb5e`; no relaxed threshold.
- HC45 preserves both HCwrite BF16 state and HCread FP32gate/native order as opaque Plugin ops. Same formula/weights/argv, RMS42/TP33/clamp17 unchanged. CPU32/native24all outputs exact, two graphs each two actual dynamicinput replays exact; independent84 SHA `381729471a4b18368c6324102e360069220c0df850e763a23917f30482615085`. This proves a numerical boundary mechanism only. New clean27 still requires actual16rank FX hits/original7/conditionalC8.
- Precisely stopped idle26 PID3093821/ticks556800833 in NEW45 recovery before42deadline; container remains up. Final26log696828bytes SHA `28f5a555f6a7f07df1a5c1253befbe33e9101de0fc7eb36a72922ad575776b9c`. No old42lifecycle/refreeze.


2026-10-24 23:40+08 HC45 live validation FAILED originalscope: clean27 PID3332091/ticks557105933, originalargv/FULL_AND_PIECEWISE/noobserver/eager; all16 actualFX156HCread+156HCwrite+313RMS calls passed SHA `1520a79627a6c1ab7868a448839e703b8ab5481c071145a6bc5a803c2899ba92`, freshcache7cf18fafaa, mixed10/full6capture. Original7 once: red96/blue96/text42/video passed; duplicates96 returned5red/blue/red/blue/red; pair64 red/blue/blue; red64 sixblues FAILED. Native SHA `0ba875ff4ddbe5e78f32571b8a6b9ddfe2e2e520507a99a0b5cb221d6bc532fa`; independent nativeaudit SHA `51f5641cbb27752727240b8c589e888698863dd517986bbbcf171550f9b221d9`. No retries or C8; success7/idle/preempt0.120item freeze `a7d89a6e29f798a4b633d7093c55c7ae3dbc31cee7073fdd9d55e8de5afd28a8`, secondSHA `8abade885afb2f6247844a5d49c264bd5789329508c43d5dfd471ad5e51abfca`; log680236byte prefix verified. The mHC numeric mechanism is real, but it is not sufficient causal proof/resolution of these semantics; no candidate promotion.

46 bounded next falsification: final HYV4HyperHead remains an exposed FP32 gate/reduction-to-BF16 boundary before RMS42; test6 actual37 final-layer residual operands,24shape rows, original vs opaque sameformula; no live source mutation/modelrequests/performance. Originalrequest text/image count/size/generation independently read unchanged and expectedcolor/count contract is faithful.


2026-10-24 23:52+08 next finalboundary trial47: native46 used6actual37 final-layer residualstates (Prefill/firstDecode) across24shapes. Original compiledHChead20rows nonexact vs sameM native, maxrelL2 .000248001568/maxabs .015625. Opaquehead24exact +4actualreplays;106 independentchecks;32item freeze `418c7d20da5a7cafc8de508d72db04bd251ae023380b3f1068ecae397847c081`. Limitation retained:2of6M1native head results differ from old37fullbatch head, so sameM primitive equality is not a trusted fullmodel or batch-invariance oracle.

47 actualcandidate (one extra finalHChead conditional/opaque op, existing45/42/33/17 unchanged) passedCPU25/native24/replay4/independent108 SHA `43d0c44d465d0e4d736b981dc757ec210a6488bba6c705f972cb2a54ad3f8f7f`. Native SHA `748600004c54ae07d747389749aff80ed821ed81aeee7844b4387d81936788b7`. New47prelude precisely stopped27 within45deadline; final27log691585bytes SHA `f123be8e5b704d0ec4047072fc81f4c401149ac1a374c22a80afe3ce6ef8df3a`. Installedmodel `c54af5abe5904b0ea5f4962c92d456e6f5c39af345c38b3029c7139b24509e9a`, stable_hc `ac874bb006f7d848570f02e599abd2e12d7d4552b42081e048c79c4a3bf3d366`. Newclean28starting; no observer/eager/globalflag. Last boundary-fence candidate: if original3 stillfail, stop adding fences and review complete actualexecution/loadedweights rather than unbounded precision toggles. Performance/automation stay paused; no semanticroot closure.


2026-10-25 00:10+08 CPU48 whole16rank first-attention-tail math reference completed without GPU/modelrequests:6originalcase/stages x16ranks, FP64 gate then BF16 sigmoid/product, dynamicINT8 and INT64Oprojection, FP32sum16->BF16. Actual37delta differs byrelativeL2 .001234-.002306/maxabs .001953125; no pass threshold or root claim.217independent evidence checks and11itemfreeze `b15671101a216b010775ab161d09ed724aa28dfcf3176a57957e5ae9f2654197` passed; nativeCPUreference SHA `66def25198e0ede7bd9e41060fe493be41f323f384322f78b464f1c21aff6265`. This compares checkpoint expectedshards; it does not prove actual28all78 loadedweight equality.49native sameinput fullunit operator review is prepared, NOTdispatched while28validation active and onlyneededif47fails.


2026-10-25 00:23+08 current bounded diagnosis result:47 exact7 originalbodies completed, duplicatefour andpair64 pass THIS run, red64returns yellow/yellow/yellow FAILED;4guards pass. No C8. Originalnative SHA `ef97db759afc9fdcf9d6d7a97b5b6a1d6368bdd6cfbc88760aa8efd7d48bfcbd`; independent SHA `68473546549803f49e638c35169119b3c4e4cf0a2ef6b55524ae19f2d562da1f`;129itemfreeze `0f867deb5424214d9214af2411419126074242aed1a36918055911c35d258fb9`, secondSHA `86e58f3920cd3d20ca86b14a381cf9cf91bb7c5360ef4ca360f68a80a3601ab9`. Log676729byteprefix SHA `625dcbc8742cde9fbfcbb36f2ed1933fd47435552d14757d0641e0b048e839bd`. No permanentsemantic/rootclosure claim from two passinganswers.

Native49 executes the complete sameinput language layer0 gate/sigmoid/product/dynamicINT8/Oprojection/FP32sum unit for96frozen realrank operands (6case/stages); ALL6 finalresults BITWISE match true37TP16actualdelta. Native SHA `41405f1d6c1145dfd5d78bc5dd7b6241749b5d110b93e8d52aeada9b07f31ec5`;116independentchecks SHA `ea7c9823510dd0ab3358ecd3d7a1ea241dde114e62a9fad63641cfd9ab4d6f7b`;11itemfreeze `e3a59dd866d1f0feb95db9589b8ad87842e92e48501ba85b0a8eb6a02042187c`. CPU48vsnative differences begin in93/96gateprojections,33sigmoid/product stages,2scale stages,67quantized elements; they do NOT establish kernelcorruption. No automatic kernelreplacement. Scope remainsfirstlayer/sameinput, expectedcheckpointshards, sequentialPPU0replication ofall16 operands plusFP32sum; no realcollective rerun, no actual28all78weight equality proof.

Fresh50readonly runtime review SHA `cdfa3523e1e04a85e12a65c09240bcdf0f6ff0a583e123075c2d63d7752ee65a`:clean28PID3578225/ticks557295466, originalgraphargv/noobserver, guardedmodel+helper+FG/FGV/vLLM unchanged, health200,success7/running0/waiting0/preempt0,no active validationactors.47frozenfileSHAs andlogprefix rereadpassed. Containerup; no profiler/performance/GPQA/gate.

Remainingdirection (preparationonly, notdeployed/scheduled): capture actualgraph all78layerselectedstates through existingopaqueHCread/head boundaries with nonalias fixeddevicecopybuffers, after CPU/native2replay dynamicindex/input proof; actualall16FXmathASTequivalent47; compare actual78layer loadedquant/norm/HCweight samples vscheckpoint. Firstdivergence must be localized on a reproduced originalred64failure before changing another numericpath. Stop on missing/stalerows, changedmodeloutputs/graphmath dueobserver, pointer mismatch or unknownrequestoutcome; freeze/replan. No furtherblindcast/precisionflag trials or presumedcheckpoint-quality blame. Performance and automation stay user-paused.

2026-10-25 09:30+08：上述方案已执行，不再是准备状态。51快照协议22项检查、两次真实graph capture/四次改变输入和选行的replay通过；新29全16rank语言graph AST与干净47逐项相同。原始三例各一次：单红64答蓝色失败，双图和重复四图通过。全78层选中Prefill/首Decode状态均已保存。首个选中状态偏差为layer0/attn/post，但单红64/双图完整图片嵌入在语言模型之前已有跨rank差异；末尾文本行相等不能证明整批语言输入相等。51分析SHA `5c9f39bd3c7b88b1e3e48ace4c55873f870349cc42801707ddf769c3d21b84ef`，请求SHA `5d764a4cda5d60f97db085d1af420790765bc7d84df64638c893a892bd8532ed`。首Decode仅在token/位置一致时比较。

实际加载参数：1690560个已映射坐标样本一致（SHA `93f5660b44d7fee3df5dcb5a5144bfbe862b7dc5a031cacab6eb369388ac17c9`）；补核1584个gate/indexer参数的25344个样本一致（SHA `d7eb71d0c43594c3709c237575889554d191e15dd11bdc4d5950e7fd48d0053c`），余16个HCHead标量经0D/单元素映射一致（SHA `49e9b4d30bde9700755057ae707906f85f39c1b7bd650777f9246e90f196250d`）。合计1715920样本。范围：rank0全部78层、其他rank全部非expert参数和指定expert层；不声称全量权重或每个expert全值正确。

52对首层门控进行同输入编译分解，发现BF16 sigmoid/product边界偏差，但未逐位复现51实际整层写回，首Decode还保留与旧49非一致情况；因此未据此再部署语言边界补丁。53的40/72patch真实视觉partial归约跨rank一致。54追加实际小图16/24patch形状后，BF16归约在16rank/两次重复间出现最高0.7553%差异；FP32内部一项MLP仍有约1.1767e-9相对差异，原始记录保留，不称原始FP32全相等。真实返回类型BF16的192项独立检查均与CPU FP32求和后转BF16逐位一致：SHA `e3b2804e1cf0a09a18a78d4bdd01ca4b883d0911bddba63ad72be26d9ee0fb89`。53缓存单红夹具缺投影输入的失败、52路径错误和51首次审查时间判断错误均保留，不改判为模型失败。

55据此只修复视觉侧两个RowParallelLinear实例，复用既有HY4StableRowParallelLinear，保留rank0 bias、原projection和归约归属；语言数学、量化和配置不变。目标vision SHA `64e8f38047cad3eae1fc4347fff9c97bf005fa57d76d8157163da5328b34918d`。临时观察器已撤回，29在51原预算内精确退出。新干净30 API4069550/ticks560730674，原FULL_AND_PIECEWISE/TP16/2048/prefixOFF/4图，等待一次原始7项及全通过后的C8；语义根因尚待该单变量回归闭合，pr_readiness=experimental。性能、GPQA、正式gate继续暂停。

51–54新证据346项/2261534058字节已冻结到新55的`predecessor-freeze.json`，SHA `3e9a4a0144f3547e05f195a989bece5e6eab10edda4920869cf2ffe44de81e7e`，二次复核SHA `c5b219dd39c42dd50192e02cbc49e88040be3f11ec24216c745ec641ac8d253b`。仅保存于原优化容器；旧47/49、004/006/007及retained冻结不改。

2026-10-25 10:02+08：55干净graph回归仍有单红64误判（蓝色）；重复四图、双图及4守护通过，不执行C8，不将组件修复升级为语义根因闭合。原始请求/结果SHA `223278b64cdaa14b812f947e7f06e18f8ace4d2c5149831d0173a4339f5c6530`，独立复核SHA `0b1a612ef4ba6fd016a23123289a57b60352bc7c3765e1e69052bac302dfc54c`。79项freeze SHA `04182c9415bfe3d6bd52e158a0e4dac507ab8647b38f26e345be720ac8e874c9`，二次核验SHA `464810151129b83a72d4a56edcceac4091aecd163bdf1237b9eb8270102f16f2`。冻结命令SSH会话中断后，仅只读恢复确认已完成，无重发。一次新准备命令的自动权限审查超时也已保留；本地准备与授权的新56stage拆开后已正常执行，不是等待用户批准。

56新增完整首层取证协议26项、2graph/4动态输入replay通过（SHA `2851e709aaad8e56d4fe53b291eec2ec362a54362988ea8285c40666709c8ab8`）。55旧30已在新56回执精确停止；唯一31 API112702/ticks560931782 正在启动。保留55视觉修复和47语言数学；仅复制Prefill实际完整首层权重、完整归一化输入、实际MLA输出及78层选中状态，先核验完整图像输入跨rank一致，再用同一实例的真实操作数/权重比较完整gate→INT8→Oprojection→TPsum→HCwrite。57仅本地离线程序准备，不在56采集完成前派发。必须原编译路径重现实际写回，且受保护路径/动态replay逐位匹配原生，才允许提出下一处修复；无新精度开关或盲目边界试验，性能保持暂停。

2026-10-25 10:25+08: 56 actual same-instance full-firstattention capture independently passed. All16 full imageinputs and78 selectedstate replicas are bitwise equal. 288 actual loaded firstattention tensors/908906752bytes fully match correct checkpoint TPshards; independent SHA `2c2bae722efd043b8be02c9742f34e0b4aa48afb34031a1b31b2aa07e8b24299`. Temporary observed31 original3 once: red64pass, pair/duplicates quantityfail; no semantic closure.

57 full sameinput actual gate/dynamicINT8/Oprojection/FP32TPsum/HCwrite reproduces actual56post bitwise for all3. Originalcompiled48rankpartials differ native. Sigmoid/product protection alone leaves31partials nonexact; full originalBF16 gateprojection/sigmoid/product protection makes48/48exact native and2changedinput graphreplays exact. SHA `5a42e6335604f6a3929db0b52842ef1ae6827b7f37fff4b9ea9c304531272884`. This is causal numericpath proof, not yet semantic closure.

58 candidate restricted to Thead/BF16/2D/unquantized/no-bias/elementwise capability. Otherpaths retain originalfallback. Actualcandidate48operands+2changedinput graphreplays exact native SHA `98215a0bd5d1d594c9924275c1cdb24d9d14f47c7bd914dbf7f2f75ad2e1cb65`; independent124checks SHA `30943c2eebb5e751f6db42cdbaef95c74ee1d543f77902289c29832269c37615`. HelperSHA `0c02dd0a1cad74bdc76db6cb83d1dcd2fbe20a1a42f083be97e2455054012453`, attentionSHA `45bd23e88fc6ad858bd85843101239726e86d445c3aaa635c02316226f5778f8`. Stop31exactly, remove56observer, retain55vision/47math. Clean32 original7once thenC8onlyifall7pass. No new precisionflags, weight/tokenizer/quantizer edits or performance/GPQA/formalgate.

2026-10-25 10:50+08: 58clean32 original7once completed; duplicates96/red96/blue96/text42/video passed, pair64 returned red/blue/blue and red64 blue FAILED. NoC8/retries. NativeSHA `0e41fa672a9abcf86fdcac87cb9d82dfd98f8ff50e0a0b292ef302245088410c`, independent84checks SHA `afe9416fbb4f145f1d8f907b2f9c303bee3e8e0f9eec7494025fc7097c40bbbe`. All16rank/78layer actualgatecalls and layerparametercoverage passed, oldboundarycounts match55 eachrank; readinessSHA `37d8e33c9df62bec6313e31f698f18f076bd7af24284244f0ed7bbcf2392203f`. Initialchecker expected `.default` suffix absent from actualFX overloadpacket calls, failed beforeanyinference; preserved and replaced by strictASTcall/parametercoverage checks. Interrank ASTfirstdifferences are actualCUDAdeviceindex0/1/... rather than changedmath; rawdifferences retained. Model/service not restarted forcheckerfix.

58numericmechanism real but insufficient semanticclosure.180itemfreeze `95f9a6fffcab009f0c356fef6ca377862fae6e2c9932bac83d7a63c84d9aa2ea`, secondread `f383bf92f21d87fed52bfc6e2a9e026c413da60fd9fd23750937e92312ce9c2a`. Clean32idle success7/preempt0; no performance/accuracygate.59bounded offlinefirstDenseMLP falsification uses actual56selectednormalizedrow repeatedtoactualpaddedM, checkpointexpectedTPshards (notfullactualMLPweightproof) andnative/compiled completegateup/Silu/quant/down/TPsum/HCwrite. Integer/perrow path hasnointertoken dependency. No newmodelrequests/sourceedit. Ifnativealreadyexact actualpost, rejectanotherSiLUfence and continuewholeunit evidence.

2026-10-25 11:00+08: 59firstDenseMLP hypothesis REJECTED. All48native/compiled rankoutputs bitwiseexact and all3whole HCwrite states matchtrue56post bitwise. NativeSHA `b79766c59e5158fef6a2a033d2ccc03c2bd25e44b0717770964cd5cdd175f245`; independent54checks SHA `866079d023ade17c7722e49dc6c0d0f2bc4f2cc21239569534ee48ed4fffa904`. NoSiLUfence/deployment. This uses expectedcheckpointshards and real56 selectednorm repeatedatactualM; nofullactualMLPweight claim.

60preparation read actual router/config: E256/top8/ngroup1/topkgroup1/renormalizeTrue/scale2.827/clamp10. Initial contextreader assumednestedtext_config butactualcheckpointconfigflat; failedbeforeGPU/modelrequests, preserved and correctedexplicitly. RuntimecontextSHA `46fdaf530e573114bef39bf372dc3c502b25a3faf48b46b5979e2b1e9ce3425b`. Bounded firstsparseunit offlinefalsification uses true56normrow, originalE256kernelshapes and selected8expert checkpointshards; unselectedzero-filler neverroutedto. NativeFP32router hypothesis, experts/shared/FP32TPsum/HCwrite comparetrue56post. Not fullmodelreference, actualfullweights audit, ornewsemanticrepair; mismatchalonecannotjustifykernelreplacement. No additional modelrequests orsourcechanges.

2026-10-25 11:41+08:60firstsparse native router/expert/shared/TPsum/HCwrite matchestrue56post for all3; nativeSHA `c3e7c9cf2e8ccfc9cba4d67a2470f769608630b71004655a79d5557e2bfd126a`.59/60combined105 independentchecks/14fixeditems freeze `9d37732a8ccce51715e8f3a770c5e1af13fa419f4e0fb74164d7e25f21452291`, secondread `41db7f659ccaf6187c982cb3a7dc793d9c40b51ee153ec6515a0bdb2cda1ce82`. No new numericpatch.

61new diagnostic has34protocol checks/2graphs4changinginput replays passed SHA `783bbb0ebfac65264f7ac7ebb1c13ae1a1acade183e7da090bfd7442f2e8a3a5`. Reuseone6MiBnormdevicebuffer withGPUproducer-layer marker, readat existingMLAeagerboundaries to collectall78norm/Q/KC/KPe/output wholeprompt rows; fullactualattention parameterhashall78, first2fulltensors. Total7200s/startup1800/request1800/CPUaudit2400/reserve1200; saveddata16GiB/perrankcapture224MiB, disk>=200GiB/MemAvailable>=128GiB. No profiler/performance.61newprelude stopped32PID361270/ticks561098624 exactly within58budget; final32log672117bytes SHA `1fb67451e0ecf5f76939cadecf2b1ddfe9acfb0c5994830e2d1980019767ca3c`. Newunique33PID616716/ticks561462400, launch1792898780.3654895, originalTP16/FULL_AND_PIECEWISE argv and58modelmath unchanged; onlytemporarysnapshots. Source61SHA `6e1dc80e1052a0ef9a768c2bb4bb804c1680cb1a15e449246048ff784036319a`. Two readonlystartupinspect interruptions stoppeddispatch beforeanyreadiness/inference; exactsame33 recoveredreadonly andnowcapturinggraphs. No mutationreplayed, originalstartupbudgetunchanged; readonlytransportwait increased separately20->60s/SSH90s/max3failedprobes.

2026-10-25 12:30+08：61原始三例各一次已完成，单红64“洋红色”失败，双图和四重复图本轮通过；不得改判旧失败。全78层/16rank实际注意力参数18816张量、53799906816字节完整值与checkpoint正确分片逐位相等，独立SHA `eb59665d9c2e1067f667b478efb9baffba6c55306fe4019eb2206751d0f37dc3`。48份实际graph快照7621053816字节，整prompt norm/KC/KPe及选中状态在所有rank逐位一致。只覆盖attention全部值；不声称全expert参数或全模型正确。

62原生同输入逐层扫描全部78层Q非旋转部分、KCnorm与实际MLA输出之后的完整gate/INT8/Oproj/FP32TPsum/HCwrite，均逐位相等；SHA `5591829907cc78daae83279c929d0df61ac96955c958a1599e84c08c5cf195f5`。不覆盖QPE/RoPE、MLA核心和Decode。63输出头LMHead为未量化FP32路径，实际FP32输入数值恰等于BF16norm。初版M1HCHead参考与真实paddedM不一致，保留其非因果差异；v2按真实M复算三例全16rank的HCHead/norm/headx/logits，直接从实际headx计算logits也逐位一致，SHA `858b9c0779804b300c1f6454c046b7d22cc74cc6120a1d2000afdc5d70388e01`。不部署输出头量化或精度补丁。

64第0层RoPE首次出现native与实际graph的差异，Q最大0.0625/K最大0.03125；实际运行时为MRotaryEmbedding.forward_native及GPT-J相邻维度布局，可疑CUDA NeoX kernel并未命中，不能错归因为旋转布局。65使用实际第一层操作数及已完整核验的checkpoint分片，三例全16rank（48组）原编译Q/K旋转逐位复现保存的实际graph，CPU/GPU三角cache在有效行上均能复现；不透明原生BF16乘法/加减边界逐位匹配native，改变输入的两次真实graph replay亦匹配。SHA `7270cec18551e81732f5707781b3f7ad833b3334d062fd22205dea6206ddd6b9`。这是首个可复现数值机制，不直接证明答案错误根因已闭合。

66候选仅在THead/BF16/三轴MRoPE/64维GPT-J布局调用私有Plugin边界，main和indexer两处接入；其他能力保持原模块fallback。attention AST反向恢复与58完全相同，vLLM/权重/量化器及配置均不改。实际helper三例和6次改变输入graph replay逐位等于native，fallback与indexer形状检查通过，预检SHA `d8386dbf8ea0d1d2a0b86a3b699103a2250071b46517e0d07c1e130df678cf70`。初次预检临时模块漏sys.modules注册在编译前失败，旧输出保留；v2只修复测试装载方式，无模型请求或运行服务修改。待冻结61–65证据后精确停止33、移除观察器，启动干净34，以原始七项各一次及全过后的C8验证。总5400s/startup1800/七项1500/C8最多600，无重试/精度开关/权重修改。性能及自动跟进持续暂停。

66 prelude complete:61–65 243items/9529176800bytes freeze `5d5f36936ff38ab2bc93fa2d4959264a08b0adc3c4db1c7044d08e0403bfec69`, secondread `1b0c792308d9f8e8c55be3c2c81bcf21386859b267d1a033c64567864c5e62b9`,96independentchecks.33exactstop PID616716/ticks561462400, final864020byte log `b81ac998802d894e300a3627f0cec4da34efdea9dafa2bf7d994a0f8014bb6df`, withinoriginal61budget. Clean34started PID869607/ticks561847162/epoch1792902627.9867606, noobserver, sameargv, helper `fd3f5797973951fced62f5659649f8a726c7aa1e453fd166b55ac979c0d22061`, attention `17b8fe3a4a3792478c28f48f5f85a727130b2ed995174789a3c4d91634ab64be`. Uniquecontroller waitingreadiness; no66inference yet.

2026-10-25 12:48+08：66干净34全16rank graph准入通过，readiness SHA `c4440dc9693574cf1d113823254ac40da010a2109514d4695dd737fb61fc6e02`。原始七项一次：red64红色、dupe红蓝红蓝、蓝96/文本/视频通过；pair64红蓝蓝失败，red96洋红（品红）失败。不执行C8或重试，不能宣称语义根因闭合。native SHA `90624fb55a75c16848bcf342fcb28c30ac5465c41865bf08de1ee6907d0e949d`，85项独立审查 SHA `d50ccd94f3c72926cc421107c61dc606dd455bea95308b6f93a7f6cf13342a32`。123项freeze SHA `f8513218cfe20e6e882bcccdf6228c0a7958e544a9b5dfdd76d21380b90f0e52`，second SHA `9a1a7e1e771be86a705f81cb1db12de4fbf5f8d95474ab37ce6e1c2828473d45`。API34健康，success7/running0/waiting0/preempt0，原控制器均退出。

67开始有界MLP逐层证伪，无新推理请求和源码改动：61原单红64选中norm逐层复制到真实paddedM，用checkpoint期望TP分片、原E256/选中8专家及未路由零填充，复算native W8A8/clamp/shared/FP32TPsum/HCwrite，逐层比较真实61post；最多78层、首个不相等即停，1800s/GPU峰值1GiB/CPU6GiB。该方法不代表全MLP实际加载权重已核验；若不一致，需再区分权重、算子或参考条件，不凭差异直接补另一数值围栏。

2026-10-25 13:23+08：67单红64全部78层MLP同输入写回逐位匹配，SHA `e5d8747fa7e084c1cb43d809a16545de2e7a588e1061064f48b653664d64e4e0`，不新增MLP补丁。68全部78层rank0 CPU稳定softmax范围检查无溢出，maxscore33.440833，CPU64参考与实际MLA相对L2最大0.00246876；SHA `a838b3143280785d33eddc637c815e0c5b10bd3429da9b1ba6a2a96877c035da`。初版参考错误假设V128，在计算前失败；实际checkpoint V256，v2只修正参考维度，旧25原程序本已按cfg正确取V，不改判旧通过。独立provider reader初次遗漏FGV启用环境，NoneType退出；v2匹配当前启用配置，无模型请求或GPU改动。

69使用实际61的rank0 Q/K、checkpoint已完整核验的KV_B/sink，原identity解量化/BF16 BMM/实际sparse provider/上投影，在全部78层逐位复现实际MLA输出；SHA `f9a4c1431ce262ab02e8e30c4e0a47a9554cd22013551b76dec754f3a1e7795f`。显式dynamicKV_B与weight-only K相对差异0.4668%–3.8167%，V0.4361%–1.1912%；最终显式W8A8attention与吸收输出差异0.2663%–1.8527%。这证明执行程序不等价，不自动证明哪条是语义gold或当前误判根因。

70为有界受控诊断，不是新增永久数值补丁：三模式stock/显式weight-only/显式dynamicW8A8，每模式原始7项一次，共21项，不做C8、不重试、不自动保留。后两模式使用同一FP32score/softmax/Vsum公式，仅KV_B投影方式不同；若两者均不同于stock，不能把全部效果归为激活量化。读取同一真实query、physical cache、indices/length及sink，不改位置、tokenizer、采样、KV存储或拓扑。只对arm绑定的串行请求生效；query<=128、可见keys<=512、每rank新增GPU<1GiB、产物<=8GiB，7200s总预算/startup1800/requests2700/analysis1500/reserve1200。CPU8项协议SHA `c551d58533f063704a443c79c3603efdf8b5ab5c35bc7bf3d207387d4ce58393`，真实PPU三例前两层12项与独立CPU64参考准入SHA `e76f1d125fe2f9c6681a002856866907cf91cbe233afc2461b90c35bad854bfc`。本地Python无Torch的初次CPU执行在import前退出，已改用目标容器CPU，不作为模型失败。

67–69的10项/18独立检查freeze `670da4c0808ca6bf356a00b1273cf18b0e28af9e406b90690a34dae3f21d6bfc`，second `a4ed3bb9140e2045013b284e865fb5f74ae3a37e46e579899a60741bf65e9116`。新70 prelude精确停止34PID869607/ticks561847162，日志696610bytes SHA `cf6925cfdb02fe12c3f240292da65ec5893c0312446083be67d903aebcf990db`；不写旧66生命周期。35 PID1116222/ticks562162227，launch epoch1792905778.6353319，原TP16/FULL_AND_PIECEWISE argv，基础66数学不变，仅增加临时绑定诊断回调。23项控制上下文manifest `dd7cb3a2398103c81fe7eda330cf93b6f7a6a5c4caf8df55d330ff1e864cae86`。当前唯一35启动中，须先验证各rank FX AST与66逐项相同再发送对照请求。性能/GPQA/正式gate继续暂停。


2026-10-25 14:08+08：70第一次stock-red96实际完成且回答红色，但热FULL Decode未执行Python回调，控制器以覆盖不足退出；未执行两个显式模式，不作语义收益结论。新71采用GPU selector/计数/动态query签名，真实PPU前两层×三模式×两次changed-input graph replay共12项通过（ec2fd1c18b074f347ca10d985797febca4e00b1988dbfaff41f55e5ae0bdd026）。70共67469文件含缓存冻结在新71并第二次SHA复核（baa693372ef9be106c9b1833bdc88703ae1ccec32810177b8b3136456b069ff2 / 31adbc3a09de6485b642b367c72e7144ad1a6c97073c06b5b657f3ca9698fb0f），原文件不改。旧35精确停止，新36启动已单次dispatch；未发71模型请求，性能保持暂停。原64图误判及其他原始用例整体仍未解决。


2026-10-25 14:18+08：71静态控制复查发现snapshot返回的kind与event位置参数同名，立即在任何动作/模型请求前精确取消本地控制器；未把它作为模型失败。旧36在72回执精确停止，71共49文件及最终日志冻结二次SHA通过（1fd663ba8543e6029750efbf92cdd6f9f3340fc0c730c578a1fbd71474dcddee / 062d2ba140baaf5e85aa2279e9ad17446f80762cbdf8e642fb1f4a3084bf48d4），0模型请求。72改为snapshot_kind，实际snapshot→event CPU回调8项通过（7f7619d555e2d4de5c52cea2a01ad95a80f963641f3c6a9f13ecb637a7f0747d）；固定attention/gather函数AST与71已通过12项实际GPU replay的代码一致。异步调度GPU执行步可等于返回completion数或多1，CPU预备步可再多1；预冻结记录，不把最后Decode快照冒充一定返回的token。新37单次启动dispatch，尚无72请求。性能仍暂停，不作根因闭合或自动保留。


2026-10-25 14:40+08：72同一原TP16/FULL实例37的stock原始七项已完成，各有16rank全78层GPU计数/模式/至少两次不同Decode输入签名。单红64仍答蓝色失败，双图答红色、蓝色、蓝色失败，重复四图及红96/蓝96/文本/视频本轮通过；未丢轮或改判旧66失败。所有GPU执行步等于各请求返回completion数+1，验证了预冻结的异步一步超前区分，0preempt。两个显式KV_B控制仍进行，独立CPU数值审查和根因结论尚未完成。


2026-10-25 15:20+08：72第14项weight-only视频在worker9的诊断峰值内存1GiB断言失败（不是OOM或视频语义失败），客户端超时、13项闭合、D模式0请求。SSH响应传输约245KB处截断，已只读恢复原生result（c5600dfbd32a4e404dd49c1cfb7111840de8eb3679a5fa6591da2a9df121096f），没有重发。37在新73精确停止，日志912557字节/0c13c39ed0aa2ba20fd8e1117efd9b9c04f90b3f9e0a74c45d8e91f23fc6aa6a；旧72 arm作为已中止意图保留，不改成完成。临时helper已撤除，clean66源码恢复，当前无活API。

73离线结果：13闭合请求15930检查，除CPU64一项外均符合原约束（babc7ebee81527e1049f6f238553cff8e476c9b57a67529928b3bfda336d9169）；384数值快照中weight-only重复图rank4第0层Prefill一个元素超原maxnorm0.0035，实为0.0040485831/relative0.0002163445/1 BF16 ULP。真实PPU以M1及原M105复算均逐位等于实际graph（482e8c42a7da8fbad69a4a433ed104a4ce86d303d14a6db39aef21b72c2c01d3），不归为额外graph bug，也不放宽旧限改判72。第一层初始Q/KV输入跨stock/W一致。

192份实际weight-only投影与checkpoint正确TP分片CPU复算无警报，最大relative L2 0.0001068754（74f8c701f4a614e3b6d27a14c764047668d1c49b84d61b2f6d3dca4c7c4ddc05）；该sanity不是全参数逐位加载证明，后者原61范围已固定。以真实token/三轴位置从checkpoint embedding重建native HC/RMS/动态INT8 Q/K/原生RoPE，原始三例×stock/W×全16×Prefill/最后实际FULL Decode共192组Q/K逐位一致（5c4a83c967c394ef03ac9d10e6d62937da4759618b0343cf7b7d802cce32e68e）；最后执行步可比返回token超前一位，不冒充最后返回token。未覆盖其余77层完整Decode，根因仍未闭合。

下一步仅离线有界控制修复准备：不增加1GiB资源预算；先测试query分块显式Prefill峰值和native相等，再检查现有opaque RMS/HC边界内的GPU记录方法以扩大全78层Decode输入/写回取证。新服务/新合同未准备或启动，旧72/71/70和更早冻结不重跑、重bind或改判。


2026-10-25 16:44+08：75新stock-only全78层Decode取证控制已冻结、14次GPU动态replay及真实prepare/错误回执/精确私有客户端退出协议通过；数学输出逐位不变，FX AST相同。新38 PID1640948/ticks563368043单次启动，原TP16/FULL_AND_PIECEWISE不变，仅临时opaque CUDA记录器，不改模型数学/权重/FG/FGV/vLLM。每rank银行原始13,176,032字节；预计941个实际加载张量完整值对照，expected SHA6317fc261a70c5f309ab5aa9436d1729b414b1726eb3ebc989ba96b77d3bd118。最初离线CPU2GiB上限因框架导入已3.06GB触发，原失败保留；新离线5GiB合同生成通过，peak3.49GB/GPU4.3MB，不改变72失败或1GiB额外设备限制。只原始三例各一次，不做C8/显式KV_B/性能或自动保留。待准入后采集，根因仍未闭合。


2026-10-25 17:05+08：75新38原始三例各一次完成：单红64红色、双图红蓝通过，四重复图仍答五项失败。原生SHA91a6483757cab9078de75d384d42f3b4bdce618fe34112b8d169438b3468bb57。三例均16rank×78层实际GPU计数/不同Decode输入签名，156HC/read/norm/write及head计数一致；每rank941所选实际加载张量完整值、派生W_UK_T/W_UV及正确TP分片全部相等，15,056个独立张量，不声称全MoE权重。CPU独立48,764项通过SHA1870879892ce48e2ebb154bd4682a84f177060b6f9faf51fde14a14e66da0f50，含位置、跨rank、gzipCRC/SHA。38已精确停止，log47e0f17edb8a3b6e4e6794b5474074d12230419f1a68338ecb326e93b545c821，cleanup2a0fb6940b822ca3a88d662b9cf3f61d323c58402b67c3461c6234f38d2e4383，观察器撤除、clean66恢复、容器未停。当前仅离线PPU0原生全78层扫描，2400s/CPU6GiB/GPU1GiB、首偏差即停；尚无新数学补丁或根因闭合。


2026-10-25 17:34+08：75原生逐层复算12,888项全相等，未发现覆盖范围内新graph偏差，SHA7c0bfe3950e77ae56c0001fd31385db26d734680881ad66c23f8941d8b34d165；覆盖原始三例最后实际FULL Decode的HC/norm/Q/K/RoPE/attention尾部、first2core，以及red64完整MLP。76再补双图及失败重复图全部78层MLP、三例HCHead/finalnorm共318项全相等，SHA1816264732a046048ed1e800b5c8b82a0b03197ea080f4b64abc8b3fdd0c2081，无新增模型请求或数学补丁。75共77834项（8828个同目录cubin→hgbin链接，含链接文本/目标SHA）冻结二次核验：f3b727c9c4437ad7403db807562f05ec348ef0ee8030774537ba6dcf08b2fcfb / a08367ddc3bb77c311551ccfa3ed578416fff08bcb4122673e93e9e26c2e29df；首版普通文件策略失败原样保留且未生成终态。76共713项在新77前序冻结并二次核验：5089fd1651b2cf293b1a64f709a4616475ed1115e05cfe72c4af3b28ee6260d8 / 2e77f2555bd8e564e8779882563a9b2cc451842e6dc6cb54042a7e663fc54883。原优化容器存储，不是独立备份。当前无API/PPU模型演员，准备77共享cache投影的量化契约控制与更深DecodeKV读取证明；尚未部署/请求。无root/semanticfix或全部Decode历史/全部core/全部expert加载通过声明，性能继续暂停。


2026-10-25 18:34+08：77 独立量化 ABI 与采集控制协议已通过，18 项控制资产冻结（manifest `997d483f3fb5b1698636689948322344f9f5ea4dadfd7bfb06bfde7b8e26df9d`）。唯一新诊断 service39 / PID1924631 / ticks564026406 已启动，尚在初始化；性能优化继续暂停。将按固定三模式各一次原始三例、实际31,376项注意力/HC/归一化/派生权重核对和78层实际GPU计数推进，结束自动精确停止并恢复clean66。不把离线TP1协议当真实TP16或语义修复证据。75/76及旧失败全部冻结保留。


78 纯 CPU 量化反解审计：1248 组（78层×16rank）直接 `INT8 * FP32 scale -> BF16` 的 W_UK_T/W_UV 共2496项 SHA，全部等于75中实际service38加载的派生值；首个差异为空，CPU峰值428146688B，19.50s，原生回执 SHA `6bebe576aafaa5837fba693a06e1d78c507faf6a50b166a85084f5431a4e81f6`。排除该实例的单位矩阵反解偏差，不能直接当作尚在运行的39加载证明；不使用PPU、不发送模型请求。参考ZIP也走身份矩阵反解/吸收路径，因此77显式动态INT8只是受控对照，不直接充当正确输出基准。性能继续暂停。


77/78 终态冻结完成：78317项（8914个指向同一私有目录内hgbin的JIT符号链接）、逻辑7231438628B，两次全量SHA核验通过；terminal `b72696f74fb28a63750939af2fdb28eab7804422b2c8085f56d138bc44b7f3fb`，independent `a2865d43f6965b75b703aad848f60b36aa622800e3e11501564962a04b5e0c92`。39已精确停止并恢复clean66，无活API。单红64原始失败再次输出蓝色（P54/D38），16rank各39个实际GPU步，1961/rank共31376项实际注意力/HC/归一化/派生权重全部匹配，cache末token与实际KC/KPE等检查31520项通过。原生partial审计scope误写144 banks，代码和request_rows仅证明16 banks；终态明确勘误，不覆盖原回执。整轮仍incomplete：已有7216660475B加剩余预留1426063360B比8GiB超52789243B，保护停止，其余8请求未执行。

有界79方案：新唯一目录和service40；数值compute/mark/prepare的AST与77逐项相同，纯共享KV模块SHA保持5b2364af…，只把全部stock三例均保留78层cache（每rank34MiB），W/D仍各2层（8MiB）。按77实测7.231GB加新2400MiB预留=9.748GB，冻结10GiB总界限，余989397212B；GPU增量2GiB、RSS增量1GiB、时间/原始请求/判定阈值不变。只做一轮，不追加warmup/放宽数值标准或自动重试；旧77不改判。尚未部署/启动79，性能优化继续暂停。


### 79 全层与量化执行边界证据冻结；80 候选验证中

79 的9次受控原始请求已闭环：stock 单红64和双图失败，非吸收的 weight-only 与实际 dynamic-W8A8 两条路径均使原始三例通过。当前实例新读取的31,376项状态值、144份bank及 Layer0 完整 prompt KV 跨rank/跨模式一致。8,064项同输入原生重放逐位一致；3,936项独立FP64检查未越过预声明的诊断舍入包络，未触发 sink 指数溢出。相同真实输入下，吸收路径与未使用的显式动态量化输出从第0层 post-V 边界开始不同，最大局部 relL2 约2.62%。这把剩余故障收敛到 MLA 吸收/量化执行及舍入边界，尚不能把动态A8和BF16舍入的影响独立分离，也不证明底层kernel错误；参考ZIP同样存在吸收路径。

79终态 `/mnt/nfs/users/jinghao/hy4/20261023-hy4-testing-ppu03-startup/kv-allcache-contract-79/terminal-evidence.json` SHA `0e5b9236e7867be800deca3fa44706673bed13ef0c71213a29c402a5b6883e1b`，77,866项/8,800符号链接/7,640,186,094逻辑字节；第二次全量校验 SHA `34947bf8f476c08adcfc463d27f1e869be307396442734f9befb21663bf1e89d`。服务40已精确停止且恢复clean66。这是原容器内冻结，不是独立备份。

80仅在私有Plugin模型边界恢复实际 `CompressedTensorsW8A8Int8` 的动态KV_B投影，保持原KV写入、物理稀疏索引、sink、gate、O-proj和输出契约；FP32稳定softmax/累加，按16条query分块限制临时内存。选择依据平台/结构/dtype/实际量化能力，不依赖模型路径、主机、请求或答案。不同序列及任意有效物理索引独立处理，不继承79仅供诊断的共享前缀/短上下文限制。vLLM、FG、FGV、权重和tokenizer未改。该实现是正确性候选，未声明性能收益或正式精度通过。

协议v1误将4096×1维度转置视作非连续布局，反例实际仍连续，因此检查失败；保留原脚本和输出，没有模型请求。修正夹具后v2通过，数值标准未变：5组M/K边界、27项独立CPU FP64输出检查、7次变更Q/cache/indices/lengths的graph replay、实际CT量化层和模型shim ABI/routing检查。GPU峰值573,139,456字节，CPU峰值3,362,971,648字节；协议结果SHA `9e6df9ec9a874279cff4ed59b6546ea7a961ad6c807fb5b0b256b3d0e730ae4a`。外层ABI mock只证明接口与隔离，不冒充TP16模型验证。

当前服务41（PID2478201/start_ticks565041267）已单次启动，argv与34/40逐项相等，parser仍hy_v4；launch SHA `c44776f52ecc83288a7379eecb0fc38eb22536ea545eb4790535f4404f8ca633`。临时观察器只读取实际加载值并添加GPU计数/签名，不更改输出。现有唯一控制器按7200秒总预算等待启动，再执行原始三例；失败精确停止并恢复私有源码。通过后仍需独立复核和移除观察器后的新服务原始7例/C8，不自动保留候选。性能优化、profiling、GPQA继续暂停。


### 80 真实模型否证并冻结；81仅离线比较

80通用逐query候选在真实41上原始三例分别为“黄色，黄色，黄色”（单红64失败）、“红色，蓝色，蓝色”（双图失败）、“红色，蓝色，红色，蓝色”（重复四图通过），54/66/105 prompt tokens未变。3次请求全部正常stop；全16rank×78层GPU计数/变化签名均通过，31,376项实际加载状态值仍匹配，32,672项独立证据检查通过。这是候选被真实模型否证，不是模型通过；不能用之前的standalone协议代替真实回归。

控制器已精确停止2478201/ticks565041267及其关联进程，移除候选和观察器，恢复clean66。当前无活API。拟定的clean42、原始7例和C8从未执行，禁止再对冻结80运行这些预备脚本。80原生结果SHA `15d70cf96f76ce33e7ce8d9b1237872dbe4472698489bde2e3abed9a692770ac`；独立证据SHA `6977f1693dba402c4b18630c590b7d252914ed34ce6ac56c0f3b81a5f4a5dbb9`；清理SHA `63cbb0a9d4bc9f77fb38e333cf0e88f46bbb390f823395c99c49268aadbdb667`。终态冻结78,570项/8,950符号链接/6,930,945,471逻辑字节，SHA `7b126b8ae129ee8df8cef9e9646b8c9af30aee5c9247f20bb1d948151b97bd99`，第二次全量校验SHA `2341a3d8360e9251d517785652436e2e93080f1834b5f8908796feb1f41fe76c`。原容器冻结不是独立备份。

81使用79已冻结且原始三例通过的动态路径真实Q/cache/projected-KV，离线比较512/2048行量化投影、共享数学/通用数学及CPU FP64，覆盖首2层、rank0/7和三例。禁止新模型请求或源安装，900秒/CPU6GiB/GPU2GiB。首版在报告阶段误比较GPU结果与CPU参考、未写首行；保留失败证据，v2只修正报告设备，数值计算/输入/预算不变。尚未得到81结论。性能、profiling、GPQA继续暂停。


### 81 offline closure and 82 actual Prefill localization

81: all24 actual M1 groups reproduced recorded projection/attention bitwise; all24 synthetic multiquery groups also had identical projection tiles and shared/generic attention. Synthetic Q is repeated actualM1, not actualPrefill Q. Freeze675 items/5518344B SHA7014074927f8a5039250fbe54661eb3e2f516fa0e0dbe143c9f7c09a292a4402; second full SHA88496abf19c9032813c2c4fe1e66e4d7e553b7b0ca76ec0bd479512e76e750e1. Original container only, not independent backup.

82: temporary same-input diagnostic, no candidate adoption. Exact originalred64 body three times: shared_dynamic -> generic_dynamic -> shared_dynamic revert. All78 actualPrefill differences plus first2 fullQ before/kernel/afterup, layout/cache/valid/indices/projectedKV and bothoutputs for16ranks. Both math paths execute everyGPUstep; mode chooses output; q.contiguous output is unused diagnostic. A revert separates routing effects from request history. Final exacthelper v3 protocol passed6 mode-changed graphreplays, actualprepare and export: GPU624380928B, CPU3198148608B, snapshot3835416B/rank, resultSHA4e6a2d5305eecc92f3e4d0fdd0b1def0e2257063d83c56947457cc8375932e46. v1's peak reset/reporter limitation preserved; v2 fixed peak; v3 only adds projectedKV retention.

Newroot /mnt/nfs/users/jinghao/hy4/20261023-hy4-testing-ppu03-startup/kv-prefill-82; new3600s/12GiB inclJIT and snapshotreserve based on actual80=6.93GB. Full old80+81 rehash79245 items, stageSHA22924d9ae07f0df9d424e4f6c0712301fe9c6a1712c2065f37c38d7003e8fe37. Unique controller2754901/ticks565407716; new42 API2754921/ticks565407785 initializing, no new request/result as last snapshot. Only temporary VL attachment/modules, clean66 attention and vLLM/FG/FGV/weights/tokenizer unchanged; original argv/hy_v4. Always exactstop/restore, no adoption or performance/GPQA. Never run unexecuted42 scripts in frozen80.


82 completed and frozen: 79,032 items, 7,079,580,930 bytes; terminal 065526b845fcc07d0449e035789b5d359d54b1b45f7e13441d46c80f10841429, independent c9418dd0463b91e1df8187803cc6269f7da5f93e33c4133008a34b9de8c117e1. API42 exited and clean66 restored. All three red64 shared/generic/shared outputs remain repeated red; actual Prefill all78/all16 paths and Q handoff exact. First cross-instance difference versus79 successfulD is L0 KC/KPE only image patch rows16/17/19/20, tokens/positions exact. No confirmed root cause/fix; performance paused. New83 controls frozen for actualvision weights, encoder merge and L0 input boundary diagnostics; not yet service started.

83 actual single dispatch: controller3029574/ticks565788757, API43 3029594/ticks565788821, 2026-10-25 23:27+08. Native clean66 attention unchanged; only temporary read-only vision/HC/RMS observers. CPU synthetic control/AST protocol389ab05143af66ad51906021d57c0954cf018cba3d02500ba04c4776392809b2 passed; not TP16 hardware proof. Corrected unexecuted cleanup control retained in control-v2; selected controller0fc551d2fd9907554ef2db89a6f255a04bd6104e427a9651bc2e6a2ccdaedb57, core18 assets27c8810c65aa96382b9684c68bcfdf6646c2f3bd812ee5f6176afb2e2d64ec3d. Startup1800s,total3600s,newartifact16GiB. Global lifecycle lease inherited across control children; exact stop/restore always. No fix retained.

2026-10-26: 83 terminated incomplete due newobserver missing graphcaptured HC/RMS snapshots at export; one originalred64 dispatched, no semantic response, no retry. 43 exactstop/clean66 restore verified. 83 actual31376 language values and7824 visioncheckpoint slices passed; visualLinear all160/rank unquantized, language390/rank CTW8A8dynamic. Firstreplicatedvision LNhash mismatch L1inputnorm, ranks1/2/4/12, sameinputs/weights; later14LN outputs affected but finalvisionreplicas same. Need quantify numeric vs signedzero, not assume semanticroot. Archive018ec34a2b0b2eba5261b470c1a84598a1163212e7c5bfb2ed960402a18a2d33 /69556items/6956518701B; secondfullSHA4f68b59864ab378330268ee6555454999c2c3b34b1a194a1f2ca3bf7b53cce01. Patchconv separateBF16bias matches currentred64 all24576elements; CPUfusedbias differs6472elements/max0.5/rel0.0028395, but not crossinstance cause established. 84 now onlyreal16PPU LayerNorm operator/nativeFP32/manual graphreplays with16 actualnorminputs, zeroAPI/modelrequests/sourceinstall; no new retainedfix.


### 2026-10-26 00:38+08：85 固定变体机制证据，86 单变量准备

85 的 16 PPU、16 组真实输入、8 路径各两次 graph replay 完成，所有进程退出。原生输出逐位对应各进程实际 autotuner 选择的 8/16 warp；14 组发生跨 rank 数值分叉。固定 FP32 4-warp 候选在全部 rank 一致且与钉定原 FP32 4-warp 相等。该结果确认 LayerNorm 变体造成局部数值分叉，尚未证明原始误判根因。实际视觉权重与 31,376 项语言张量的核验范围维持原记录，不扩称所有 MoE 权重已验证。

85 已冻结 3,551 项 / 231,892,734 bytes，terminal `94ef14ebed5f779b0bc870d4dca365c591ac075f8e33d3d1bc78903281e963c2`，独立第二次 SHA `bfeb840c27770aa5accc6987a951dbd98f55409018348c9f51268436201ae0c5`。原始三例仍未解决；当前无 API，无新候选保留，性能暂停。

86 准备同实例原路径三例→固定 FP32 三例→原路径回退三例；每例均清理前端与物理 encoder cache，并要求所有 rank 真实重编码和 80 次 norm 命中。仅诊断服务绑定 localhost 并启用 cache reset 路由。语言数学、量化、位置编码、原始请求字节不变。真实 GPU counter 协议先于服务；启动前审查已将 MQA KPE 的 M×1×64 形状显式转为快照布局，独立 v2 保存，v1 不用于模型。总预算 5400 秒、每例 600 秒、产物 24 GiB，不重试、不自动保留，结束精确停止 44 并恢复 clean66/vision55。


### 2026-10-26：86 单变量原始三例否证，87 补查剩余量化权重

86 同一真实TP16服务44，语言backbone全部16rank AST与clean66相同，九次请求字节固定，每次清除两级MM cache且16rank均重新编码、80次视觉norm命中。原路径单红64答蓝色，固定FP32答红色两项，回退再答蓝色，三组双图与重复四图均正确。全部九例GPU Decode计数及至少两次不同query replay证明通过；视觉分叉在固定路径完全消失，单红64仍失败，因此拒绝该候选作为完整修复，没有保留新源码。

31520项独立原生证据检查通过，当前31,376项语言attention/HC/norm/派生/head数值与预定checkpoint分片一致；新实例7,824项视觉参数分片亦直接与当前checkpoint相等。不是全部语言MoE参数已审计。实例44、controller均退出，精确回退完成。86冻结72,390项 / 8,397,930,663 bytes，terminal `5385141c3ddc91aaefd9433b7667970b613d8aa697cd0ed8892b9f00af46dee6`；独立第二次SHA `2ad6a64510ae4bc082fa323afb1cd0cf69d78784f9e90e978178b5382d2713d0`；独立原生复核 `93d2b4f2682857fcafa8a867d8ad7c7a5ccf4d7bc162486011a231fe3da5ba21`。证据在原优化容器，非独立备份。

下一步87先准备CPU checkpoint精确TP分片预期，补齐全部77层×256 routed experts及shared/dense/router数据和scale，不新加数学候选。每rank预计79,314项，共1,269,024项；仅精确shape/dtype/value SHA，无宽松容差。两CPU进程、各1线程/4GiB RSS、总1800秒/4GiB产物，零模型请求，不改权重或库。准备通过后再冻结独立新实例的只读实际权重采集控制；当前未启动新服务，性能和正式精度仍暂停。


### 2026-10-26：87 全MoE实际权重值与捕获操作数核验通过

87只读实例45完成真实TP16图初始化，16份language FX AST与clean66一致，未发送任何用户模型请求。全78层的dense/shared/router数据与scale，以及77层×256个routed experts的完整INT8数据和F32 channel scales，16rank共1,269,024项、763,207,925,760 bytes实际读取哈希，全部与独立CPU checkpoint TP分片相等。每层routed native FlagGemsW8A8Experts实际M1图捕获时的w1/w2/scale地址、形状、stride、dtype绑定到这些真实参数，共1,232组。该证明不等于每个expert都曾被路由执行，也不覆盖本轮未重跑的语义请求。

独立逐行复核SHA `b1810b06cbe6fdbd88429aba150bd6530fef70602c82d7c4e2bb38770df34608`，0失败/0缺项；同一实例readiness及zero request counters闭合，45与controller退出、观察器移除，clean66/vision55恢复。87冻结65,332项 / 7,334,611,748 bytes，terminal `2314709ca1eef6ea924dc0693707b15ff989cb2b3ec5cfcbf05a196067f301c4`，独立第二次SHA `4f1c0a4c1920e14f060169b498bd460faefc24adcf0174574e8fb34d317b294a`。原始单红64仍未修复，性能暂停，无保留新候选、无gate。下一步仅准备实际全层量化中间值取证，先验证graph安全与输出不变，再以原始单红64的一次有界请求定位首个差异；新修复出现后才重跑原始三例，不追加无变量的答案重试。


### 88：真实 graph MoE 数值采样准备

87 全量实际 MoE 权重核验已通过并冻结；88 合成原生 clamped 流水线 M54/M1 共8次 replay 与原生输出逐位相等。CPU 非零样本量化/裁剪/归并匹配，零输入仅 eps 的 BF16 表示产生微小 scale 差异，q仍全零；不据此认定语义根因。准备实例46，同一实例重新核验全部 MoE 和 attention/HC/norm/head，采集77层三时点及78层实际 Decode replay，只发原始单红64一次，预算3600秒，退出时精确停止并移除取证器。合同与15份资产冻结在外部 `moe-graph-numerics-88/live-assets/`；性能保持暂停，没有新候选或正式通过结论。

启动前将采样接口修正为 native `Experts.apply` 的 output 缓冲区（返回None）；v1未安装/未启动。v2原生完整apply在真实PPU的M54/M1、随机/零输入8次graph replay逐位保持输出，核验通过SHA768b8e4e989e60da96e2fe8091cacb46fa7c0ef72717e5be9835c522c90ac3b8。选定15资产manifest183b450eb5391ff8fded64cbc003aa4cf4240ec00612421885c1251b2478a794。下一动作仅单次启动46/采集/停止还原，非新候选部署。


### 88 控制失败冻结；89有界控制修正

88 start在读v1 manifest却核验v2资产时被硬断言阻止，0.532s，未安装、未启动46、0请求。控制器真实退出、锁释放、clean66源guard与PPU空闲已核验；1296项/11,217,508字节冻结SHAce2ed627193bff3dc0e6134110b80d6f90aab1843c969de967cfd37d952886d1。该失败不属于模型数值/权重失败。新89保留相同原生采样器，仅映射路径常量到唯一assets目录，并新增所有P/assets文件解析与SHA门禁，启动前执行。旧88不重发、不改回执；沿用3600秒一次诊断合同。


### 89 取证器捕获失败已隔离；90纯设备采样协议

89实例46在PIECEWISE捕获前后触发取证命中计数index_add_，实际FG实现索引检查equal调用.item，graph禁止CPU读值。779.377s后控制器已精确停止并移除观察器/还原clean66，0模型请求。独立验证SHA3031a923cc763dbe5ad558e4c087695d9f2c7a346aa0d667f22feea206e70323；34402项/6,459,756,530字节冻结SHA3446f2e115f60b6f66f35bf59219bcc5d656fccc7ee2f847d7743ef07fc29e8d。不是模型数值或量化失败。90仅先验证私有Triton slot计数和strided copy，显式全FG注册、E256/真实K6144/I128、M512/54/1、动态row/slot两随机加零输入18次replay，无模型启动或新请求；旧冻结不改。参考ZIP显示标准后归约路径合并shared+routed后allreduce，当前Plugin分开归约再合并；这只是待验证的舍入边界差异，未改代码或宣称语义根因。

90扩展原生协议通过：E256/K6144/I128，M512/54/1，非连续专家ID含255，动态row/slot，两组随机与零输入，18次graph replay与原生输出逐位相等。显存峰962,891,776字节，CPU峰3,084,595,200字节；SHAa498c6daee798d0e10025b0ee0983435b22929f8204ee9e0e2ba69ef388e5f72。新的47仅安装VL构造钩子与4个私有取证文件，模型数学不变；live资产引用/manifest与协议kernel字节必须先通过一致性门禁，再单次3600秒真实诊断。

90真实取证闭合：47全16rank graph AST等于clean66，当前完整1,269,024项MoE数据/scale全部匹配（SHA908865e8e318da3bee8221042931f9b97a6f8f6542a1d4af12cdd758bd3e0e47），1232个native M1地址绑定及31,376项attention/HC/norm/head在请求前验证。原始单红64仅一次，仍答蓝色，P54/D36，40.316s，finish stop；请求结果SHA0fe9e1d95cc12c790d3f06b56486e804a71285d6f6fb17ca3a13f5b044b7a145。全部77×16×3流水线与78层GPU Decode计数/不同query签名有效，16份原生快照导出齐全。47已精确停止、4个取证模块移除、VL恢复clean66，cleanupSHA c4e24e77a7a52a22737045266e32c9d9275aacaa60881bbe66a1e1d36798d93a；总1095.781s，控制结果SHA c05b4173ce159f9ae19856b0d5e13386b4a2e578c040cc2367ddf942a32f9f91。CPU分析合同和5资产manifest53d4043ead3a0858b99fb902575f16a5c88d7ffe3bc4064a2080867a194a10e9在分析前冻结，不改旧18限值，不追加模型请求。


### 90 独立复核、冻结与review-90

独立全量复核f4f1d3eabacd5546e4bd74fca1f54900d14cfa0842cce9e2aa0b95a6916dbf55：1,269,024项MoE+31,376项attention/HC/norm/head、1232个native地址绑定、3696组流水线/路由、7392组GEMM及92544所选分片全部通过；**GEMM7392组逐位相同**。精确差异1984条集中scale/量化取整，首个INT8差异是L1/Prefill/rank6的quant1一项1LSB（1/1024），仍在旧18准入限内，不能即宣称根因。实际每层36次Decode/37次CPUprepare/slot命中1,1,35；首次独立脚本错误假定35而失败，原脚本保留，v2改为原冻结的GPU=last=CPUprepare−1且usage±1，不重跑或放宽阈值。82,686项/7,767,424,241字节冻结SHAef2b2240794a5599b6ef1944ca3bbfee3244f3b77c1fe9e3844608d9d59be3dd。47/控制器/2CPU子进程均退出，PPU空闲，clean66恢复，无API；冻结在原容器不是独立备份。

review-90仅用于正确性排查：先91只读追踪用户ZIP真实CUDA MoE量化调用方、RN公式与实际首个差异，CPU180秒，不先假定scaled_int8_quant就是MoE路径；其次审查尚未覆盖的attention/dense/shared线性与norm边界；合并归约/RMS/RoPE差异仅作为更低优先级待证变量。性能、profiling、正式精度/验收继续暂停，没有新保留候选。


### 91 参考MoE量化契约定位；92算子证伪准备

91 CPU源码及真实操作数核对完成，SHA1633733d58cfd1bf627ce7b8c1a64c23f29293c3718f61853e1d7d1e973000da，0新模型请求。用户ZIP MoE调用实际per_token_quant_int8：FP32 max/乘127÷absmax、libdevice.round半数远离零；当前backend按scale相除且torch.round半数取偶。L1/rank6/Prefill/quant1真实−63.5邻域的native−63，RN分析−64。该契约差异尚不是语义根因证明。

92先做单PPU算子协议：不安装、不启动服务、不发请求。全FG注册下以90全部16rank/77层/三时点量化输入复放native，验证与实际快照逐位相同；比较参考普通除法及精确RN除法和half-away；真实shape与tail/zero/halftie、27次动态quant图及E256完整expert ABI图验证。600秒/2GiB GPU/6GiB CPU/1GiB产物，失败不静默重试或放宽，性能持续暂停。只有协议/参考契约明确后才审查单变量模型验证。


92v2完整算子协议passed，SHAf66566329f70298db092990c5b008525aa1e282e681486a9c3ebbe3ad5ecc785，26,492,928个实际输入native复放逐位相同；RN参考q/scale与CPU全部逐位相同，相对native有18,693个q变化，首个在L1 quant0取整。27次quant graph+9次完整expert graph通过，97.659s/GPU955,554,816B/CPU3,270,832,128B。首版只因零行普通slash scale不等RN而断言失败，保留原始失败；v2显式选RN，逐位标准不变。

93同实例GPU选择器协议18次E256/M512/54/1 replay通过，SHA8d1be9b4d45722ac3b9a55c52471ab3f0c00c7525e4607d9c76b087de5921db6；mode0输出逐位保持native，mode1图与候选eager逐位相同。准备新48诊断service，以原始三例各一次native→参考→native，prefixOFF，保留MM缓存以固定视觉输入，逐rank/同case实际merged SHA必须完全相同。当前1,269,024权重全值、31,376项selected、全78GPU decode和77层quant banks在新实例重新取证。5400秒/每例600秒/32GiB产物，失败精确停止恢复clean66，不自动保留候选。参考为用户ZIP算法的IEEE语义，不冒充CUDA硬件逐位证明。仅私有Plugin诊断hook和helper，无FG/FGV/vLLM/权重变更，性能暂停。


93真实TP16全graph准入、实际1,269,024项MoE权重/scales通过，九次原始请求与同case/逐rank merged SHA恒定门禁全部闭合。native与revert逐例同答：单红64蓝色三项、双图红蓝蓝、重复四色变六项；参考量化答品红/蓝蓝/红蓝红蓝，仅重复四图严格通过。没有把品红改判红色，没有重试答案或保留修复。48与控制器退出、六个诊断模块撤除、clean66恢复，cleanupSHAf90c980817393d9026defb81f95e75a584e46bb6d7e191541dc51f0c3b1e73a9；总1331.108秒，请求/导出266.855秒，9成功0抢占。CPU独立复核进行中，固定重算每层quant和新实际权重/graph。源层差异对输出有影响，但不等于剩余颜色问题根因已解决；性能保持暂停。


93独立复核SHAf94425ece0df6a446ae79fd9b43a0fba46c3c939e19d594dd898c71c65772167通过，66528个quant帧、11088次跨用例绑定、全部当前权重/graph/merged一致；原生与回退代表rank0/15全77层Prefill逐位相同。单红64首个所采MoE分歧在rank0/L1/quant1：x−.08935546875、amax.1787109375，缩放−63.5，原−63/参考−64；重复四图L1quant0有423项半数取整不同。扫描SHAa1647b8485719dfe2855610c1e41af56560e1514dad6b9ac11ddd4169f1b1641。91–93共91054项/12078886932字节冻结SHAb97ddf12be74988581dca623588a12f0008620ab2d77c01e1f4d9248c24e8fd6，第二次全SHA/链接通过；无API，未保留候选。

94零模型请求离线actualFLW8A8审计完成SHA c2fc75c2cf50485c60d333bbaf49dca1dc13cd40234d94a74888be32b1f57bd7，default.flagos实际命中opaqueFGVscaled_int8_quant；90个条件actual-q整数GEMM逐位匹配，30份权重切片与93实际加载值相同。26492928个真实派生操作数与独立FP32 RN-even量化参考有4883个INT8差异，half-tie/zero探针通过，尚不称CUDA硬件gold或语义根因。部分attention输入仅shape兼容/派生，不冒充实际attention输入。99.351秒，GPU272695296B/CPU3254145024B，源码未改。下一步先用公开CustomOpDef.register_kernel在临时进程验证GPU模式切换、原模式逐位保持及RN候选CPU相等，再决定是否进入单变量模型控制；性能继续暂停。


95算子协议v2通过SHA50ddaf96f8f7dcd0213dd3aaee76dda6ebf79932af48a0739ed41e9fc5ed414c：在现有Plugin custom-op上用公开register_kernel选择CUDA实现，schema/FX目标不变，原模式逐位保持、RN-even候选26492928真实输入q/scale CPU逐位相等，72次动态graph/原生method验证、1248份KV_B权重分片两模式都等直接dequant。GPU FIFO ARM0捕获→ARM1热replay验证，56,672,256字节采样器无host scalar。原v1只暂存从未执行。配置实测Q-LoRA=2048、dense TP K=1152，另24次这些真实K的method graph通过SHA3a8ec0df096d6c03c9e69fc89e061f979beb05a29a011d390334ea701dc0263e；没有把旧假定1536当实测。视觉线性矩阵BF16且ignore显式排除，新增启动实例还需实际dtype/quant-method证明。

review-95：新有界诊断固定MoE参考公式作背景，各角色只切换线性原量化/RN-even/原量化，原始三例各一次共9请求，不称原始未改模型baseline。增加热GPU FIFO保存每次实际线性量化输入/q/scale，与全77层MoE、78层Decode计数及当前全部权重独立闭环；merged视觉输入逐rank同例必须保持相同。5400秒/32GiB/每请求600秒，结束停止49并恢复clean66，不自动保留。暂时仅本地准备/冻结，未stage或启动新服务，性能继续暂停。


2026-10-26 06:04+08：95已单次派发。服务49 PID288001/start_ticks568167832，控制器287981/start_ticks568167752；当前初始化，未发送模型请求。live manifest SHA50a9a3827a4188f43d0fee8e33a06f6b9f12974c23bea5bbd7a45ff33779269d。固定MoE参考量化、仅切换线性原/RN/原；启动后必须通过当前全权重及真实graph审查。结束自动精确停止、移除诊断并恢复clean66，不自动保留候选。性能继续暂停。

2026-10-26 06:25+08 95中途只读：实际graph已就绪，完整当前MoE参数/scale1,269,024项（763,207,925,760B）核验通过，ready SHA422bb2d663aa810b0924780ee0cd12de2e615204836653eaa9d7ab8538b32fa1，weight audit SHA78ecae00efc91f7573c0987d321984065f487cecc1473cbbdcff33f9a2bbacfb。原始三例前两组已闭合：固定MoE参考时，单红64在线性原路径答黄色三项、RN答红色；双图两组均红蓝蓝失败，重复四图两组均红蓝红蓝通过。实际首例GPU线性计数Prefill/首Decode/末Decode均468，78层Decode均51次，计数来自GPU非Python重入。回退第三组和CPU独立数值复核尚待完成，不提前宣称完整修复或保留。

2026-10-26 06:43+08：95 independent-v2失败保留。新只读CPU检查发现保存的Linear scale误差可到0.386%；随后有界PPU原生重放证明实际返回FP32 scale与CPU RN近似/逐位一致，保存scale却是其BF16取整。根因为LinearBanks未显式dtype，在model构造默认BF16上下文分配了BF16采样缓冲，非模型实际scale错误；记录中0.386%不能作为量化器错误证据。原PPU重放结果SHA5d6f5b73808659d7ef2947f2332b42ee6e014c39f0ba9b5cb63052af434def8d，无新模型请求、库源码不变。partial-v3只核验未受影响证据，将FP32 scale明确标invalid，不放宽v2为通过。96本地准备只修采集scale/签名显式FP32并加构造/采样/导出/就绪检查，先在BF16默认dtype下做graph预检，再按同合同新实例；数学文件与95逐字节相同，不自动保留。

2026-10-26 06:58+08：95全部101,539项/13,544,531,311B按不完整证据冻结，terminal SHA2c5ba833e6ddc756fa2237a68ceb9516fde5df9879dfa20fc282bdaabd2bb705；第二次全部SHA/符号链接/clean66/PPU空闲核验通过。partial-v3 SHA33d1b12efe0f635431e19444e432eaa8a2903dd8a2abca28ee9cc5b47679481f，实际权重1,269,024+31,376、66,528 MoE量化帧和202,176线性整数帧等未受影响证据已独立审核，FP32线性scale明确invalid，原v2失败保留。首次freezer因入口缺少预期SHA参数，在创建terminal前退出，0模型/源码变更；新v2显式固定SHA后仅成功冻结一次，原入口失败也归档。96新目录仅已启动观察器算子预检，量化数学与95字节一致；在BF16默认dtype下验证显式F32和首层三调用完整prompt/唯一GPU ticket，尚未新模型服务或请求。

2026-10-26 07:03+08：96预检已通过，result SHA6b8d91b10f1821a1c9d737478f2c30860611c2b42ca70328b5c9dc0e574082b6：BF16默认下180次改变输入graph重放，实际条件GEMM与CPU逐位相等，FP32 scale和完整首层三调用输入/整数/scale保存逐位一致，GPU峰值345,800,704B、CPU3,136,634,880B、87.794s、0模型请求。21资产manifest SHA4778af12879809f89733a4abd1ab0402ffa48f412894aacd628eb4faf0dcb25a已逐项stage核验。新50单次启动PID633683/start_ticks568515453，控制器633663/start_ticks568515373；量化数学与95逐字节相同，观察器scale/sigs显式FP32并加首层全prompt（额外7,079,424B）唯一ticket取证。当前初始化，未发新请求，不重复派发；固定9请求和5400s合同不追加、不自动保留。

2026-10-26 07:36+08: 96 frozen98706items/7271308795B terminal9162c689bcb8b21497f4dd54846202191fe268ff59a537527c9f8a3d1acd1da1, independent failure cbbb8d28f839d51d7a7bf2d999b20ac184749983c9ddfff078ae807c59d6a172. Second allSHA/source/PPUidle verification in new97/prior96-independent.json passed; old96 unchanged. 0 inference/intent/response, currentMoE1269024/M1bindings1232/all16FXpassed; attention audit not triggered. 97 only repairs nested JSON/control admission. Seven math/GPU observer files byte-identical96.22assets manifest a64e515cdeb4fd60b726cae2f3ef45d04f6209a49ff0e648068e47b0847f810a; preflight27d3f024a6f24f3fc1ba3067e466d087a33393c4f2013f814daa68f5eb2453c1 reproduces96 failure and admits97 using explicit control fixtures, zeroGPU/model, not live/accuracy proof. Unique51/965177/ticks568719280 and controller965157/ticks568719213 initializing. A new failure freezes97 and stops further model relaunches pending bounded static diagnosis.

2026-10-26 08:04+08:97 completed9 original/RN/original under fixedMoEreference. RN original3 all strict passed: red64 red, pair red/blue, dupe red/blue/red/blue. Original and revert repeat exactly: red64 yellow2 and pair red/blue/blue fail; dupe4 passes. Current real1269024MoE values/checks passed, real16graph AST equal; sourceactual FP32bank and fullLayer0prefix export passed, firstcase468calls/slot/all78Decode73. Service51/controller exited and clean66 restored, cleanup3724b751431342bb2692eadaa051cfc23641501e8de24b964d559916b3766492. Independent CPU q/FP32scales/fullprefix/weight/request proof started. No candidate adoption, fresh clean validation required after proof. Performance remains paused.


2026-10-26 08:16+08：97 独立 CPU 复核 passed，SHA `9cf78629703d3d8cc50903e85a52d4aaf43ebdfcadff1ebe084b8d00ab31bc4d`。实际 MoE 1,269,024 项、attention/HC/norm/head 31,376 项、线性量化 202,176 帧及 Layer0 全真实 prompt 432 帧通过。首层相同输入在旧量化的 FP32 scale 和部分 INT8 发生差异；参考路径全项 CPU 位一致，原始三例通过、回退复现红64/双图误判。冻结命令 `R/commands/freeze97_once.py` SHA `726cb9d084dc7851bee3874e996a8326d5e505b8d07530cc4a8af96b12b3ae91`，预算900秒，只归档97并二次全SHA核验；无模型请求/源码修改。clean98仅本地准备，完整原7/C8尚待新服务验证，未保留。性能仍暂停。

97归档v1在写终态前因清单文件名 stage97_live.py 不存在停止，未改源码/发请求；实际为 stage97_preflight_once.py。保留原命令和失败输出，新独立归档命令 R/commands/freeze97_archive_v2.py SHA fd004bb76f63b9ee10f74f95cb79ba46aa8c53049dbbffeb573250f9af1b21bf，900秒，仅核验既存本地控制副本不覆盖，再生成唯一97终态及第二次SHA证明。

97终态只读恢复确认：terminal SHA abbf42014845e9efde7a51e94948ecc4287718f29990cbadb8c4b180b82a937a，105970项/14,005,860,540逻辑字节，二次SHA passed，归档器退出/锁释放，未重发。原优化容器内冻结，并非独立备份。98首个证伪为独立算子安装协议：同97数学四文件、固定mode1无GPU采样bank，modelshim在thead且INT8模型下通过现有customop注册；其他平台路由仅mock，float32原函数fallback/empty/noncontiguous/重复注册/变更输入graph逐位CPU验证。命令 R/commands/stage_operator98_once.py SHA 5ed06cd9aab2ed7184ce793cc373a103c1fd7bd34edd64793ae0ea7c6b9d2688；600秒、GPU2GiB/CPU6GiB，0模型请求，失败不继续模型启动。私有固定revision实验修复，不宣称PRready/其他平台硬件通过。

2026-10-26 09:25+08 clean98：安装/guard/幂等/fallback及36次改变输入graph逐位协议passed，SHA466b98468eb3455bf19bd367a12c6a60520f535a6f7706a459af25bd3cc53ec2，GPU270115840B/CPU3117940736B/108.469秒，0模型请求。20项live assets冻结manifest fa919557baa2cdb705abc9d5a093e4ba8aa93e2e151bb088ebb5712923757747，contract dcebfe73210cb797bac6f1d237395ba6dc46aae6835f4532d8cef4231a4027ec。stage R/commands/stage_live98_once.py SHA7df6ffa2acbe7354c8cc03642415e9b43f95b3d039a138160ed3af16b49221e4；single dispatch R/commands/dispatch98_once.py SHA1f83c0ae8caa6cd0e0aaf958f5a1bffa9492914dbd25c1c9eb01a7c2d0bf0462。新52总7200s/startup1800/audit900/request2400/each600/CPU600/cleanup240，root32GiB+reserve4GiB，worker额外CPU2GiB。先原7各一次，全部通过才固定C8（原7+重复图1例，共15请求），0preempt；16rank真实graph/实际权重核验与独立原生语义复核后才新建retained回执。GPU张量采样完全移除；仅CPU权重审计与graph replay元数据，审计/15例后全部detach。失败精确停止52恢复clean66，不重试/不追加样本。私有修复、未测非目标平台硬件，不是正式精度gate。性能继续暂停。

98启动期间仅CPU读取已冻结97 rank0三份全首层prompt张量，补充首个INT8差异点（不只记录首个scale ULP），新产物写98/first-Layer0-point，不改冻结97。命令 R/commands/first_point98_cpu.py SHA f085fc953967e36a9e469421542e35c6d878e2119d9909fea21cace89928efbd，180秒/CPU2GiB/1线程/0GPU/0模型请求。

2026-10-26 09:25+08 首层INT8补充：仅CPU读取冻结97 rank0首3 full-prefix中的第一个6144投影。原红64真实54行共39个INT8值及5个FP32 scale不同；最早INT8为prompt row4/token59785/column3068，x=-0.296875，amax=0.59375，参考rounded-FP32 inverse=213.8947296142578，乘积=-63.499996185302734，参考q=-63、原q=-64，此点scale相同0.004675196949392557。原/回退该点完全相同；参考全部真实行q与FP32 scale零差。三份冻结输入13.960秒/CPU513724416B，0GPU/0请求。该点支持算术变换与取整边界机制；不把一个点孤立解释为所有语义根因，清洁新98原7/C8尚待验证。

2026-10-26 09:42+08 新clean98未通过：全16rank graph AST与实际MoE 1269024项准入passed，原7各一次中红96/蓝96/重复4图/双图/42/视频通过，单红64答紫色失败。没有C8、没有retained；52与协调器均退出，cleanup SHA b858e1bb40180686c74a6cc095c6801381b13acc278ed6254c3281cb897865a6，恢复clean66。97参考量化使同实例3例通过不能替代无GPU采样的新实例结果，故量化不是充分修复，根因未闭合。新CPU独立失败复核 R/commands/independent_failure98.py SHA86e5db9f034b838ac7c086b1de89b07b2da72eda1af02976d61b589fbe49c33a，600s/2GiB/0GPU/0请求，完整权重/原7/全rank真实replay证据与失败语义分开复验，然后冻结98。暂停进一步模型启动，先做有界静态/未采样算子图比较，性能仍暂停。

98独立失败证据复核passed（非语义通过）：SHA489f43d80c5da82279ea53e9c79e8286c48f6bc9160bdd3099e6adaa68380e64，完整1269024+31376实际值、全16rank真实graph两次以上replay和原7请求/响应核验一致，唯一失败red64，C8未执行；27.040秒/CPU223375360B、0GPU/0请求。新唯一freeze98命令 R/commands/freeze98_once.py SHA e6cc861a32a2b5db8d8ec2df1304cb0da0700dc52567670c98ef92c8598b0c39，900秒，先确认52/协调器退出和clean66恢复，保存39份本地控制文件和实际日志固定字节前缀；不改旧97、不重跑模型。

98只读恢复确认终态 terminal-evidence.json SHA38d297652422ce123d323a6722bc3450b6edcfb8ccfeb9171055b52a423d39bc，80832项/7212962217B。准备第二次全项SHA独立复核 commands/verify98_terminal_independent.py SHA8b60e805d56cf5ac956d0a2344167514e34cbb1e652084d32119c741be080ec8；600秒、0GPU/0请求，只新增复核回执，不重新冻结。

98二次独立80832项及服务日志前缀SHA全部passed，回执58bf852419250c0a03197fb29e46f57876984dd22588b30eb328452e861bbfea，31.525秒；源码clean66、服务/控制器退出、PPU空闲、锁可获取。

review-99：只运行无采样算子图，零模型请求。使用冻结97单红64真实rank0/15首层三投影输入及与98实际加载值SHA相等的checkpoint权重，M1/M54、原/RN、3次换输入，共72 replay；只保留最终GEMM输出，量化中间结果不保留，检查CPU INT32→F32两次scale→BF16逐位一致。900秒/GPU2GiB/CPU6GiB，失败即停止，不改源。命令 commands/operator99_no_observer.py SHAae8661ae662f572bf7f66d2a71aefaf37199f0e216f5322d63c5ac2063e3fe7c；这不能替代TP16原始三例回归。

### 2026-10-26 — 99 无采样 quant→GEMM graph 完成

72 次真实输入 changed-input replay 与独立 CPU INT32/scales/BF16 全部逐位一致；六组 checkpoint 权重/scale 与98实际加载值一致。无模型请求、无 GPU 采样、无源码安装，不能据此宣布 red64 修复。result SHA `484b2840f3f3f4e431208ca2ee8cb6be1d4b05d1e1cc2b8992e094c5990bc24f`。
单次归档命令 `R/commands/freeze99_once.py` SHA `01133de41bcc04d15470c0542226450d998e3e1173ab39b674a3addc48e35c9c`，仅新99证据和源码guard，无旧98改写。

### 2026-10-26 — review100：固定视觉归一化 + 已核验参考量化

99 归档 terminal SHA `2d2c4d02c998525099734d4b1fe437b11c37d2b99bdfe4b73a611897899f7451`，477项/4,548,587 B；新100 stage再次逐项只读核验。98完整失败及99通过均保留。

本轮为 correctness `minimal-regression`，性能优化继续暂停。假设：98仅量化修复不足，85已证明的视觉LN执行配置数值差异可能与语言量化边界共同影响小图。86视觉LN单独修复曾失败，97同实例量化对照通过而98干净实例失败；因此不把两者任何一个孤立称为根因。

只在98同一参考linear/MoE quantization上加入85逐位稳定的固定FP32/4warp视觉LN。模型构造边界仅把视觉塔的80个N1536 LayerNorm替换为模型内子类，参数对象/加载键不变；能力为thead/BF16/device/N1536，其他输入继承原LayerNorm，其他模型及平台不改。helper/kernel逐字引用85，language forward AST不变，量化五文件逐字等于98。实验private补丁，非PR就绪，非CUDA参考。视觉encoder仍现有非编译路径；语言保留真实FULL_AND_PIECEWISE。

新根 `R/quant-vision-clean-100`、service53。首轮按98原始7例原顺序和字节；仅全部通过后固定C8。TP16全1269024 MoE数值及31376 attention/norm/derived/head、77层native M1权重绑定逐项核验，all16 graph AST等66且至少2真实replay。新增CPU计数证明all80视觉LN实际命中，GPU采样关闭；通过后撤销CPU计数/audit，不改请求/prompt/阈值。

总预算7200s（启动1800、实际权重audit900、请求总2400/单600、独立600、清理240）；产物32GiB/预留4GiB，MemAvailable128GiB/disk200GiB。失败不重试，精确停53并恢复clean66。未知连接仅只读恢复。即使本轮通过也只记录该组合原7+C8通过，根因仍须机制和同实例反向对照闭合。

执行前冻结：22资产 manifest `99c8227f85a9d2820d554451e1e7a874029008faa817c2c9f87d908a6b42752d`；contract `f10d521a04d052a695614f4873e27b6030b1bcd35c449361f6d5a86a11c3520c`；`R/commands/stage100_once.py` SHA `2e88aa9916787acbbc872ec4d113287a1a100e23d51acb0da04f6c531c92f4fb`；`R/commands/launch100_once.py` SHA `30f4cf49c3152c1cc6d5cdd9963177fae59a73f812f0595997658fcd69122318`。仅PPU-03精确CID/privatePlugin，旧trial冻结内容、权重/tokenizer/两库/vLLM不改。全局lease互斥，stage不请求/不启动，launch单次调用冻结controller。

100 stage passed（receipt `acfe840a6a2a4ff947167781535817e4c4e78c189c7a4ee1a83ceb62fbcded4a`），并独立复验99全部477项；控制器已单次dispatch，PID关联1602584/ticks569679585/epoch1792980952.214925，所有后续监控只读，不重复launch。

### 100 初步终态：组合候选失败并恢复

真实TP16权重1269024项passed、all16语言graph AST相等；原7仅蓝96/text42/video通过，red96→蓝、dupe→六色、pair→蓝蓝、red64→黄，未发C8。控制器及API53已退出，cleanup SHA `0eca2bcb4f4cb0b389bd47d5fe52627a7e7a3c22c0ac5404298cb3451476dc39`，elapsed1125.108s。不保留组合，不据数值稳定性推定语义修复。
终态新命令 `R/commands/assess100_terminal.py` SHA `30376c139a71520239bdcd45fe1ee6866e4b46378a424d48bffd8dee17cae5bb`：只读证据核验及新100归档，不重发模型请求/生命周期。
终态新命令 `R/commands/freeze100_once.py` SHA `d7105b8484e95cdc09a4486b5ea66de3320c3027e7a837d31a833eb5fcd7114e`：只读证据核验及新100归档，不重发模型请求/生命周期。


100 第二次独立逐文件校验执行前记录：`commands/verify100_terminal.py` SHA `7904fdbbaecbeda39f55e2fbf7ccbc96890b121617ab08ff0f14d79a8ca60982`，绑定终态 `662cfc8728c7a750d7205f6d4a80a07b7c06eca64b0ae3e84830bc1a4f08c054`。仅读取78335项、恢复源码和进程身份；新写独立回执，不再freeze，不发模型请求。

### 100 独立复核及证据缺口复盘

100 assessment SHA `4a8a00aceca30ae2279bd03252cd102ff8d87216bc046a5192c03b273fa710b6`：实际1269024 MoE及31376其他选中值、全16rank graph/80视觉LN命中与原7失败证据一致。唯一terminal SHA `662cfc8728c7a750d7205f6d4a80a07b7c06eca64b0ae3e84830bc1a4f08c054`，78335项/7235242162逻辑字节；二次独立回执 `c845b641fd7e8bca7800d4f670e681d885878f71dac608a6c24230df056dfab2`，全SHA/8625符号链接/clean66/actor退出通过。无C8、无retained，组合假设被原始回归否证。

只读重审79源代码与原始结果确认：8064次原生比较逐位通过；3936项FP64检查中原始三例各78层×16rank、六个替代路径只各2层×16rank。范围严格限每请求最后实际执行M1步；不覆盖所有生成token的完整数值历史，也不提供正确语义oracle。CPU64保守舍入包络通过不是整图逐位相等。下一步先审参考ZIP与实际加载映射、固定token逐层证据，避免重复已覆盖的末步算子复算或再组合未经因果证明的数值变体。无新模型请求，性能继续暂停。


review101：参考ZIP MoERunner在未提前归约的TP路径把shared+routed BF16相加后归约；当前Plugin分支各自归约到BF16再合并。以冻结75原始三例最后实际FULL Decode首个稀疏L1的输入重建两种归约，要求原路径完整delta/HCpost逐位复现后才报告差异。只做离线证伪，0模型请求、无源码安装；600秒/PPU0峰1GiB/CPU6GiB/2线程/产物含JIT最多8GiB，持有lifecycle锁并检查clean66/PPU空闲。不冒充CUDA硬件gold、Prefill全历史或新的实际权重审计。命令 `R/commands/probe_reduction101.py` SHA `15efd61648a8677b32a374a18b809046ad77fa83c8cec5d2bdf33059c591b930`。

2026-10-26 user-directed102: check FlagGems upsample_bilinear2d accuracy. Actual current compute_pos_embeds + checkpoint position weights + Worker-equivalent registration; all16devices sequential4x4/6x6, rank0 extra4x8/16x16/32x16, FP32/BF16 weight representations, CPU declared-scale bilinear reference. FP32 atol/rtol2e-5 inherited03, finalBF16 exact differences separately reported. Python call tracing records real FlagGems filename/stride; old noncontiguous negativecontrol preserved. No live model/source install/weight edit/answer retry; not liveTP16 semantic validation.600s/GPU1GiB each/CPU6GiB2threads/lifecycle lock/sourceguard/idle. R/commands/probe_bilinear102.py SHA0820cb636782beaa709138cee9322ed84a6addb2707c35b534d79b92d749d8f1. Local py_compile cache permission failed; AST parsed. Prerecord shell attempt failed due nonUTF8 stdin; dispatch was single-issued before this immediate ASCII record repair. No duplicate dispatch.

101 offline completed: original3 last-real-M1/L1 separate reductions exactly reproduced delta/HCpost; join-before-TP differs relL2~0.29-0.31%. This is arithmetic evidence, not a semanticroot/fix. resultSHAc30348937fbb980d41371755a2154ef4c662130629864205920af2f5e0005a2b,93.438s,zero requests. User102priority supersedes MoE candidate preparation; no candidate deployment.

2026-10-26 13:30+08 user-directed bilinear review102: source confirms generic FlagGems kernel assumes contiguous NCHW offsets and takes no strides; current Plugin compute_pos_embeds retains explicit contiguous(). Current vision SHA64e8f38047cad3eae1fc4347fff9c97bf005fa57d76d8157163da5328b34918d; operator SHA62a02c203a3e54a09f6479ca8526168bf1529821284cd1b42bc6cbdf3c980a12. Re-read old03 result SHA087cddb542c5f46e4af57cdf8f764a8926e59726ab01d35e515b3baab65b6e98: actual4x4 noncontiguous relativeL2=1.446658/maxabs10.498075, contiguous relativeL2=4.910775e-8/maxabs9.536743e-7; all5 oldgrids maxabs<=1.90735e-6. Old04->05 same-red-smoke recovery is confirmed history, not proof remaining64failure is fixed.
102 stopped at device-idle assertion BEFORE torch import or any operator/model request. Readonly host cgroup+PIDnamespace mapped all16 busyworkers to separate container hy4, not this private container. No actor stopped, no shared changes, no retry/relaxed resource guard. Local evidence /tmp/hy4-diagnosis-recovery-20261026/{bilinear-sources102,occupancy102,owner102}.json and probe_bilinear102.py.stream.output.txt; remote exclusive command retained, empty bilinear-current-102 directory retained. Current independent retest is incomplete; old03 is not re-labelled as fresh102. Performance remains paused.
