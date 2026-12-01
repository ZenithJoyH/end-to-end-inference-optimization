<!-- op011-current:start -->
plan082：fw005-model-admission-001已20:16:08UTC单次派发（host2164320/start662561224）；20:20只读确认控制器、新AD API192630/start662568017均alive且完整命令匹配。原compact API184756已按新冻结成功路径精确停19/remaining空；27文件切换通过，仅3框架runtime+1test变，live Plugin现d0ae，另三树及实际DB257不变，534输入匹配。当前原wide20 FULL_AND_PIECEWISE/保留Decode FULL分布式启动，尚无新minimum、实际父调度准入/双图证明、formal或16K收益。只消费原控制器，不复派/并行GPU/手动回退；随后新适用正式门禁、匹配完整16K，再32K+4K，最终四场景+anchor未完成。
<!-- op011-current:end -->

当前plan052（2026-11-04）：trace目录准入与CPU/GPU重复计数已修复；P16/P32 Prefill各16worker有效，原003控制器正串行Mixed/Decode。单rank长context纯Prefill初步热点：P16 MLA34.9%/Indexer20.7%，P32 Indexer32.1%/MLA27.9%（设备区间并集，非E2E占比/关键路径或收益）。fw002六完整轮有效但无匹配因果收益；最终四场景/anchor尚未验收。旧失败/历史结果保留，实际进度以state最新回执为准。

最新2026-11-04 plan049：完整16K首诊断因KV抢占停止，fw-002只调原生watermark0.06后完整16K两轮各128成功、零新增抢占，observed1285.03token/s；独立CPU复核通过。32K正在同一原控制器下串行执行，4K待守护；无匹配B/R、当前launch正式gate或最终四场景/anchor验收结论。来源与全部旧失败保留，详见模型optimize/fw-002.md和state。以下为历史记录。

<!-- op007-next-review -->
plan046：按用户要求，新op010同一服务ERQA400已原生完成，252/400=63.00%；CPUreview002独立复核全400唯一题、原题图/参数/请求hash和最终段评分一致，400有效最终答案、0超时/空、0预算触顶，输出19..14133 token。旧CPUreview把native arguments字典当列表，失败回执保留；只新label精确映射gen_args_0/arg_0单字符串list/arg_1字典后复核既有产物，零模型请求/零服务或源码变更。当前API2558366/start639910984及四树/GPQA185gate前后匹配，原ERQAcontroller2679589/client23781已退出，绝不重400/198。 ERQA没有冻结阈值，不套GPQA90%或伪造gate；较上游247/400(61.75%)多5题/+1.25百分点，仅历史观察（旧100000/prefixon/输出65536，当前65536/prefixoff/输出54272且源码组合不同），非同配置A/B或因果改善/全业务等价证明。GPQA185/198原90%门禁独立保持。下一步恢复op010-e2e001 LOCAL16controls/67base输入的CPU审查/checkdiff/freeze，再唯一派发无profiler16K32K+4K对correctedcorr001182的63轮C/B/R，最后恢复185再比较；尚未派发/无新E2E收益，最终四D1024C64N128/anchor仍未完成，heartbeat ACTIVE。
<!-- /op007-next-review -->

<!-- op007-e2e-progress -->
plan046：按用户要求，新op010同一服务ERQA400已原生完成，252/400=63.00%；CPUreview002独立复核全400唯一题、原题图/参数/请求hash和最终段评分一致，400有效最终答案、0超时/空、0预算触顶，输出19..14133 token。旧CPUreview把native arguments字典当列表，失败回执保留；只新label精确映射gen_args_0/arg_0单字符串list/arg_1字典后复核既有产物，零模型请求/零服务或源码变更。当前API2558366/start639910984及四树/GPQA185gate前后匹配，原ERQAcontroller2679589/client23781已退出，绝不重400/198。 ERQA没有冻结阈值，不套GPQA90%或伪造gate；较上游247/400(61.75%)多5题/+1.25百分点，仅历史观察（旧100000/prefixon/输出65536，当前65536/prefixoff/输出54272且源码组合不同），非同配置A/B或因果改善/全业务等价证明。GPQA185/198原90%门禁独立保持。下一步恢复op010-e2e001 LOCAL16controls/67base输入的CPU审查/checkdiff/freeze，再唯一派发无profiler16K32K+4K对correctedcorr001182的63轮C/B/R，最后恢复185再比较；尚未派发/无新E2E收益，最终四D1024C64N128/anchor仍未完成，heartbeat ACTIVE。
<!-- /op007-e2e-progress -->

<!-- op007-engineering-current -->
当前保留组合含corr001stage003修复，原正式182/198通过且当前恢复实例直接schema4绑定；旧184仅历史。修复成本两比较passed，最终四场景与anchor累计验收未完成。
<!-- /op007-engineering-current -->

# 20261027-hy4-ppu03-e2e：Hy4 / PPU-03

> 最新重点：plan052；最新阶段trace归因与实际生命周期见模型optimize/state.yml，后文旧阶段标记保留作历史。

> 当前阶段：op010已在私有优化树，fw002三场景完整机制测试已完成，最终验收未完成。

以下追加内容保留历史阶段语境；旧配置、旧运行状态及旧待办以顶部摘要和 optimize/state.yml 为准。


SOP0.40/policy0.15；当前diagnostic，最终accuracy/performance incomplete。目标是稳态输入+输出总吞吐，正式参考协议198题≥90%，四场景P1K/P4K/P16K/P32K、D1024/C64/N128保持原样。

用户指定源`hy4`和远端`/mnt/nfs/users/jinghao/hy4/optimize`，允许停止原8010并保留容器/适配代码。有效适配状态已快照，独立`hy4-opt-20261027-01`通过image_lineage/mount_parity门禁；TP16/16×PPU-ZW810E。全部修改只在优化容器私有源码，vLLM/权重/tokenizer不变。

用户最新降低精度频率、优先性能。原路径完整参考精度已取消，52条完成响应保留，无正式分数/gate，旧精度监控已取消，heartbeat`hy4`现为性能跟进ACTIVE；每点保留最小正确性/graph，完整精度在批次或验收触发。历史默认GPQA10满分判据因原路径复测不稳定而退为诊断观察，旧失败未改写。

[fw-001](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/fw-001.md)预算8192触发HQ4通用回退断言，4096边界通过但未测候选性能，均未保留。[op-001](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-001.md)依据C64分阶段trace比较HC投影实现：native最高FP32 MM在真实shape微基准更快，真实权重数值/graph/fallback及25项Plugin测试已通过，候选三阶段同配置B/C/R均通过并保留，短场景Mixed+30.18%、Decode+75.17%、Prefill+12.57%，延迟守护通过。op-002融合write已完成三阶段B/C/R并保留；正式精度与四场景仍未完成。Zero-token继承mean除零被原/候选等价复现，明确不宣称支持。

当前C64/N64短基线为Mixed P1024/D64 1480.457、Decode P128/D64 636.911、Prefill P1024/D1 2080.064 token/s（4warm+全部3测量、单实例）；独立于早期C8基线，不能跨workload算加速比或替代正式目标。无Profiler和Profiler证据分别保存，trace活动求和不作为关键路径或收益。

权威记录：[模型入口](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/README.md)、[优化状态](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/state.yml)、[最终验收](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/acceptance/README.md)。原始日志/trace/脚本和patch均留远端case；未提交/推送，尚无SOP泛化结论。

2026-10-27 13:30 UTC：op-002 identity HC write融合三阶段原生B/C/R全部通过，在op-001组合基线上短Mixed总吞吐1927.704→2242.086 token/s（+16.31%，回退1923.924）；Decode+9.27%、Prefill+20.24%，延迟守护通过。组合恢复最小绑定已通过；plan-003下一项先外部验证M4096支持，再单独调预算。无正式精度或四场景通过结论，累计收益仍需直接anchor对照。

Next experiment [op-004](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-004.md) reuses HC flatFP32 without arithmetic changes. Isolated41 exact checks/12 graph pairs passed and M2048 whole-read micro latency improved about19%; matched three-phase native service B/C/R has passed (see below). op003 was not promoted because its frozen micro threshold was missed; production remained op001+op002 before this baseline.

2026-10-27 15:30UTC: op004 native3phaseB/C/R passed, Mixed+5.43%,Decode+3.36%,Prefill+6.59% overmatchingop001+op002baseline; allguards passed andsamecandidate retainedbinding complete. plan004 launchesprof002 currentcombination same-condition reprofile thenrestores normalservice. Formalreference andfourtargets incomplete, no summedcumulativeclaim.

2026-10-27 16:05UTC：prof002两场景各16worker+前端新trace通过SHA/时间校验，rank0各64graphlaunch与execute/correlation一致；旧HC线性主导已迁移为MoE/scaledMM/MLA。Mixed nongraph仍有shape确认的HC乘法+sum，plan005先外部op005验证逐位等价融合。正常无Profiler同组合服务已恢复且最小绑定passed。尚无新服务吞吐结果或正式精度gate。

op005外部原型及实际Plugin接入最小回归通过（58数值/fallback、12graphpairs、63Plugin测试）。匹配基线三阶段已完成，候选/回退原生B/C/R由唯一控制器串行执行；当前未保留op005，结果后仍须独立代码整理及完整参考精度。

2026-10-27 17:27UTC：op005 HC collapse融合完成原生短三阶段B/C/R及全部守护，Mixed2355.615→2499.971→2353.294 token/s（+6.1282%），Decode+3.0846%、Prefill+7.3720%；仅相对匹配op004组合的单点诊断收益。服务已准确回退op004，op005待eng-001平台边界/日志整理、匹配回归及完整198参考精度后才能最终保留。plan-006已重排，暂停新增数值优化；正式四场景仍未验收。

2026-10-27 19:01UTC：eng-001整理v1通过66项最小数值/fallback、12read/4write graph双replay、124项Plugin测试及线上16rankgraph/dispatch；候选三阶段完成，中位总吞吐Mixed2501.118、Decode1303.322、Prefill3221.042 token/s，原样op005回退测量仍在运行，尚无完整checkpoint结论。最终style提案已在远端独立归档但未激活；13文件lint及限定范围format通过，最终版本实际回归与完整198参考精度仍待执行。没有正式gate、四场景验收或anchor累计收益结论。

2026-10-27 19:24UTC：eng-001 v1工程整理完成三阶段原生B/C/R，九份原生记录重验通过；Mixed+0.0277%、Decode+0.4258%、Prefill-0.0193%，全部吞吐/延迟守护通过，属于工程回归而非新增优化收益。最终style版本已按同门槛启动独立eng001s测量，19:31UTC在新基线Mixed；完整198参考控制文件已归档但尚未执行。正式精度和P1K/四场景仍未完成。

2026-10-27 20:58UTC：最终工程整理代码完成全部三阶段B/C/R及同候选恢复绑定，全部守护passed；已冻结并启动一次完整198参考精度（90%阈值），UUID dc6f2cb3bd654590856c00e21b25b368。目前没有最终分数/gate，P1K正式性能及四场景验收仍未完成，未宣称累计收益。

2026-10-27 22:28:30UTC完整参考精度通过：hy4_gpqa_reference198题exact_match,none=187/198=94.444444%，阈值90%不变。diag005仅修复评测器空gen_kwargs序列化null与{}的适配；原始结果/样本及冻结代码不变，0新模型请求。原生finalize/issue/check全部rc0，gate SHA94f3c5f64bf4c0b3131e1d81becabd835065f5e4cb430966c6928efbf53a6209，run-record SHAae6f5a8c896daf21b75f00063a53d0d8ddebc86f6e42c14fc029fe849634754d，绑定eng001s-frozen-001 instance449a07cf。完整证据及恢复回执在state；这是组合精度通过，非各点单独分数或四场景性能完成。
下一步plan-007/formal-p1k-001，正式P1K对照仍pending。

## 2026-10-28 P1K 中间正式结果

六个独立实例（每角色2个、每实例4warm+全部3measure）原生校验、比较及intermediate acceptance均passed。总吞吐B/C/R为460.499972/944.802781/460.601596 token/s，最终组合相对原始anchor提升105.1689%（2.051689倍）；p99 TTFT/TPOT/ITL分别改善34.5080%/51.3530%/34.7940%，全部稳态与漂移守护通过。完整组合参考精度187/198=94.44%。

仅P1024/D1024/C64/N128完成；P4K→P16K→P32K与四场景最终full尚未完成。plan-008进入P4K入口规划，当前新p1k-retained-001正在minimum/native rebind，R2已停止。详细原始证据与界限见optimize/formal-p1k-001.md及state；所有历史进度均以本节为最新。

06:32更新：p1k-retained-001已minimum/native rebind通过，同一候选187/198复用；唯一p4k-entry-baseline-001已派发，Mixed→Prefill→Decode串行基线，当前Mixed运行。P4K改善/正式验收尚未产生；详见optimize/p4k-entry-001.md。


2026-10-29 02:01UTC：op006完整198已完成183/198=92.4242%，新61440输出协议原生gate签发和check通过（gate SHA b39afea724d3f1d93e8c0ed61aff63a5c88237c1f01775219885c337c51a712c）。op006-bcr001于01:59:49UTC单次派发，两组B→C→R共6新实例，4K P4096D256C64N64及32K P32768D128C8N8；每case固定4warm+全部3measure，总吞吐提升>=5%、p99守护<=10%。01:59:55准确停止旧候选API2289337，原组合源码切换通过；02:00:59 baseline001启动，readiness/minimum尚待回执，未报告测量收益。首次异常停止不重试，不重复派发。最终四场景验收未完成，详见optimize/op-006.md。


2026-10-29 02:37UTC：baseline001最低回归02:09:36已passed（SHA51d08853d6ebeb420ced51b66d4b945d65e35307269ef6b7c17b6c1f89c9e994），02:09:37进入原生测量。4K全部4warm+3measure valid、每轮64/64零失败；32K首warm valid、8/8零失败，后续正在进行。4K三测量total中位1899.7198413515357 token/s，仅首基线实例观察，不是比较结论。49冻结输入及同API2982946/start595510321核验一致；瞬时running7/waiting1/KV58.1495%/preempt0。完整run-record/check_run尚待生成，未重跑任何成功步骤。全部当前轮已写state。


2026-10-29 03:08UTC：baseline001于02:57:09完成，两case各4warm+3measure全部原生check_run passed，4K每轮64/64、32K每轮8/8零失败，preemptiondelta0；runSHAba2b3f980379a7d088b8b4973ad64f6031e89f1270da1069f363ab767f8eafad、nativecheckSHA70bda9dc70b394d1a65eae41343b9ec0b66bc5b424cdf0dce04eb2539762b596。4K total中位1899.7198413515357，32K1295.8551746991454 token/s，仅第一基线实例，无收益结论。原控制器已顺序停止B1并切换候选，02:58:14新C1启动，03:06:51 fresh minimum+原生rebind/check全部passed；gateSHA19ae95b0adc649aad188a757e8a1d87262f29e554bc2ce73d76c6e4f20f4054b。03:06:53开始C1测量，API3000712/start595853826，49输入/同live核验通过。B1已非live，勿重跑B1/minimum/start或额外198。全轮与回执已写state。


2026-10-29 03:37UTC：C1的4K已完成4warm+3measure，全部64/64零失败valid；首warm total945.679876完整保留，后三warm1896.483019/1899.476335/1899.921070，按预冻末3准入，不对首轮瞬态归因。三measure total1900.045449/1901.072793/1899.433439（中位1900.045449）。C1现进入32K，尚无已完成32K轮或完整run-record/nativecheck，不能提前签比较或宣称收益。原controller及同API正常，49输入一致；瞬时running7/wait1/KV62.1352%/preempt0。所有轮已写state，无重跑或新动作。


2026-10-29 04:07 UTC: C1 completed at04:00:52; both4K/32K cases4warm+3measure nativecheck passed. Run SHA a887246c85da5150c3af46431da211d2cd7d8b01322347215597f2bf5034f38a; nativecheck SHA31861483df2035cc4ecb89f9fcf0793bfdd38f9a608b0e9ca577977274f662b5. Preemptiondelta0, telemetryerrors empty. All rounds/medians recorded in state; full BCR pending, no performance acceptance. Existing controller stopped C1 at04:00:58, restored original source, started R1 at04:02:02 (start SHA b424502196b312621d27a65ee397b6dcb93be4b25026ba25c40546959430b814). R1 readiness/minimum pending. C1 no longer live. No duplicate dispatch, restart, measurement or198.


2026-10-29 04:37 UTC: R1 minimum passed04:10:39, SHA63c2f930799aacb6d04fbdf2ddb28b97742c7a723255e1100ce052cfbc289521; native measurement began04:10:40. All4K4warm+3measure valid64/64, first32Kwarm valid8/8, zero failures. Remaining32K rounds running, no measurefinished/nativecheck yet. API4109201/start596236623 and49frozeninputs verified; running4/waiting4/KV34.7687%/preempt0. All observed rounds saved; no new workload/restart.


2026-10-29 05:07UTC: R1 completed04:58:07, both4K/32K4warm+3measure nativecheck passed, zero failed requests/preemptdelta0, telemetryerrors empty. Run SHA dbe9addafd3f3037fee7094d1f1388cac11a1c65d2bc794177f41c71258e03d2, nativecheck SHA774bdf668963572a0d01a799152a07722a5b706caee4bc8fd01689820caf38c6. All first-group B/C/R rounds now in state; second group and full native comparison pending. Existing controller stopped R1 at04:58:13 and started B2 at04:59:14, start SHA81d42412020cdd8ab4917e3ee62985c94d44e44c9f6a78d140a7fe041561dfaf. B2 readiness/minimum pending; R1 is no longer live. All49frozeninputs intact. No new action or rerun.


2026-10-29 05:40UTC: B2 minimum passed05:07:50 (SHA74d4bb75613704385f5be86564ff775df1fae7a7271ec7fb55fe47731f57b832), measurement started05:07:52 (SHA02422efcf8a09bcd48b8c734e183cb5aeb283de73eeed3c2705bb00aeb4d88e8). All4K4warm+3measure valid64/64; first3 32Kwarm valid8/8, zero failed requests. Remaining32K rounds pending; no complete run/nativecheck or six-instance comparison. Existing controller alive and49 frozen inputs intact. All observed validation paths/SHA/metrics saved in state. No rerun or new GPU work.


2026-10-29 user manual takeover: automatic BCR stopped with partial B2 evidence retained; no complete comparison/acceptance. User elected retaining op006stage003 for manual E2E testing. Heartbeat PAUSED. New candidate op006-manual-001 started05:52:11UTC; fresh minimum and native gate rebind pending. Original complete accuracy183/198=92.4242%, threshold90%, output61440 protocol; same65536 service configuration. No new optimization or benchmark will run without explicit user resume.


2026-10-29 06:00:49UTC manual handoff READY: user-retained op006stage003 candidate restored as op006-manual-001, exact evaluated source/configuration, maxlen65536/TP16/budget2048/seq64/no-profiler. Fresh smoke/C8/shape/16rank graph2replay and standard dispatch passed; native schema4 rebind/check passed, gate SHA041cfaed3026dd68d4e83528702dad7102d448373eec5ad921d04b623c641317, service SHA886d82fc06657b6ca5f0a99fc015e36ae626d03c2dbe60ee127300a7b6e2973b. Original full198 score183/198=.9242424242424242 reused, not rerun. Finished SHA cf86421992d3e654b72e92c3ebb8700bf9c8be192e9b55363ec6c9541ea5fac1. Running/waiting0; handoff controller exited. User elected retention despite incomplete BCR; no performance acceptance. Heartbeat PAUSED, no new automatic work until explicit resume.


2026-11-02 resumed optimization under plan019. Four private source trees match evaluated op006stage003. User manual API had prefixon/direct launch; sole resume-20261102-001 controller restores exact65536/prefixoff configuration and fresh minimum/schema4 rebind, no source change. ManualCSV all rounds preserved:16K three successes;32K80/128success48invalidTTFTchunks, no valid final32K score. No cross-config gain claim. New p16k-diag-001/native baseline six phase plan (P16K/P32K D1/128/32 C8N8,4warm+3measure,firstfailurestop) dispatched once and waiting restore. Heartbeat ACTIVE; oldBCR canceled labels never restarted.


2026-11-02 01:26UTC: resume completed with fresh minimum and native schema4 rebind/check passed. Same evaluated op006stage00365536/prefixoff; no source change or new198. ServiceSHA99074ffa919858203ee20c934d98ea5c471c457dcb1e1306555cac06e73f2cd1, gateSHAdb8cb98382f6ff85c5783e68289dab81b21d9ed2f0c91b909f3da9978d152286, finishedSHA392735f52a32dc1056c8ea3dcea106f035292aefddb356397d2fa04a5afd8be0. Allsix native dry checks passed (preflightSHA93c16a41687899310a2440f20032780e22b5ed99be9457a0b097649165aa974d). P16384Prefill baseline began01:26:05 in sole sequential longctx-baseline-20261102-001. No new performance result yet; firstfailurestops, no retries or parallelGPUprobes. HeartbeatACTIVE.


2026-11-02 01:48UTC readonly: P16384Prefill completed01:38:45, all4warm+3measure nativecheckpassed, each8/8zero failures. Totalmedian1684.468358763088token/s; nativecheckSHA3f40adf44c7fc331a7da6b8d107562ffed4e94e0fce53993bb4f807eb27e7e62/runSHAdbcdc5ed198cf2d0a11afdafcbd144b9ab5c06047cb6fec9af7a6e90d5486a8f. P16384Decode started01:38:47, first4warm valid8/8; remainingmeasurepending. Controller212261alive,67inputsintact;instant running7/wait1/KV31.9573%/preempt0. No new GPUwork or rerun; stagebaseline only, no improvementclaim. Allobservedrounds saved.


2026-11-02 02:18UTC readonly: all16K Prefill/Decode/Mixed phases completed4warm+3measure, nativecheckpassed8/8zeroerrors each. Totalmedians1684.468359/1517.606926/1635.695098token/s; D1/D128/D32 differ, no speedup or puredevicephase claim. Decode runSHA15d8796add8fa8ffad00c8d9907abf8436e254762f00f7c24b29444bea5e3675/checkSHA9b8acd641f0c532475d234fa9bba07d92895ba383d576b0bbf657b0d2e7e699b;MixedrunSHA7c76fa85a4e4c8072fd1fdeac4d9de8c85d845776f39458ed9a61198f7556376/checkSHAb4487b93bcb7a393e22dd6e12f88e3811bd425183fcf69bb837db33f5396f989. P32768Prefill started02:05:53, first3warmvalid;remaininginexistingqueue. Controller212261alive/67frozen+4boundinputsunchanged;instant running1/wait4/KV6.2633%/preempt0. No newGPUwork or rerun. Globalbaseline and improvement conclusion pending;allroundsstateupdated.


2026-11-02 02:48UTC readonly:32KPrefill completed02:31:09,4warm+3measure nativecheckpassed8/8zeroerrors. Totalmedian1416.8262399754885token/s,p99TTFT183403.3557ms clientproxy;runSHAbc09687c754f8c1b6f155ab5808b982433b012d57aff1222307b72962f75e2e2/nativecheckSHA9afb6e93cd0b2acc3f845bcd19425ff9a23dd582b7993f890946140e1040b84d.32KDecode began02:31:10,first4warmvalid;remainingmeasures/Mixedpending. Controller212261alive,67frozen+4boundinputsintact;instant running5/wait3/KV40.4804%/preempt0. All16K3phasesalreadycomplete. No newGPUwork/rerun/performancegainclaim;allroundsupdated.


2026-11-02 03:19UTC readonly:32KDecode completed02:57:36,4warm+3measure nativecheckpassed8/8zeroerrors. Totalmedian1351.3115073172678/output5.2580214292500695token/s,p99TTFT185022.5561/TPOT1281.8320/ITL1851.4997ms clientproxies;runSHAa3eafdb3d64310e24fde2d6b75dc08d6449aeb9e28090f15af22ce5eddd8dcec/nativecheckSHAc0f8f88c1c130fb39afd64771f832fd0425898f34ebd072ccda528a2ae424441. Final32KMixed began02:57:37,4warm+1measurevalid,2measurespending. Controller212261alive/67frozen+4boundinputsintact;instant running1/wait7/KV5.1246%/preempt0. No reruns or newGPUwork,globalcompletion pending;notperformancegain. Allroundsstateupdated.


2026-11-02 04:02UTC: sixphasebaselinecomplete (finishedSHAf820435ca308107a78c1b6ce4b6730531e32d5e1f57c087edac1f910a6ab3e2a),42validrounds. Plan020 op007isolatedFGVpublicfusion prototypePASSED44screen+8freshgraph andall5stablecomplete-unitshapes. MainR128K16K1.257653394714→1.065258076414ms(-15.29796%);R128K32K2.442059852183→2.056772541255ms(-15.77714%).4Klarge-14.77717%,R1K4K-0.79177%,R8K32K-20.09262%;all5warmgroupsx20/all5measuregroupsx20preserved. ResultSHAd050dc5e5edab8be234e0f7af964a188d846c589b9732320a433d58e745f6bfe/controllerSHAc6e165b03f1aa021860b4c2edcfa257d93c4b8b74a4d483c056f49088110bf91;actualstagedTHeadpublicAPIhit andnativeCUDAoracle proven. Production4sources/serviceidentityunchangedbeforeafter,originalgatechecked,idle. No newmodelaccuracy orE2Egain. Plan021:next immutableengineeringintegrationstage viaPluginCachedOp,guard/lint/format/dispatch/fallback/exception/graphreview beforeactivation;highriskfrozenproductionneedsfull198thenBCR. Neverrerunoldprobe orinstallrawprototype.

当前新实验：[op008负优化与证据](../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-008.md)；op009已有完整数值链结果，约1%未晋级；op010为下一项CPU-first可行性。当前保留组合不变。


## plan038：修复成本完成与当前组合复盘（2026-11-03）

成本checkpoint于01:13:37.619881UTC结束，C/B/R共63轮原生有效、零失败/preemptdelta0，55冻结输入无漂移。修复实例01:13:34完成freshminimum/fullconfig/四after树/all16rank各两次graph replay/HC3+公开fusion分发，直接以corr001原182 schema3签发新schema4并check通过。01:35:34再次实际PID/start/cmdline/四树/门禁匹配；控制器已退出，不重派或重跑旧标签。

| 同配置缩减Mixed场景 | B旧op007 | C修复 | R旧op007 | C/B总吞吐变化 |
|---|---:|---:|---:|---:|
| P16K/D128/C8/N8 | 1557.097697 | 1554.456496 | 1556.201802 | −0.169623% |
| P32K/D128/C8/N8 | 1413.602841 | 1420.866652 | 1413.428312 | +0.513851% |
| P4K/D64/C64/N64 | 2180.042880 | 2173.128872 | 2182.368465 | −0.317150% |

单位token/s；固定每case每role四warm、末三稳态准入、全部三measure。两原生比较passed，四p99延迟最大回退约0.500%，稳态及B/R漂移均通过。旧缺陷源仅有限成本对照，最终已恢复修复源。本次为修复成本screen；单实例/role、Cfirst，没有统计置信或持续容量结论，TTFT/TPOT/ITL仍是Mixed代理。不能与旧op007收益相加，不能改旧≥5%failed；没有当前组合对op006或原anchor的直接累计比较，最终四场景D1024/C64/N128仍待验收。

决定：保留已证明的NaN/负零修复，基于有效90%门槛gate和小于1%的本次吞吐变化恢复有边界的新优化。182/198比旧184少2题的事实保留，原因未确认；这不是“aggregate未降”或全业务数值等价证明，也不另加隐形精度门槛或追分重跑198。

当前live为corr001-e2e001-restored-001，API2549076/start638374163，instance4d96a4e8e6fb66d45f47ff1ca5eb31a39d39756c9dd55354592fc47efbb3a35b。修复FGVa9b251…，其余Plugin/FG/vLLM不变，无profiler/完整配置保持。新schema4仅复用原182正式分数，不是新评测。

下一轮顺序：① op010在全新不可变stage002对QKBMM融合补显式NaN传播与native求和正零identity；先CPU核实实际公开路径、BMM128/32/32/G2/4warps/2stages与缓存IR/ABI，再冻结唯一新probe。非NaN逐位含零符号、NaN位置、seed77101/旧2反例/独立特殊域、BF16屏障/H32顺序、输入不改/fallback/error/实际公开kernel/IR和新输入graph先于性能。完整链必须sharedK/转置Q/因果TopK2048+生产坐标翻译；先预冻16K32K完整链≥5%降时/4K≤10%回退与对称稳态全部计时。当前仅CPU准备，未建新stage/合同/脚本或派发，未装融合。② 普通Triton epilogue layout作为对照；仅具体IR证据支持时考虑TLE-Lite extract/insert，先接口/编译/device/graph，不能凭族标签。③ framework Decode仅在可移除执行开销有证据时推进。op008慢替换、op009约1%与旧BM8等负例保留，不盲扫。

现68trace只作修复前定性先验，不能声称当前热点迁移或用活动累计推关键路径/CPUself/利用率。数值融合候选须独立工程、模型minimum/all16rankgraph及新源码适用完整198，再同配置无profiler E2E；未集成原型不提前跑198。首失败保存停止，无自动retry/rollback。SOP C4已核实PPU拒绝warp_specialize/TMAcopy/remote/distributedbarrier，不升级compiler/SDK/共享安装。下一次新op010首结果/失败或新正确性/身份问题触发复盘。

plan039：op010全新修复融合隔离probe002已02:15:29UTC完整通过，92数值/fallback/报错检查、16实际IRtriplets、6library+4完整链新输入graph通过。生产布局QKBMM+归约+causalTopK2048数值链16K耗时−21.1995%、32K−22.5704%，4K/R8守护也改善；仅隔离micro、未接入模型，无新E2E或精度分数。当前live仍corr001修复API2549076/原182直接rebind，源码服务未变；原probe297545/client298075已退出，27input无漂移。下一步最终工程stage003/标准tests与benchmark及独立Plugin接入准备，尚未派发工程；最终四场景/anchor累计仍未完成，heartbeat ACTIVE。 详见op-010.md与state.yml，原型尚未成为当前模型收益。

plan040：op010最终FGV工程于02:50:03UTC完整通过：102标准tests、4生产布局单元/8新输入graph、2实际IRtriplets及10标准benchmark行；844file与BMM DB/26inputs不漂移，before/after当前修复API2549076/四树/182gate/idle通过。原engineer982358及三client均退出。当前live仍corr001，未装op010、无新模型分数或E2E；下一步CPU核实当前Plugin API与全部标准bench实值，再准备唯一隔离CachedOp接入。最终四场景/anchor累计仍未完成，heartbeat ACTIVE。 主证据见op-010.md/state.yml。


plan041：op010不可变Plugin隔离stage001已创建（427源码文件/7变化），70标准tests于03:59:26UTC完整通过、零skip/失败，含22新dispatch、25模型metadata和23既有回归；同字节FGV844/Plugin427及8冻结输入不漂移。当前corr001服务/四树/182gate保持不变，未安装op010、无新模型分数或E2E。下一步真实staged Plugin业务入口的GPU数值/IR/新输入graph验证；当前CPU接线与metadata证明不能替代它。最终四场景/anchor累计未完成，heartbeat ACTIVE。 主证据见同案op-010.md/state.yml。


plan042：op010真实staged hy_v4模块/业务入口GPU接入于04:38:50UTC完整通过：75数值、2IRtriplets、5真实_select_topk_block单元和16次新输入graph（当前模型FP32weights），实际外层Torch matmul→FGbmm及CachedOp/default.flagos→公开FGV kernel均已证明。12inputs/两stage/DB不漂移，原host3183745/client2557488已退出，当前corr001服务/四树/182gate不变。尚未安装op010、无新完整模型分数或E2E；下一步先备耦合私有patch/四树/回退和全套新stop-launch/minimum/正式合同，完成前不停止当前API。最终四场景/anchor累计仍未完成，heartbeat ACTIVE。 主记录见op-010.md/state.yml。


2026-11-03T04:55:19.003606UTC，唯一CPU准备op010-production-preparation-001完成，Plugin7+FGV7共14文件before/candidate/diff与四repo身份/精确回退已保存，prepared.json SHA`ca0184e9cc8f044b6c880c424f2617903b209c46806133fa3cc4769f941b6205`；host终回执SHA`d2ed641622af16bd66667804066b8f35eb5c5cb635460156186060c5d1e174f3`，rc0。当前API2549076及live四树/182gate前后保持，零GPU/模型请求。预期candidate Plugin`c30ddc0618a51912bb63091a142a49314f2509816520a0977877ed719a8f3d05`、FGV`94f63a50c69f8d659f6331cfac63446bb1b8e25892e40448020f4169fe2d1430`仅payload预期值，尚未生效。新accurate stop/coupled source-switch/launch/minimum/一次完整198全套合同与控制脚本仍待完成，准备齐全前不停止当前API；不重跑已成功payload或GPU/标准测试。


plan043：op010最终FGV/Plugin隔离工程及真实模块GPU接入通过，14文件私有payload和16新控制/66固定输入已上传/原生CPU与source-dry通过。当前corrected corr001 API2549076/182gate和四树不变；准备单次新模型激活→freshminimum→原协议一次完整198→nativeissue/check，尚未安装或新评测，不沿用182旧gate。无新E2E，最终四场景/anchor累计仍待，heartbeat ACTIVE。


plan043最新2026-11-03T05:21:17.952990+00:00：唯一op010-reference-001/controller4024113/start639903975健康等待串行minimum。原corrected API2549076及19进程已准确停止/remaining空，14私有文件切换passed，实际Plugin c30ddc…/FGV94f63a…，新启动进程2558366/start639910984已观察；尚无service/minimum/readiness/full198/gate/新分数，不把start当通过。66固定输入无漂移；无并行GPU/重派/源码再改，等待原控制器，正常启动常8+min。182旧gate只保留历史corrected来源，不能给新source用。无新E2E，最终四场景/anchor累计仍未完成，heartbeat ACTIVE。


plan044：op010新模型minimum于05:29:42.325197UTC通过，freshsmoke3/C8/两不同P4096D2、完整配置/四after树、16rank原生graph各2replay与新fusion/旧reduce/HC3公开分发覆盖16worker全部通过。实际API2558366/start639910984/instance4ae3933b488717d83f50ab9c6df12386fe3d7ba16d187422710eb590ea928a78；原4024113/start639903975控制器串行进入正式readiness/一次新198，05:29:51观察尚无formalstarted/UUID/新分数/gate。66fixed+6bound无漂移。无新E2E，182旧gate不适用新源，最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan044最新2026-11-03T05:32:46.994535+00:00：新op010模型minimum已05:29:42通过，真实API2558366/start639910984/instance4ae3933b488717d83f50ab9c6df12386fe3d7ba16d187422710eb590ea928a78；同新实例readiness/两nativeprovenance/实际evaluator与preflight通过，唯一新完整198于2026-11-03T05:30:06.802031+00:00开始，UUIDc29b003e53764248954ef3ad9a2b499e。严格Requesting API并发完成数21→22→23/198，仅请求数非答对题数；无formalfinished/新gate/分数。原controller4024113/start639903975和准确evaluator client持续alive，66fixed+6bound无漂移。继续原唯一评测，不重发/重启/并行GPU；无新E2E，最终矩阵/anchor累计未完成，heartbeat ACTIVE。


plan044最新2026-11-03T05:59:56.135075+00:00：原唯一op010-reference-001/controller4024113/start639903975与准确evaluator23083/start639965046均aliveS，严格Requesting API (concurrent)请求完成数179→180→181/198，只是请求数非答对题数；暂无formalfinished/controllerfinished/native-run-record/新gate/分数。66fixed+6bound无漂移，实际API2558366/start639910984完整cmdline/四树再次匹配。05:59:57瞬时16running/0waiting/preempt0不作剩余请求/性能/容量/精度推断。保持原唯一198，零新请求/源码服务动作，不重派/重启/并行GPU；正常安静等待，最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan044最新2026-11-03T06:29:39.431639+00:00：原唯一op010-reference-001/controller4024113/start639903975与准确evaluator23083/start639965046均aliveS，严格Requesting API (concurrent)请求完成数193→194→195/198，只是请求数非答对题数；暂无formalfinished/controllerfinished/native-run-record/新gate/分数。66fixed+6bound无漂移，实际API2558366/start639910984完整cmdline/四树再次匹配。06:29:41瞬时2running/0waiting/preempt0不作剩余请求/性能/容量/精度推断。保持原唯一198，零新请求/源码服务动作，不重派/重启/并行GPU；正常安静等待，最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan045：op010唯一新完整198于06:39:05.054045UTC完整结束，185/198=93.43%通过原90%门槛，新schema3 nativeissue/check与同实例freshcollect全部稳定字段通过。较correctedcorr001182多3题/旧184多1/op006183多2，单次分差不证明因果精度提升或全业务等价。原controller4024113/client23083均退出，06:59现场API2558366/start639910984/四树/66fixed+6bound再次匹配，源不改。下一步准备全新op010-e2e001同配置无profiler16K32K+4K checkpoint，baseline是correctedcorr001，不是NaN缺陷oldop007；尚无新E2E/累计收益或最终四场景验收，heartbeat ACTIVE。


2026-11-03 07:42UTC：按用户“如果没跑过，请你也挂一轮ERQA的精度测试吧”，op010-erqa-001已07:41:06.959737唯一脱SSH派发，host2679589/start640751059；native预检rc0，准确evaluator23781/start640751388，07:42:24.378359实际两者alive/S。当前同一op010 API2558366/start639910984/四树与GPQA185gate保持，未改服务/源码/共享安装，无并行性能。严格Requesting API计数20/400仅请求完成，不是答对题数；649固定输入无漂移，无当前ERQA分数。

400原题/630唯一图/287单图113多图最大16图全部预检，8评分边界且历史247/400复现；实际当前全400 CPU tokenize最大prompt10445，统一max_tokens54272（按65536上下文及256余量预冻），温度.9/top_p1/top_k-1/seed20261023/high/skip_special_tokensfalse/C64/21600秒/API与eval重试0不变，不截题图。评分只取最后</think:opensource>后的单字母，400分母含空/timeout/invalid。ERQA没有指定阈值，仅补充全量测量，不套GPQA90%或签发假gate；与旧maxlen100000/prefixon/65536预算不同，不作严格单变量归因。原185/198 GPQA独立保留。

原生结果根R/results/accuracy-erqa/Hy4-op010-erqa001/op010-erqa-001；input manifest SHA916a5871ca40807ea7ad982c7bdea82f0eacbc1c2d47a2ea739eb0377e27d23e；dispatch SHA42c23d7bacc9625d14116b7aaf61263e3ced99edf00c58a9b1930162d29f36c3；started SHA6dcc92e6e4f2adc291dc29425d5d8f04509b7882729b3fc23d42d8cc33dfa93c；clientstarted SHAe0904ab721adebe3078115b5983a9df66fc4ad09756da030be8b6f7ff1e819de；nativepreflight SHAe7d1449d9671238a4ba39ed3eade4c6ca7c404bd8e60b2976f1e6e4280176f17。controller/native/准确停止helper/最终400请求hash与评分验证脚本及合同全SHA已预存state。健康只读等待、不重派/重跑400/198或旧标签；首实际失败停止保留，不自动retry/rollback；完成后先报实际ERQA与边界，再恢复op010-e2e001准备和派发。整个最终四场景/anchor仍未完成，heartbeat保持ACTIVE。


plan046：按用户要求，新op010同一服务ERQA400已原生完成，252/400=63.00%；CPUreview002独立复核全400唯一题、原题图/参数/请求hash和最终段评分一致，400有效最终答案、0超时/空、0预算触顶，输出19..14133 token。旧CPUreview把native arguments字典当列表，失败回执保留；只新label精确映射gen_args_0/arg_0单字符串list/arg_1字典后复核既有产物，零模型请求/零服务或源码变更。当前API2558366/start639910984及四树/GPQA185gate前后匹配，原ERQAcontroller2679589/client23781已退出，绝不重400/198。

ERQA没有冻结阈值，不套GPQA90%或伪造gate；较上游247/400(61.75%)多5题/+1.25百分点，仅历史观察（旧100000/prefixon/输出65536，当前65536/prefixoff/输出54272且源码组合不同），非同配置A/B或因果改善/全业务等价证明。GPQA185/198原90%门禁独立保持。下一步恢复op010-e2e001 LOCAL16controls/67base输入的CPU审查/checkdiff/freeze，再唯一派发无profiler16K32K+4K对correctedcorr001182的63轮C/B/R，最后恢复185再比较；尚未派发/无新E2E收益，最终四D1024C64N128/anchor仍未完成，heartbeat ACTIVE。

独立review002 SHA6ffbc65ed695359c3608b6db3189921f5bc6d778b36c14ec0c1cac118b293402；CPUterminal SHA0b421b9fa1cf287a9b5e45d7d8e75609d4fd3177beca41d7b688e31e3b9b86b3；hostresolved SHAdfd7ffb0d8239fdeabaaaf182e637bd45294d2daef793d5e1d6d33dd2e66f0dd；新CPUcontract SHA84eece9b796b6077a2f2b0065eb28a7c36dca25adabedc4fc79f79532fb0552b；native result SHA8aa26f8748271a3c28c9eff0a6d2060891c18a9e9bd9a81f2fb1984cc5041b8b；samples SHAab07e94b197e9ad374b2639edd7176319d3262437d8ebe1b2c30bc42b0b51b66。原native400rc0结果08:21:17.818824UTC，旧controllerfinished08:21:27.334808UTC为postreviewfailed，不改写其状态；新CPU复核08:31:05.572654UTC成功解决证据问题。


人工接管性能阶段（2026-11-03T08:39:30.656857+00:00）：用户“如果精度测试已经跑完了，那我来跑下端到端的性能吧”。GPQA185/198与ERQA252/400均已完成复核；op010-e2e001始终仅本地controls准备，没有派发。Agent停止自动评测/benchmark/profile/GPU探针/源码切换/服务重启，保持当前op010服务和配置，不停止用户压测客户端。heartbeat保持只读静默，仅本地接管状态/用户明确给出的产物核验，用户测量期间不做远端metrics/PID/源码轮询；时间经过或新文件出现不自动恢复，后续自动测量须用户明确继续。原四场景与anchor尚未验收，不因人工接管视为完成。


plan052 当前：trace采集目录准入和CPU/GPU投影计数已修复；P16/P32 Prefill各16rank已验证。原003控制器正串行Mixed/Decode；08:51:30当前Mixed API4042658/649761296及P16 client身份真实核对，92输入/四树匹配。新P16 rank0高context纯Prefill设备区间并集显示MLA约34.9%、Indexer20.7%，只是阶段热点，不能当完整E2E占比/收益。完整记录及SHA见op-010.md/state；未重复旧68、P16模型请求、198/400或失败label。最终四场景/anchor与匹配无profiler验证仍未完成。


plan052更新09:06UTC：已有P16/P32 Prefill与P16 Mixed三组共48worker有效trace；原003正串行P32 Mixed和Decode，无新数值源码。P16 Mixed六步GPU区间并集的MLA约34.2%/Indexer18.1%延续两条主线，仍非完整E2E耗时占比；后续补齐独立Decode再选单一改动并尽早完整16K/32K+4K同配置验证。证据、剩余步骤、历史失败与SHA持续在state/op-010.md。


plan053：六场景96份worker trace真实passed，原003已09:52完成并恢复无profiler/freshminimum；11:20只读核实当前API4062191/650124740、原controller及全部clients退出、四树/92输入匹配。Prefill/Mixed仍是SparsePrefill/Indexer主线；Decode已实际证明20→24、10→16 FULL padding，并以rank0/15完整deviceintervalunion复核，非理论驻留推测或E2E收益。优先新fw-003原生精确10/20bucket，先新唯一完整16K B16原生对照基线，再C/R和32K/4K；初始单轮只是诊断，不签正式稳态/精度gate。详见fw-003.md、op-010.md和state.plan053。


当前plan054（2026-11-04）：96份三阶段trace已完成；完整16K/D1024/C64/N128基线两轮各128成功、零新增抢占，测量轮1284.935095token/s，仅baseline、无收益结论。唯一fw003 C/R控制器12:54派发，12:58只读确认独立无profiler admission API4072338/start651277233启动中，先证明10/20实际bucket，再同原bootstrap完整16K候选/回退；69输入/四树matched。旧4062191已精确停19进程且remaining空，旧快照不作live事实。当前新配置无正式gate；32K/4K及最终四场景/anchor仍待。


12:54:19.474507UTC唯一CR16控制器已派发host1645881/start651270311，完整cmdline `/usr/local/bin/python3 -B R/commands/fw003-capturebuckets-cr16-001-controller.py run`，script SHA352f7e4341ba9fab2a31af8b4118260859ae8d61e36a128a7d0d3b27d9bd1c30。12:54:27精确停止旧API4062191的19进程、remaining空、容器保留；启动前API/workers/listener空与16卡1MiB。新独立admission API4072338/start651277233于12:55:28启动，12:58:10实际alive/S、完整argv匹配；新21bucket包含10/20，其余TP16/2048/seq64/maxlen65536/gpu.90/prefixoff/.06/OMP4/FULL/mode0不变。仍在分布式启动/readiness，metrics拒连不判失败，未有minimum/probe/完整C/R或terminal；不得重派/重启/并行GPU。readonlyobserve001 native SHA5ba59cbce6b7b64bbd23f5e6bf0c30bccd59ff0b67fb76b105e12d92a840728b，local SHAea0f53a38ee68182da501cdbaef3cf2948971da56349d860a3da614412af04c7，69冻结输入无漂移/实际四树matched。下一新readonlylabel002+，只消费原controller。


当前plan054（2026-11-04）：独立admission已实际证明16rank各10/20两次FULL replay并移除hooks；原4072338已成功路径停。当前无profiler计时C API4101596/start651341428，13:14:56新最小回归/16rank graph计数2/5dispatch/原生身份检查通过；完整P16/D1024/C64/N128原生组进行中，R未开始。13:22实际DB稳定指纹257cd9、69输入与四树匹配、保存224条遥测零新增抢占。B16测量1284.935095token/s仅基线，暂无C/R比较、收益保留或新formal gate；32K/4K和最终四场景/anchor仍待。

AD minimum于2026-11-04T13:05:03.889578+00:00通过，native SHA`46ee8c476e104fea0de32371fbefaad210d82aec92a6ef082c7e9a98035bab64`；独立CPU review `/tmp/fw003-admission-final-review-001-result.json` SHA`39039e83491d6025bd518c5328d0ec67bc6e2689a484b86510a76137e7c4f8ee`，复核原生serializer SHA、16rank共64个逻辑step、当前worker集合/五dispatch、严格cache指纹与原API/clients退出，零新模型/服务动作。证明只属于独立AD实例，不能冒充计时C的逐步shape观测或数值reference/完整精度。

新C minimum于2026-11-04T13:14:56.889879+00:00passed，native SHA`0a8f3c8c98443d6eb691d56a5b3ebc24dbc2a05103c89add1017b68e0ab0aeb2`，service SHA`888c1158ed05980fc3e48ba01eb58af4f42ea48cb5cfd20c049b602cb81efe41`、runtime SHA`0f6d75c81af311b1c519ba977155f36b8566822dd85559a88d6558e556184fd1`；相对B nativeidentity仅capture_sizes和launch_args/22两个预冻结路径改变，bootstrap7be/数值源码/DB及其他CLI无例外。当前native4108274/start651394226、supervisor4108262/start651394208均在13:22直接alive/S/完整cmdline匹配。224保存遥测preempt delta0、KV峰96.5124555%、maxrunning20/waiting63，瞬时18running45waiting；不推请求完成数、吞吐或收益。实际mutableDB独立读取27,414,528字节、stat前后稳定且SHA257cd9与冻结基线一致；后续读取沿用003模板，不能只凭静态service指纹证明运行期缓存不变。

新readonly002 native SHA`e5d75d5d5343a60ca97193043f425a23609d23659a17faf6b1861a5e49c89dda`、003 native SHA`28500edd1092d5de924d73e998dd46997c71b1c3b7d423b5e10927a2b9772140`，两label成功不重；下次新004+。原controller1645881/start651270311继续串行完整C→R，尚无group/wholeterminal，不重probe/minimum、不并行GPU。健康等待quiet，本段为过程证据而非新收益通知。


2026-11-04 plan055：完整16K graph bucket B/C/R早期检查点1284.935→1300.849→1282.354token/s，+1.23848%未达原5%，零新增抢占，原生与独立CPU六轮复核一致，fw003不保留。此有效负结果收窄了Decode padding方向，不证明32K零收益或唯一瓶颈；下一步op011长context Indexer querypair仅设计冻结，当前服务为默认bucket/.06，最终四场景/anchor和适用gate未完成。详见模型同案optimize/fw-003.md、op-011.md与state plan055。


plan083：原fw005-model-admission-001已20:33:19停止，实际16请求资源结果全成功/262144input/16384output/零新增抢占，但控制器`owned()`循环用Path覆盖状态字典，导致收尾记账TypeError；旧failed终回执和缺失step不改。新独立CPUreview001（SHA`26d76790607b675f85c79c3f625f6cd0437290e84fb5051f5e36d8fa9fd633b5`）已完整复核raw16、长短配对、16rank双图、真实EngineCore两admitted两deferred及hooks恢复/10clients+host退出；同AD192630/source d0ae/DB257仍idle，无GPU重跑。静态002要求旧success终态而不适用，已superseded，未prepare/派发。新003已冻结同源clean7be B/C/R，C原wide20双图+必要准入是整体bundle，不能单独归因graph收益；先新exactC198/90%/61440/C64原生门禁，再完整16K匹配比较，后32K+4K。当前没有新formal/完整收益或保留结论，最终四+anchor仍未完成。


plan083最新21:00:11UTC：新fw005-piecewise-bcr16-004已20:57:34单次派发host3014840/start662809811（controller SHA`ba9737ed2ce53597500edcf1ede88ca158cc777bce4b66b53190b078e33b2e65`，contract`dcf4bff93600580b200bfbac1b5def7e4d98c736b2453204af9a72641d8edc71`）。新004原生CPUprepare/provenance/alias参数校验通过，prepared SHA`147b34f799caa85de7535214e7b61591bba2dcb0b00d03a322184f3dc7c0c606`，旧003 namespace失败保留。独立CPUclosure之后新冻结比较成功交接路径已精确停AD192630及19进程/remaining空、容器保留，无源切换。当前新B API203626/start662816381 clean7be/mode0/DecodeFULL正常分布式启动；594输入/实际四树d0ae及DB257stable匹配，controller/API完整身份alive。readonly002 native SHA`814bc40ab32314a82d628b1d5c5dd67e89ede9ed91558424bcf8e5d20f06a6f5`。尚无B整组/新Cformal或BCR收益。仅消费原004，不重派/重minimum/并行GPU/抢生命周期；C必须一次新exactC198门禁后fullC，再R原生比较/CPU复核，随后32K+4K，最终四+anchor仍未完成。


22:34:29UTC readonly006：原004 host3014840继续准确alive。完整B于22:07:45原生check_run通过并保留两原轮（runrecord SHA`f698720e354849a583e3566ee6a91057d5ef4fc4ca0e3d8ff440a1cc36918af4`）；这里只消费原生valid回执，未独立消费全部raw或计算收益。B native210423/supervisor210411已退出，原B API203626按有效B后的冻结比较路径22:07:52精确停19/remaining空，非失败自动rollback。当前clean7be C API214176/start663237740，原wide20 FULL_AND_PIECEWISE/保留Decode FULL；22:19:04 freshminimum passed/all16bootgraph2+移除counter/7dispatch，身份只预冻结compilation_config及CLI JSONtoken变化。C service SHA`6f0627d684765ce6f4ce29766fb14489103cdf36a74705e90861a7622af0ef58`/runtime`f07f2e46516279995d710394986cac18fc608813986e4d53bfc624e9cb1a5944`/minimum`0798657b437693ae47f831d16d629846b8be0bdb6dd83236b6a133aca0c27d95`。原一次exactC198正式精度已22:19:13开始，evaluator native25674/start663298972、supervisor25668/start663298964准确alive；395保存2秒行新增抢占0，3running/61waiting仅资源遥测不是完成题数/分数。尚无新score/gate/fullC/R或wholeBCR，不继承旧185、不抢精度/模型生命周期。594输入/实际四树d0ae/DB257stable及B-C startup prefix SHA通过；observe006 SHA`625ede625f51085f55c1200a410df2ea7c1d75a03f2d04e0fd3637faa5b87371`。下一唯一007+，仅原控制器在新gate有效后接完整C/R比较，再32K+4K，最终四+anchor未完成。


23:07:04UTC readonly007：原004 controller3014840/start662809811、clean7be双图C API214176/start663237740及evaluator正式精度native25674/start663298972、supervisor25668/start663298964均准确alive/S/完整命令匹配。594固定输入/实际四树d0ae/actualDB257stable及B-C startup prefix SHA通过；原一次exactC198正式评测仍在运行，1226保存2秒行新增抢占0、KV采样峰26.31579%，3running61waiting仅资源遥测，不是完成题数/分数或收益。B完整原生valid与准确退出事实不变，尚无新formal-finished/gate/fullC/R/wholeBCR。不重B/门禁/精度请求、不争原控制器生命周期，下一唯一observer008+；只有原新门禁有效后接完整C/R比较，再32K+4K，最终四场景+anchor未完成。native observer007 SHA`eea8c5a71d4f35f0583f752b6447457d88172459ee137cd1582248adf1827a26`。


23:34:21UTC readonly008：原004 controller3014840/start662809811、双图C API214176/start663237740和evaluator正式精度native25674/start663298972、supervisor25668/start663298964仍准确alive/S/完整命令匹配。594冻结输入、实际四树d0ae、actualDB257stable和B-C启动前缀SHA均通过。原一次exactC198正式评测继续，1923保存2秒行新增抢占0/KV采样峰26.31579%，当前3running61waiting只作过程资源遥测，不作完成题数/分数/吞吐。没有新formal-finished/gate/fullC/R/wholeBCR；有效完整B保留不重跑，不发新精度或并行GPU请求，不争控制器生命周期。native observer008 SHA`652204507c2a17b066ddb7c02932c87b5ca44ff5c11818af9f65aa4975b66a22`。下一唯一observer009+；新门禁有效后原控制器接完整C/R比较，之后32K+4K，最终四场景+anchor仍未完成。


23:38:02UTC readonly009（用户询问当前精度进度）：原004 controller3014840、C API214176及evaluator native25674/supervisor25668准确alive，594输入/四树d0ae/actualDB257stable/B-C startup prefix SHA继续匹配。新只读核对当前formal原生frozen-inputs绑定唯一run `588e5bce147a4cde81a660155729fa26`，包装日志与原lm_eval.log两者Requesting API进度一致，确认54/198请求完成（27.27%）；这不是答对题数/最终分数或门禁。最新原生进度1:16:54、ETA2:58:12只是可变估计。2017保存2秒遥测新增抢占0，当前3running61waiting仍属资源过程，不作为评测完成数。原始正式评测不重跑；尚无formal-finished/新gate/fullC/R/wholeBCR。native observer009 SHA`9e502753197f17d230ab7d0c5200eb41cf8407734544c85b10685ab4f2e3f6d1`。下一唯一observer010+只保存原生进度前缀摘要，避免收集prompt/response正文；继续原控制器新门禁后完整C/R比较，再32K+4K及四场景+anchor。


2026-11-06 00:04:35UTC readonly010：原004 controller3014840、双图C API214176与原evaluator native25674/supervisor25668完整身份准确alive/S；594冻结输入、实际四树d0ae/DB257stable/B-C启动前缀SHA通过。当前formal唯一run588e5bce两原生日志进度一致76/198请求完成（38.38%），只保存Requesting API前缀、无prompt/response正文；非答对数或最终score。2694保存2秒行新增抢占0，最新3running61waiting属过程遥测。尚无formal-finished/新gate/fullC/R/wholeBCR，保留原完整有效B、不重任何模型请求或生命周期步骤。native observer010 SHA`a0737917f0a423b62c01e0f5e07a3c5b00246b7595e4d3ef4f8c98ac05d3a110`。下一唯一observer011+沿用010精简模板；原新门禁有效后继续C/R完整比较，再32K+4K，最终四场景+anchor未完成。


2026-11-06 01:15:01UTC readonly011：原004 controller3014840、双图C API214176及evaluator native25674/supervisor25668均完整身份准确alive/S；594输入/实际四树d0ae/actualDB257stable/B-C startup prefix SHA匹配。原formal唯一run588e5bce的两原生日志已确认97/198请求完成（48.99%），不是答对题数/最终score；只保留进度前缀。4492保存2秒行新增抢占0，当前3running61waiting仍属过程遥测。尚无formal-finished/新gate/fullC/R/wholeBCR，不重原有效完整B或任何请求/门禁，不争控制器生命周期。native observer011 SHA`c8da44da260f48cc76aa55389c4f56efcb36d8c76e24219c744674d0c2e2f410`。下一唯一observer012+；原门禁有效后接完整C/R比较，再32K+4K，最终四场景+anchor未完成。


2026-11-06 01:52:10UTC readonly012：原004 controller3014840、双图C API214176及evaluator native25674/supervisor25668均完整身份准确alive/S；594输入/实际四树d0ae/actualDB257stable/B-C startup prefix SHA匹配。原formal唯一run588e5bce的两原生日志已确认125/198请求完成（63.13%），不是答对题数/最终score；只保留进度前缀。5440保存2秒行新增抢占0，当前3running61waiting仍属过程遥测。尚无formal-finished/新gate/fullC/R/wholeBCR，不重原有效完整B或任何请求/门禁，不争控制器生命周期。native observer012 SHA`767f19819ccf7ce6306f356695c3bd23139a6f0333e8df88dbd8adcf196b63bf`。下一唯一observer013+；原门禁有效后接完整C/R比较，再32K+4K，最终四场景+anchor未完成。


2026-11-06 02:19:49UTC readonly013：原004 controller3014840、双图C API214176及evaluator native25674/supervisor25668均完整身份准确alive/S；594输入/实际四树d0ae/actualDB257stable/B-C startup prefix SHA匹配。原formal唯一run588e5bce的两原生日志已确认144/198请求完成（72.73%），不是答对题数/最终score；只保留进度前缀。6146保存2秒行新增抢占0，当前3running50waiting仍属过程遥测。尚无formal-finished/新gate/fullC/R/wholeBCR，不重原有效完整B或任何请求/门禁，不争控制器生命周期。native observer013 SHA`ec9ff3fe3287b48a91a3f70339bcbdfd3fd541b5ba6614a74809ddc421da6f3e`。下一唯一observer014+；原控制器仍按冻结协议等待门禁后接完整C/R；本轮prefixOFF证据不冒充符合新版prefixON规则，新正式/最终晋级前须按已记录规范差异补齐；32K+4K及最终四场景+anchor未完成。


2026-11-06 02:49:32UTC readonly014：原004 controller3014840、双图C API214176及evaluator native25674/supervisor25668均完整身份准确alive/S；594输入/实际四树d0ae/actualDB257stable/B-C startup prefix SHA匹配。原formal唯一run588e5bce的两原生日志已确认159/198请求完成（80.30%），不是答对题数/最终score；只保留进度前缀。6904保存2秒行新增抢占0，当前3running35waiting仍属过程遥测。尚无formal-finished/新gate/fullC/R/wholeBCR，不重原有效完整B或任何请求/门禁，不争控制器生命周期。native observer014 SHA`d17fb4cbd1f4813bc194fb7b9340bcd6273aadbdad590bc2dcf71aa3bf1ba8af`。下一唯一observer015+；原控制器仍按冻结协议等待门禁后接完整C/R；本轮prefixOFF证据不冒充符合新版prefixON规则，新正式/最终晋级前须按已记录规范差异补齐；32K+4K及最终四场景+anchor未完成。


2026-11-06 03:19:31UTC readonly015：原004 controller3014840、双图C API214176及evaluator native25674/supervisor25668均完整身份准确alive/S；594输入/实际四树d0ae/actualDB257stable/B-C startup prefix SHA匹配。原formal唯一run588e5bce的两原生日志已确认185/198请求完成（93.43%），不是答对题数/最终score；只保留进度前缀。7670保存2秒行新增抢占0，当前3running10waiting仍属过程遥测。尚无formal-finished/新gate/fullC/R/wholeBCR，不重原有效完整B或任何请求/门禁，不争控制器生命周期。native observer015 SHA`94e5d5f393573e7d9254590e9f28d72f7649b01b260d21a80543aa2fc60ae60c`。下一唯一observer016+；原控制器仍按冻结协议等待门禁后接完整C/R；本轮prefixOFF证据不冒充符合新版prefixON规则，新正式/最终晋级前须按已记录规范差异补齐；32K+4K及最终四场景+anchor未完成。


2026-11-06 03:50:00UTC readonly016：原一次exactC精度于03:32:56UTC完成198题，score183/198=92.424242%≥90%，原生issue/check通过；新CPU-only review001重验原冻结validator及594输入/terminal/gate/service/runrecord SHA通过，未新请求或重签门禁。原evaluator25674/25668准确退出。此轮实际prefixOFF，结果仅按原冻结协议有效，不冒充新版prefixON要求，新正式/最终晋级前仍须按已记录规范补齐。原004 controller3014840与C API214176继续准确alive，完整P16384D1024C64N128候选组03:33:03启动，native270387/start665182669、supervisor270375/start665182650准确alive；503保存2秒行新增preempt0，11running53waiting仅过程遥测。594输入/实际四树d0ae/DB257stable/B-C startup prefix SHA匹配；无C组终态/R/wholeBCR，不能报吞吐收益或保留。formal terminal SHA`cc95096e5d22c9d2edd1480e576b64e800af36e7ca6205d38195037d05a3a878`，gate SHA`aa4f6c1692e934d7a684e79d82d510bac914aff72e2dba93b2d961e1736bcfdc`，CPUreview SHA`2f9aff70ec5d90c3ab4492ae5f52337b2c31fed4d81a8233c472848b2338fa02`，observer016 SHA`86295cd54f4b65b404ef3a128d1be645b7eebda99b6b72c57d7cf84673028028`。继续原C→R比较，不复派B/精度/门禁；下一唯一observer017+，32K+4K/最终四场景+anchor仍未完成。


2026-11-06 04:07:55UTC readonly017（用户询问完整16K实际收益）：原004 host3014840/C API214176/native270387与supervisor270375仍准确alive/S；594输入/四树d0ae/DB257stable/runtime前缀匹配。C从03:33:03启动，当前第一完整warm轮尚无r1原始结果/组runrecord，未开始R、无whole比较；1033保存2秒行新增preempt0，7running0waiting仅过程遥测。B两完整轮有效闭合并保留，不重跑。当前不能确认FULL_AND_PIECEWISE吞吐提升或给加速比；最终对比还包含output-aware admission及图内存占用带来的KV成本，不归为纯开关独立效应。observer017 SHA`a873c24105486b5d8a814c1342260132e47e45435b5f879aa08d7f325e85ff4f`，下一唯一018+。原OFF精度92.4242%已复核，不冒充新版ON规范验收。


2026-11-06 04:14UTC用户明确“先停一下，我来跑完整端到端测试”：已暂停hy4 heartbeat（保留30分钟配置但状态PAUSED），精确冻结/终止原004 host3014840，随后原private helper停止candidate native270387/supervisor270375及准确所属组，remaining为空；7组原client身份均已退出。独立只读verify001确认host原进程退出，C API214176/start663237740仍原FULL_AND_PIECEWISE/DecodeFULL/.06/prefixOFF/no-profiler，8011服务保留，running=waiting=0。未停API/容器，未回退或改源码，原B及92.4242%旧协议精度证据保留；C为用户中断incomplete，非性能失败/完成或收益。后续不自动派发、切服务、恢复heartbeat或重旧label；等用户明确恢复并核验人工结果。handoff native SHA`3b6a656221c4a0c1f2d27e0536953b662c4c839a180570d4f3660da135c0350e`，verify SHA`275f0e5a08285b7d88a1d487321269af5c40abc636d2aae05a6e4188624d93c4`。
