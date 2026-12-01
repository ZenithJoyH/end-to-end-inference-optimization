# op-003 视频VAE FP16 SDPA实际shape接入验证

- 状态：complete / rejected_under_frozen_tolerance；分类：operator/replace；用户要求按实际视频解码shape验证FlagGems并尝试接入。
- 对象：mx-104 / minimaxH3-gems-20261117；父候选私有integration六文件冻结身份及FGV最新af184e5731c814883659f2e855209e14c349383d。FlagGems沿用当前安装5.5.0.dev0+g63d484c8c.d20261106，不扩大到升级Gems/编译器或kernel调参。

结论：当前FlagGems FP16 SDPA在实际shape/layout可运行；shape-only样本5/6过，真实Attention类随机权重/输入样本2/3过，但压力样本超过预冻结`rtol1e-3/atol1e-4`，两个候选均拒绝，不合并、不启用视频FP16路径。真实VAE权重/完整视频质量未测，不能将这些压力样本直接称为已运行模型故障；原Torch对同FP32参考也有超差的证据完整保留。

## 方向、输入与范围

前置证据证明视频VAE infer dtype为FP16、norm/residual敏感路径FP32；旧BF16 SDPA样本不覆盖视频FP16。原先`[1,32,1797,64]`只是默认tile的源码推导，本轮必须闭合当前544×960/F124配置的完整tile/边缘/尾块shape、stride/layout、mask、scale、causal和dropout，再冻结GPU矩阵。阶段为音视频生成末端video decode；不套用LLM Prefill/Decode和GPQA门禁。

这是用户指定的单provider兼容性验证，唯一主要变量为Torch SDPA→FlagGems SDPA；暂不另造tile/compiler/框架优化分支。已有FGV dense D128资源失败不推导本FP16 D64结果。没有端到端热点占比/收益证据，当前主目标为实际shape数值/接口兼容和可回退接入；净收益未知，计时若做仅用于局部筛选，不宣称E2E提升。无跨rank通信的该独立SDPA，当前不展开通信overlap研究。

## 执行分配

| 工作单元 | 执行者 | 输入/产物 | 依赖、预算与验收 |
|---|---|---|---|
| actual_video_shape_audit | /root/h3_current_operator_source | 当前配置/精确VAE源码、已有日志；shape/stride矩阵和证据层级，尽量以真实路径的CPU/meta shape执行验证tile边界 | 8分钟；只读，不注入源进程/请求模型，不加载完整VAE权重；区分已有runtime日志、配置源码推导与轻量真实模块观测 |
| private_candidate_and_validation | /root/h3_fgvllm_feasibility | 从当前integration真实私有复制新分支`/opt/h3-nongemm/branches/video-fp16-sdpa`；预冻结测试脚本/CPU guard、实际shape GPU API与真实轻量VAE attention模块切换、结果及补丁 | 25分钟；shape审查后才能GPU，单写者；物理GPU1，源queue0/0且free>20GiB、Torchallocator/原生增量均<1GiB；不加载完整H3/VAE。数值失败保留原路，不放宽容差或launch后重试 |

源码分析/实现/脚本/测试按项目第5.5节委派，远端默认已核dsh动态/静态入口，最高引擎权限不扩大业务边界；异常按已有有界恢复/内置执行子Agent回退。主Agent仅规划、最小身份/入口核验、派发、产物复核与本地文档维护。源码/产物均用任务私有路径和新文件名；已有integration六文件在本轮独立验证完成前不改，最终合并另分配单写者并复核父身份。

## 测试契约（先冻结，测后不放宽）

- FP16数值容差`rtol=1e-3, atol=1e-4`；同输入比较原Torch SDPA，并用禁autocast/禁TF32的分块FP32数学reference交叉核对。独立reference限制query块，禁止物化完整S×S多份临时张量造成>1GiB。覆盖实际shape及实际非连续stride、两个随机seed、零值/合理极值或真实QK norm/RoPE分布；保存max_abs/relative、失败元素/容差，不只finite检查。
- GPU只能在shape身份、输入/输出/中间内存估算和独立缓存冻结后运行；保存脚本、命令、实际API来源SHA、设备nativePID/PCI、timeout和退出无遗留回执。多个GPU workload串行。源服务若活动立即停止本任务worker，不能用争抢结果计时。
- 接入沿用既有Plugin dispatch/context，FP16只放行已测完整shape/参数域；不得全局放开其他FP16 dense算子或影响既有BF16路径，不修改Linear/GEMM、权重、模型核心源码或shared安装。默认关闭、其他线程、异常/嵌套恢复和不支持域前置原路须验证；目标API路径必须实际命中。
- 数值成功后补轻量真实VAE Attention模块的原路径/候选切换（随机权重/输入，明确不等同加载模型）；适用且预算安全时graph capture＋两次变输入replay。当前服务eager，服务级graph和完整媒体质量/E2E仍待验。局部计时若做须完整调用同条件交替，注明共享空闲设备、非正式性能证据。
- 失败即拒绝该已测候选域；新实现/编译器优化另规划，不临时调整容差。只有受验证域可成为pending候选，current_combined_candidate继续为空，不宣称整模已替换或通过。

## 结果、决定与回退

### 第一候选被拒与实际生产域诊断

主已复核首轮公共API原件：真实shape/stride下random seed1701/1702、合成norm+RoPE seed1701/1702和zero五项通过；第六项未归一化的bounded_extreme（q/k clamp±3再×2，v clamp±3）超过冻结容差。FlagGems对native差异bad5944/maxabs0.001953125，对FP32 reference bad1437/maxabs0.001210928；native对同FP32 reference也bad1503/maxabs0.001068115。首个shape-only候选拒绝，FP16不能仅凭shape放行；不放宽容差、不删除反例。首轮合成RoPE旋转全D64，并非生产R48，不能算真实模块验证。

首轮公开API为已安装`/opt/FlagGems/src/flag_gems/ops/attention.py`，SHA`8d7b3fe346da136648104cc8fc67d289ceb0f75fa7022c5130b850010975edc2`，真实Triton实现而非Torch转发；当前FlagGems版本与依赖未改。Torch reserved峰值333447168B，controller exit0/guardNone，物理GPU1/nativePID1034892/PCI3a:00.0，native采样显存增量687MiB（非精确峰），前后queue0/0/free26063MiB，退出后目标仅idle。控制器正常退出不等于数值通过。

首候选分支已fail-closed（FP16验证常量False，仅留历史实验不进integration），24项CPU边界/恢复/其他FP16原路/GEMM身份检查通过。原件位于本地`/private/tmp/h3-video-fp16-sdpa-20261117/`，remote case/results同名；`op003-public-api-result.json` SHA`7608ffe5f03f57426d329255c14f3fbb83ae1a8a34141cd1ab9263fff37dc9ca`，controller SHA`514d3df700326e3aa7774408b1dabc75d5e09f83516fb7ed295743e404847424`，`op003-cpu-failclosed-result.json` SHA`2613d03fa39273a280172beb43f2cae80817e1d2a0425432db317d016f5cd7a3`。

新增诊断单元`actual_qk_domain_diagnosis`委派`/root/h3_current_operator_source`，预算4分钟，纯已有源码只读；已核Q/K RMSNorm均`elementwise_affine=False`、eps1e-5，FP32 norm后castFP16，生产只R48旋转。精确算术RMS≤1且无可学习放大，FP16/RoPE舍入须保留，不声称严格机器值≤1。逐元素±6本身不是域反例，须用失败样本实际每token/head RMS判断。V无norm约束。诊断原件`shape/qk-domain-diagnostic.md`，不把新增解释追认首候选通过。

据此规划第二个更窄候选`video-fp16-sdpa-producer`：仅在真实VideoVAE Attention生产路径完成无affine QK norm+R48 RoPE后，通过来源明确的限域dispatch尝试FP16；普通同shape F.sdpa继续原路。工作单元仍由`/root/h3_fgvllm_feasibility`单写者承担，在原25分钟预算内先评估准备成本（必要时说明增量），另存独立分支/补丁/测试身份，首候选反例完整保留。新变量是可证明的生产路径/能力约束，数值容差保持不变；必须先核实际失败样本RMS并用真实MiniMaxH3VideoAttention类、生产norm/R48/stride执行GPU切换与FP32参考，不能用合成全D64旋转代替。raw同shape压力case须证明前置原路，不能作为失败后backend重试。不能证明来源约束或真实模块仍失败则本轮拒绝接入，integration保持原样；通过仍仅pending、未验整模质量。

### 第二候选真实模块结果（主已核原件）

实际执行LightX2V `MiniMaxH3VideoAttention` 与`MiniMaxH3VideoRotaryPosEmbed`原类，随机初始化权重/输入，Linear FP16、QK norm FP32、真实R48，再经实际TorchSDPAWeight转置；不是完整模型或真实权重回放。候选使用真实pair对象身份和scope来源标识，限制相同FP16 shape/stride。每case新旧SDPA输入逐元素相同，真实FlagGems API恰1hit，Linear始终4→4，scope退出恢复。

| 输入病例 | 模块输出对native最大绝对差 | SDPA对FP32参考最大绝对差 | 冻结逐元素阈值结果 |
|---|---:|---:|---|
| seed1701，hidden×1、V权重×1 | 0.00006103515625 | 0.0000655800104 | 通过 |
| seed1702，hidden×8、V权重×1 | 0.00048828125（4110元素超差） | 0.000354170799（432元素超差） | 失败 |
| seed1703，hidden×1、V权重×2 | 0.0001220703125 | 0.0000920891762 | 通过 |

第二case的SDPA对native另有9625元素超差、阈值比2.060；native对FP32参考也有479元素超差/maxabs0.0003439188，说明不能只据此将所有误差归为FlagGems独有问题，也不据此放宽本轮门槛。该case实际Q/K RMS约0.99957–1.00039：QK归一化条件成立仍不足以保证当前测试门槛。hidden×8为真实Attention类的压力输入，不是源模型中已观测到的数据分布；本轮不再新增第三域或排除这一已冻结病例。

原压力seed1703只在同CUDA/Torch/generator顺序下重建并统计RMS，没有重跑失败SDPA：Q均值1.98733/max2.72505，K均值1.98641/max2.70177（重建值，不是原张量抓取）。它确与真实无affine norm域不同，但不改变第二候选同样失败的决定。峰值Torch reserved589299712B，native增量采样961MiB，小于1GiB守护；controller exit0/guardNone，前后queue0/0/free26063MiB，GPU worker已退出。数值失败后停止graph/perf和合并。

GPU所测第二候选源码SHA`1af05871c38ebf129d077204074f6d12302145cdd2c4b4f326c2f94a92c765ed`；主review发现producer bool跨nested-owner风险后，拒绝分支绑定scope owner并明确关闭FP16，最终源码SHA`eaf130ecd663036493eda8ec27d29457ba7621f549020dc8d819bd243fe0065a`，仅补11项CPU/meta owner/恢复/关闭检查，未对这个关闭版本再跑GPU，不将其算新数值通过。第一候选关闭源码SHA`ba2f494329c9cd40f8a7e0b8e60aeffbd7d13336cd11b7245487382abbbf8370`。两者仅保留为被拒实验，不进PR或现有integration。

原件远端case/results与本地`/private/tmp/h3-video-fp16-sdpa-20261117/`对应：`op003-producer-module-result.json` SHA`b1c3f7308825ff9da2c3242e6611071c1da5750a3405bd551cc6fb98d8506ff4`、controller SHA`fa35d6b5cd64d9bc3b77a5bdc3275602b89b23c3db8992d384447c67dc439cb4`、rejected CPU结果SHA`742d41e2b470b1208bbc77df699bc384b0bb8d49e33427d7e37224801eeaad4f`。真实类源码e51b6ae…、Gems API 8d7b3fe…均与冻结输入一致。integration35个Python文件逐项保持parent，dense模块仍`26dc3ae6de42e9a65b2772c1015069646f5b099accd02f43167a46dfe63c7052`，无需生产回退；最新FGV安装保留，FlagGems/依赖不变。

收尾完整索引`results/op003-artifact-index.json` SHA`07e02f478043032cc51070c259a28db15ecb2a33ca3e26843396c1489fd12e11`；最终原生idle `op003-final-idle.json` SHA`4a64ea373e77a652fc3fae6825806b65e5659d12bce2ff971a6898537bd22dba`核target仅sleep/source health ok/queue0。已测第二候选patch SHA`ce59d145085062387793c6fff6753f7ca5ccf3138ebd2f513c55f601516cdd32`与关闭后patch SHA`d45543d329ef7933b59ae02c01cb08bfc93b2a9a19a4c1738e826ba773f3db87`分别留存。prepared owner-onehit脚本未执行，不计入GPU结果；关闭版本只CPU验证，测试范围不追认。dsh原生工具/终态/额外只读回收命令索引`executor-receipts.json` SHA`d2859113fa59ccf837e9660252b9e1ac61355ecbae16b24ecee920145c5d783c`，两GPU controller各只执行一次。

### 工程与结论边界

- operator标准：A1/B1/B3公开ATen API与真实来源已核，E1/E2独立FP32 reference与实际shape/layout样本已执行且存在失败；没有修改Gems kernel。Plugin标准：B1/B4既有dispatch与执行前选择，C2/C3 scope恢复，F1/F2目标命中/一致输入/错误与线程覆盖，rejected分支关闭。未测跨平台、完整VAE/模型质量、graph、完整调用性能，pr_readiness为rejected_experiment_only。
- 候选未过数值门槛，不触发graph、正式性能或完整模型运行，也不发布本轮新issue。主直接执行仅规则/记录维护、实际diff/原件/现成校验器审阅；具体实现与测试均由所分配执行者交付。
- knowledge_delta：refined / observation。shape/dtype/layout相同以及QK单位RMS的来源约束，都不足以从普通样本外推完整FP16数值域；应优先真实模块与实际caller约束、独立reference和native交叉比较。native也超差时保留共同反例，模型权重/媒体质量缺口不能被算子样本替代。SOP不变。

shape审查完成，主已核原件：配置SHA5121fc6e…、VAE源码SHAe51b6ae…保持当前身份。独立容器CPU/meta执行真实源码AST方法`_split_tiles/_spatial_tile_layout/_get_all_tiles/MiniMaxH3VideoAttention.forward`，不加载权重/不使用CUDA，exit0。当前latent `[1,24,37,34,60]`，temporal slices为`[0:7,5:12,10:17,15:22,20:27,25:32,30:37]`；空间Y为`[0:16,9:25,18:34]`、X为`[0:16,11:27,22:38,33:49,44:60]`。splitter增大重叠保持完整边块，7×3×5=105 tiles，唯一tile形状`[1,24,7,16,16]`；不存在额外短边/短尾SDPA shape。

每tile为1792 patch＋4register＋1cls=1797 tokens。meta真实Attention.forward捕获FP16 BSHD `[1,1797,32,64]` contiguous，再经原生TorchSDPAWeight.transpose(1,2)产生BHSD `[1,32,1797,64]`、stride `[3680256,64,2048,1]`，非连续。参数maskNone/dropout0/noncausal/GQAFalse/默认scale0.125；36 decoder layers推导每视频串行路径3780次调用，非实测调用计数。当前证据是配置/已有packed日志绑定的源码和真实meta路径，不是源服务QKV采样。

本地原件`/private/tmp/h3-video-fp16-sdpa-20261117/shape/`，report SHA`74e39b48cc1128ba3d6ca0fd52233ba2bf7627cdbf3e8cd9d41429df7e1360d3`、meta结果SHA`023d6993b6c241f2cd52e05c692a990a26cbd9450564bb292333f751d36a784c`；远端`commands/op003-shape-meta-probe.py`与`results/op003-shape-meta-result.json`。静态dsh 11真实工具调用/结果，CLI0，缺失proc read后同路径grep补齐；独立CPU/meta执行与静态审查分别留回执。GPU结果见上文，候选已拒绝。

基线FlagGems/FGV/Plugin版本及六文件身份见state和前序integration/op-002；旧分支保留，未设置/torch配置为回退。远程产物根沿用`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems`，使用`op003-*`新命名；原件不写入模型目录。
