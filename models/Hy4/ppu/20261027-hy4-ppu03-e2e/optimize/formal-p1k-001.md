# formal-p1k-001：P1K中间正式性能对照

mode=formal，lifecycle=intermediate-single-target。仅P1024/D1024/C64/N128、finite batch、无Profiler、prefix cache关闭。当前组合op001+op002+op004+op005+eng001已由同实例完整参考94.444444% gate通过。保留其他三个正式目标为pending。

比较变量仅Plugin源码，原始P1K入口取op001-baseline-001的稳定身份（6c11ecde…），当前finalstyle38116d1c…；已只读验证其余稳定字段相同。新基线和回退必须恢复同一原始树并现场核验；旧manifest仅冻结身份，不替代新测量。

预冻结：总token吞吐至少+5%，p99 TTFT/TPOT/ITL不回退超过10%；每角色2独立服务实例，每实例4warm+全部3measure，末3warmspread<=10%，测量/实例spread<=10%，B/R漂移<=10%。每轮timeout1800s；失败或未稳态保存全部结果，不丢慢轮/放宽门槛。阶段证据取同一正式Mixed的TTFT及TPOT/ITL客户端代理，包含网络、排队、调度和阶段干扰，不冒充纯设备时间；已有短Prefill/Decode BCR仅供上下文。

预定顺序C1（当前已有精度gate的冻结实例）→B1→B2→C2→R1→R2。先使用当前实例避免仅为开测重启，第二候选由独立基线与回退包围；所有6实例使用完全相同冻结契约。C2必须原生rebind，不能沿用旧实例gate。当前只准备并启动C1；其他角色不得在它未完成时并发启动。

原生工具tools-reference-v3-diag005（仅空生成参数元数据兼容修复，模型代码和性能工具不变）。测量前final_acceptance prepare冻结project_scope，candidate dry-run检查exact gate。最后收齐所有新B/C/R并原生compare和project acceptance，passed才允许P4K。不能把单候选结果或原点百分比加乘当累计增益。

22:33:21UTC candidate001已唯一派发，started回执存在，原生dry-run scope=formal_candidate通过；当前仍eng001s-frozen-001准确绑定实例。plan SHAcaf6c6ed67b67c33bf4f899e884268637dc3fac6ee777040d2035a2c74baecb5，comparison SHAb005e75f8163d258b5aec79a8b9eb7f5f1e3a0c29c0ef578d013e21543da58eb，controller SHAfe400eba88ad199764bab7c830eeec107d94a71380ca2abd4c64ec6dd777874a。其余5实例未启动；先只读跟进该run，完整后原生check_run，不能宣布P1K完成。

2026-10-27 22:55:29UTC只读跟进：唯一candidate001正常执行，4份预热原生结果已出现，每轮128/128成功且failed=0；前三轮validation存在，第4轮刚写出原始结果，尚不推断稳态准入最终通过。预热总吞吐依次860.8685/941.9487/947.7158/949.1935 token/s，全部保留且不作为正式测量或累计收益。低开销观测16卡利用率100%、运行请求64、等待0、preemption0；控制器完成回执/run-record尚未生成。未启动其他角色或修改服务，继续等待本次全部3测量轮。

23:25UTC原生check_run通过C1全部4warm+3measure；三测量轮总吞吐946.3701267/943.1590695/941.7863698 token/s，中位943.1590695；每轮128/128且失败0，输入/输出各131072tokens。run-record SHA6c26094dd261e2ae77651bfca084880d08e708b2d3b66974e8b9542f17632804，finished SHA1a2cc784d7b86044dcaf3b5407157b6207a57ce267a45adbea1188578b2ddb16；准确gate绑定仍有效。准备新的完整树guard切换：原始6c11…→当前38116…仅私有Plugin差异归档，所有新增文件可精确移除/恢复，不复用旧role结果。其余5实例尚未测，无累计改善结论。

完整13文件差异已归档，prepared SHA8443cac0b67e4e5284540e786c4ad9ae0aee295e0850505e6a803bc671483931；源树未变。准备p1k-baselines串行控制器：重验C1、精确停当前实例、全树guard恢复原始，再B1→原生校验→精确停B1→B2→原生校验。每实例新smoke/C8/16rankgraph>=2replay和现场完整稳定身份，沿同一4warm+3measure契约；结束留B2等待C2，失败保留证据不重试。准确调用/SHA先保存，候选同源码可按归档恢复及原生rebind。

23:29:32UTC原控制器已准确停止C1并恢复全树anchor6c11…，switch SHA f0bff91996a0e02107cca6c33dc8c06a89cbfc6b18b45489d338e800d22509ec；但首个baseline启动在plain socket.bind阶段EADDRINUSE，未写launcher/start receipt，未启动新服务或性能请求。失败receipt SHA55dc876b7ce7ced496da5115703a0e1a3befd6da794fb7dc8848327f52b51db3保留。后续ss无LISTEN、16卡各1MiB无进程；疑似退出后socket未释放，未宣称捕获TIME_WAIT。准备v2仅接续首次启动，前置最多180s普通bind等待，不改socket选项/安全检查；B2启动同样等待。精度及C1测量证据不受影响，不重停/重复切换。

### 2026-10-27 23:34 UTC：原始基线恢复启动

C1 全部四轮预热和三轮测量经 v3 原生 check_run 通过；三轮总吞吐 946.370127、943.159069、941.786370 token/s，中位 943.159069 token/s。每轮 128/128 成功、零失败，尚无配套原始基线/回退结论。

旧控制器在准确停止 C1、全树恢复 anchor 后，首次服务启动的普通 socket bind 报 EADDRINUSE；当时尚未创建 launcher 或启动服务。旧失败回执完整保留。后续无监听且设备已释放，短暂 socket 释放是推测，未直接捕获 TIME_WAIT。v2 只接续未完成启动，普通 bind 检查首次通过，没有设置 SO_REUSEADDR 或削弱前置。B1 于 23:34:25.897 UTC 首次启动，启动前 16 卡均 1 MiB。

唯一活动控制器 `commands/p1k-baselines-v2.py`，SHA `d55ce64319f4d2915e447ca4bb334eaf2f170779dbafa8ba140f613bdb87c5d2`；dispatch 回执 SHA `50b9b33f1e44cd085c636a6bd13f58725a6cae2d4d25ec8e062e1f1ef6b6cb71`；B1 start 回执 SHA `8c9c36f92f486c0bdda01c96004f0538de0a69303659f88a39a942bf9d1ae368`。控制器顺序完成 B1、B2 新实例及独立测量后停止在 B2；C2/rebind/R1/R2 尚未启动。全部路径相对远端案例根，逐项脚本、完整树、回执 SHA 已记录在 state。

目前运行的是未优化 anchor，已通过 94.44% 完整参考精度的最终组合仍为逻辑保留候选；原精度实例已准确停止，新 C2 需要原生 rebind。未完成六实例对照前，不报告累计收益或 P1K 完成。

2026-10-27 23:55:36 UTC 只读跟进：B1 新服务身份 `0cfc95df3a1b94d044c83d94dd2c3ad1b6f10376529b218d4d74eed40c7ee515`，service SHA `53f08d07431be22a5feb3927650efa4910ca204fb54bc33218aceddd18d75cbf`；完整 anchor 树、冻结稳定身份、smoke/C8/16rank graph 两次 replay 最小回归通过，review SHA `aa131bc42d8e95e55a64f372219c0431cfafeca5d1996667742c3bd6fec702d6`。固定 shape 预热结束，原生首轮 warmup 128/128 成功、0 失败、570.141542 秒、459.787580 token/s，validation valid；该轮仅为预热，不用于正式收益比较。当前请求 running53/waiting11、preemption0，唯一 v2 控制器仍存活，B1 总回执/run-record 未生成，B2 尚待串行接续。本次未启动新任务、改源码或重启服务。

### 2026-10-28 01:14 UTC：B1 完成，B2 测量中

B1 于 00:54:06 UTC 完成，v3 原生 check_run 再次只读核验通过全部 4warm+3measure。三轮测量总吞吐 461.131051、459.903788、460.656256 token/s，中位 460.656256；全部每轮 128/128、零失败、输入与输出各 131072 token，四轮预热和所有延迟指标保留在 state。run-record SHA `866830afbac8ea06607a8acd45a237393d7428b43edf45738093c9e02e81d105`，controller receipt SHA `b6560701acb9860e70f579dd624775410dd0d0da6c026e1381f559a0182b9a30`。此时 C1 中位为 943.159069 token/s，仍仅各一个实例，不签发正式累计收益。

原 v2 控制器准确停止 B1 并于 00:55:06 UTC 首次启动 B2，未发生新错误。B2 service SHA `7239ea0230ddb7547e67fa58dc239ab257ad85c8dc2b68850ea91d6f8e985043`，instance `63cfed4da29e798c1dc21c360bfea6b2a90aeedbfefc7a0e0e5d1d988b22a65e`；原始 anchor 身份及 smoke/C8/16rank graph 最小回归通过，review SHA `650f1ab3b5a8911d1af637b35abad89a09d63a76a921ee56bb22e2314a8f36d3`。唯一控制器正在 B2 原生测量，观测 running64/waiting0/preemption0；B2 最终回执尚无，C2/rebind/R1/R2 未派发。本轮仅只读核验和记录，没有重复任务或源码变更。

2026-10-28 01:47:01 UTC 只读核验：B2 四轮 warmup 均原生 validation valid、128/128 成功、零失败。总吞吐依次 460.502276、462.583446、461.037528、460.547359 token/s，全部保留；这些仍是预热数据，不计正式收益。现有原生测量继续运行，running64/waiting0/preemption0，无完成回执或 run-record。本次只更新记录，未启动新任务、重启或修改源码。

2026-10-28 02:17 UTC：B2及串行基线控制器已02:14:34结束，B1/B2全轮原生 check_run 均重验通过，全部实际数值/回执写入state。准备独立剩余角色控制器：准确停B2、全树恢复同一最终候选，C2新实例固定数值smoke/C8/16rank dispatch与capture双replay，原生schema4 rebind（沿用真实94.44%分数，不发送新198题），新UUID/run-id测量；之后全树恢复原始R1/R2各独立测量。运行证据另存派生runtime/service并引用原生raw取证，保留原文件不改写，process/graph事实沿用实际新实例记录。任一步失败保留证据且不自动重试，比较/正式验收仍待全部六实例完成。脚本及SHA在state，执行前先归档远端commands。

02:23:29 UTC：唯一剩余控制器已02:20:58派发，准确停B2、恢复完整候选树均rc0；C2在普通bind等待约60秒后于02:22:05首次启动，16卡启动前各1MiB。start SHA `29414033ae7023619d3b9c1d76c306e50a905469eac757e87249eb23bb1abbed`，launcher SHA `0aa8e4d7ef6546e281f0d88753b7b3c54edfa166fe4e549ec91d80f58171e690`。当前仅启动确认，尚待readiness/新实例minimum/schema4 rebind/正式测量；不能把启动当精度或性能通过。旧基线控制器已完整结束，不再启动。

2026-10-28 02:47 UTC：C2 新实例 `3105d2ef8186e8494a7b037bb2bd28d364fa7a6446c291f7bba39da72db1206c` 的 fixed数值smoke/C8、16rank标准dispatch/capture双replay和稳定源码配置验证通过。原生 schema4 rebind 与 check 均 rc0，随后再次只读 check PASS；gate SHA `b0704c1370eb17d35172042566dedc15d6e75bd65b0752e87008d22d866c6530`，service SHA `be6b270f67fadb7ed79c21512aa638bddef9138dc0d2194b07bdedcc359b93c4`，evidence SHA `f42649b8e3ea706c935e02fb027aaa6ac333ecc5dfdf0ea0b030e44b3b945637`。这是原 94.44% 精度结果的有效新实例绑定，evaluation_reused=true，未新增198题请求。原始raw service/runtime均保留，派生runtime引用原始证据。

C2 原生 dry-run/shape预热已成功，前两轮warmup各128/128零失败、validation valid，总吞吐946.170761、947.228246 token/s；仅预热，不作正式结果。总回执/run-record尚未生成，唯一rest控制器继续测量，R1/R2待串行执行。本次未重启/重复派发或修改源码。

## 2026-10-28 03:17 UTC：C2 完整通过，R1 测量中

C2 于 03:07:18 UTC 完成，v3 原生 check_run 再次通过。4 次 warmup 总吞吐为 946.1707605057301, 947.2282455938156, 953.781234711268, 950.9306996232281 token/s；全部 3 次正式测量为 948.2846837829948, 946.4464918065919, 944.6694892478681 token/s，中位 946.4464918065919 token/s。每轮 128/128、0 失败、输入和输出各 131072 token；完整轮次及所有 p99 保存在 state.yml 和原生 run-record。

原生记录：`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/results/perf/p1k-formal-candidate-002-mixed/run-record.json`，SHA `e56bb8e17fb1bb4043676cb7fe355103753a943b17835be889d97dc042a7818f`。C2 总回执 SHA `f862249c473e2454b86c9775fb36ccaee60ac873d666d85b2df903d7bfc436b6`。原生 rebind 沿用同组合 94.44% 精度，没有新增完整参考请求。

原控制器已准确停止 C2（stop SHA `f73d8ae5c6277e42b2c491eb72b202b0023d549bb2e1f6e5f9e7aa33c6842c2a`），完整恢复原始 anchor（switch SHA `de9851e8e7af593926315bb1141697386081ddc3a79ebcd91fc99d1dba1da630`）。R1 于 03:08:19 UTC 首次启动，service SHA `59fedee12cc08001eaa84056ac67f389701c8a037f220af4e85df735d2ee2758`、instance `54e654ffd48415c06b727e59f299b31ca88e7959bcbc44b82db9f573a58edafa`。新 smoke/C8/16rank graph 双 replay 最小回归通过（review SHA `13e5b375d5a9a03bc51c7cc20831a217cf9a1bb2e12d388d2069e8873589f3be`）。当前仅既有 rest 控制器运行 R1；R2 在队列。

当前完成 4/6 独立实例，尚缺两个回退实例及原生比较，不签发累计收益或 P1K 完成结论。逻辑保留优化组合不变，实际临时服务为原始 anchor。

2026-10-28 03:47 UTC 只读跟进：R1 前两轮 warmup 均原生 validation valid、每轮 128/128、零失败，输入输出各 131072 token。原生 stdout 显示总吞吐约 461.43、462.96 token/s（显示值经过舍入，仅预热，不计正式收益）。running64/waiting0/preemption0；当前 rest/R1 完成回执及 R2 启动回执尚无。现有串行控制器继续，未新增任务、源码变化或服务重启；全部正式轮结束后再统一原生校验。

2026-10-28 04:17 UTC 只读跟进：R1 已完成 4warm+首轮 measure，均原生 validation valid、128/128、0失败、输入输出各131072token。warmup 总吞吐为461.4332966924287、462.9636475040518、461.59137452532156、462.3707859479763 token/s；首测量轮461.2873646501163 token/s。全部已完成轮的原始SHA、路径及p99写入state。仍缺两轮及最终run-record；R2未启动。running64/waiting0/preemption0。当前结果不代表完整R1或正式B/C/R已通过，未新增任务、改源码或重启服务。

## 2026-10-28 04:47 UTC：R1 完整通过，R2 测量中

R1 于04:27:34UTC结束，v3原生check_run再次通过全部4warm+3measure。三轮总吞吐461.2873646501163、460.8001386405758、461.15808411820075 token/s，中位461.15808411820075；每轮128/128、0失败、输入输出各131072token。完整预热/测量/p99已写state，原生run-record SHA `d99830a9b414072381c6ef29706ac94086eb405c9f46a14b66696d637d716171`，角色回执SHA `9beb903c9186ee5259cb07f12b11ec272c92413241429d5c62c091c4c9773b34`。

既有控制器04:27:38准确停止R1（stop SHA `c609a482bc27cca2b37bebd809cfc17808241f078f990fffe059f8d4d385af08`），04:28:39首次启动R2；start SHA `555672b6aa20f7fc814827daee1cf67f6ab54ae6a9abebad076c2b6780020114`、launcher SHA `0ae75ead244f51d508973256d07832c4873b1c826d62375b25d1183d25b35147`。R2 service SHA `88bfd0ea1bc047211fe40aeb4fd7954c8ce629e7c8499ce6dc2d366ca83ad50a`、instance `bbf46c250afe738cf2b6546ef63f0f2686c4473f2c0790f677fcc51fa9f3d1db`；新smoke/C8/16rank graph两次replay及原始anchor稳定身份验证通过（review SHA `d637e71afe8fc281c04fcc4187d9dd2d6bcd21a8e04e9f55de337b1ad26f6b94`）。

当前5/6独立实例完整有效，最后R2测量尚未完成，仍不得签发累计正式收益或关闭P1K。控制器结束后留R2，不自动比较或恢复优化服务。原始产物均位于本案例远端manifests与results/perf；本轮未派发新任务。

2026-10-28 05:16:56 UTC 只读跟进：R2 三轮warmup均原生validation valid、128/128、0失败、输入输出各131072token；总吞吐459.9649349132571、461.8939130722465、460.684116926217 token/s。原始轮路径/SHA及p99写入state。running64/waiting0/preemption0，尚无最终回执/run-record；仅预热进度，不作正式结果。现有控制器继续，无新任务或服务/源码变更。

2026-10-28 05:46:59 UTC 只读跟进：R2 已完成4warm+2measure，所有轮原生validation valid、128/128、0失败、输入输出各131072token。两轮测量总吞吐459.9267446985084、460.2917676079066 token/s；完整已完成轮路径/SHA及p99写入state。最后测量轮尚在运行，running64/waiting0/preemption0，最终回执/run-record尚无，不以部分轮作最终比较。本轮重阅本地性能Skill formal及原生项目验收接口，为收齐后比较准备；没有新GPU任务、服务或源码变更。

2026-10-28 06:17 UTC：六个实例全轮原生check_run通过。准备只读原生比较/中间验收控制器 `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/p1k-compare-001.py` SHA `3c1358ac4638ceaaad19e9ccf5119c196a0fa75a4b607f66e2f46b37d975adbc`，精确调用及输入SHA记录state，远端执行前保存；不发送模型请求，不改冻结契约，phase_evidence引用C2同Mixed workload客户端TTFT/TPOT/ITL代理并声明残余成本。

06:20UTC：原生比较与P1K中间验收通过，准备准确停止空闲R2并恢复同一最终候选，新label p1k-retained-001。新脚本/SHA已在state登记，执行前归档commands，使用既有私有完整树切换和精确服务生命周期工具。只做新实例minimum及原生rebind，不重跑完整198或性能；任何失败冻结证据不重试。

## 2026-10-28 06:18 UTC：六实例正式比较通过

原生 v3 重验六份 run-record、24 轮预热与18轮测量全部通过；每轮128/128请求、零失败、输入/输出各131072 token。R2三轮总吞吐459.9267446985084、460.2917676079066、460.0451078429806 token/s，05:48:06控制器结束，未重跑任何成功测量。

| 指标 | Baseline | Candidate | Revert | 改善 |
|---|---:|---:|---:|---:|
| 总吞吐 token/s |460.499972|944.802781|460.601596|105.1689%|
| p99 TTFT ms |32535.950831|21308.438076|32488.603651|34.5080%|
| p99 TPOT ms |273.813295|133.202015|273.658265|51.3530%|
| p99 ITL ms |1006.872579|656.541300|1006.767985|34.7940%|

按每进程三轮中位数、两个进程再取中位数聚合；不是请求全集p99或长期容量。吞吐进程spread B0.0679%、C0.3479%、R0.2416%；稳态、所有延迟与B/R漂移守护均通过，唯一变量/plugin_sha256。TTFT/TPOT/ITL是含网络、排队、调度、阶段干扰的client proxy，不是纯设备时间。

原生comparison：`R/results/p1k-formal-comparison-001.json` SHA `31a88fed2f20e50741da49699c82080b6bae67102380bfa6b574c479ad58b8fb`；intermediate acceptance：`R/results/p1k-intermediate-acceptance-001.json` SHA `c40f373617c05eb31d00f84a8d761fb1b35022663409bce4d536b961443a770e`，两者passed，后者final_acceptance=false。控制回执`manifests/p1k-compare-001-finished.json` SHA `840ebcd7b71ebf6cb16f8a38488b89f1429ec601807103fb58ecf2dd5ab674d0`，输入未变、零新模型请求。

P1K中间正式完成，保留组合并进入P4K。此为未优化原始anchor到最终组合直接实测，未相加/相乘单点收益；不代表其余三场景或最终full验收。plan-008已写state：先完成同一候选新实例minimum/rebind，再冻结P4K入口与三个阶段视图；旧prof002不能用于当前热点排序，不追op003门槛。

06:20恢复控制器已派发，06:20:43精确停R2并恢复最终全树，06:21:43启动p1k-retained-001；截至06:25 minimum/rebind仍pending。只恢复同一候选，不重跑完整198或P1K性能。新脚本/SHA/回执在state的retained_restore_preparation。

06:31只读核验恢复完成：`p1k-retain-finished.json` SHA f8727b9fb4780cec8a97e7844eb8481baa384c7786b53595bfbca62c6626d082；新service SHA9fb4e6651bbdf67f0c9c3dcfbe9b425c86b161f02fe01a7183231ac7ed1a3ff1，instance7d1d64193086f1903ae25134d9be981867c463335ac71833d21d8bf70c0a4fc6；新gate SHAcd43e54a560f9d07ec26b2bfac99f857a5289af14406f4a90ddec7641bff295e。全部最低回归/原生rebind/check passed，未重跑精度或性能。后续P4K入口见[p4k-entry-001](p4k-entry-001.md)。
