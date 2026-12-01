# p4k-entry-001 — P4K 场景入口与阶段基线

mode=baseline，当前为prepared/not_run。父目标P4096/D1024/C64/N128。P1K正式通过后，入口使用已保留op001+op002+op004+op005+eng001finalstyle；不同于未优化原始anchor，不挪用P1K改善率。

依赖p1k-retained-001新实例最小回归及原生精度rebind。先完成native dry验证，再串行Mixed P4096/D1024/C64/N128、Prefill P4096/D1/C64/N64、Decode P4096/D256/C64/N64。Prefill减少输出/请求，Decode减少输出/请求但保留prompt/KV；只能与各自同配置未来baseline/candidate比较，不把专项吞吐同父目标混比。三个阶段均包含客户端网络、排队、调度残余，Decode也含初始Prefill，非纯设备时间。

4warm+全部3measure，最后3warm总吞吐spread<=10%，measurespread<=10%，每轮1800秒，独立1实例；保留全部轮。固定temperature0/ignoreEOS/range0、base seed42按原生case/轮派生；prefixoff/TP16/budget2048/FULL_DECODE_ONLY/无Profiler，既有prewarm-shapes-v3后仍按各场景原生4warm准入，冷启动不作为目标。首个失败/不稳定/超时即停并保留证据，不追分重跑、不改门槛。

未来同配置checkpoint预冻总吞吐>=+5%、p99 TTFT/TPOT/ITL回退<=10%（Prefill仅TTFT），B/R漂移<=10%；当前仅baseline，不签发gain/正式完成。阶段证据不足再有界profile，不凭旧prof002直接改MoE；不扩大op003guard/budget。脚本/配置及SHA见state.prepared_files，产物留R。

06:31当前候选新实例minimum/rebind已通过；已保存准备/派发命令和SHA，单次准备控制器正在原生gate-check、全树核对及三阶段dry-run，成功后才派发。尚不能把prepared当性能完成。

06:31:54原生预检全通过后正式派发baseline（performance_only）；prepared SHA dbb9a4479f8e057012f02e60f33b9d364b70b95216cacab4dd17900131fa473b，dispatch SHA3aeba98c8d0fc4c487e720df1a7eaf8088362ae23f5fee66fb16e979d197012c，started SHA2f04fd79b39a56dbadddb647b9bacdf8b1a3dc029dcd2313c2e619780892e2b3，input SHAs表SHA95cd539c349e1fa82c8894a8d740c133f8dc74b6fe90fec58e0c76abbf5b495f。三个原生dry均7轮、seed105003..105009、各自exactshape。06:32:48已有prewarm passed/START mixed，尚无性能完成或改善结论。

用户明确暂停并接管手动端到端测试。heartbeat已PAUSED；先保存hy4-pause-for-user-001.py（SHA c75f35f7d355913e2149048f7ce885c210200b105a115d55457ece3f5b372e78），仅终止已核验controller及容器内benchmark子树，保留8011推理服务、已有轮次与原始证据。当前自动baseline标为人工中断，不自动恢复。

2026-10-28 14:40（Asia/Shanghai）暂停完成：精确测量controller及容器benchmark子树已退出，remaining=[]。推理服务API进程身份未变、未重启，running=0/waiting=0；8011保留供用户手动测试。heartbeat=PAUSED，当前入口baseline为人工中断incomplete，部分产物保留，等待明确恢复。远端回执`R/manifests/p4k-user-pause-001.json`。

## 人工测试后恢复（2026-10-28）

用户明确要求继续优化并允许停止当前手动性能测试。已完成 inventory/connectivity PPU-03。手动服务 max_model_len=65536、移除了任务缓存环境变量；历史100000配置精度gate不能直接绑定。先保存并执行精确客户端停止脚本 `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/manual-takeback-stop-001.py`，SHA `cef295b21e47ea1aa217ef3b47f1c50480d6f41db952e336398d6136ad91b641`，仅停止核对 start_ticks 的测试控制器及其 benchmark 子进程，保持服务。结果CSV和日志保留；随后核验源码/配置并建立新运行记录。

### 65536 新配置接续契约（执行前冻结）

用户明确选择保留 `max_model_len=65536`。当前私有Plugin全树仍为 `38116d1c…`，源容器未改；缓存环境变量继续未设置，默认缓存位于容器私有路径。需新服务最小回归与graph取证；旧100000配置完整精度不能直接rebind。暂不运行198题，当前仅 baseline/performance_only；新配置正式晋级前重新完整精度。

手动CSV所有轮已保留：P4K 841.43/1369.35/1367.60，P16K 671.29/1155.71/1154.88，P32K 941.98/1038.80 token/s（第三轮授权中断）。脚本预先SKIP_FIRST=1，但缺少原生逐轮JSON和身份绑定，因此仅用作诊断观察，不移作正式结果。矩阵结束时累计抢占24次，不能归因到P4K单独场景。

新run `p4k65536-entry-001` 串行 Prefill P4096/D1/C64/N64 → Decode P4096/D256/C64/N64 → Mixed P4096/D64/C64/N64，均4warm+全3measure，稳态最后3warm spread≤10%，每轮1800s。父目标仍P4096/D1024/C64/N128，缩短输出/请求仅为快速定位；本轮不报告相对收益。未来同配置主指标+5%、p99≤10%、B/R≤10%不放宽。

复用原生性能runner、check_run，不改生产源码。新controller先归档手动结果和准确回退命令，精确停止旧8011服务，按65536同配置启动新graph实例，smoke/C8/all16dispatch/graph双replay通过后才测量。脚本和配置SHA详见state.resumed_baseline；异常停止，不自动重试，不覆盖旧结果。

准备派发 `commands/p4k65536-dispatch-001.py` SHA `dca27b4115b32d1d36e9b013fa26843de276a6e2943cdb01416cb3cb0ba33391`，仅一次派发上述新controller；旧所有controller保持结束/取消状态。

14:38:22UTC 新controller已派发，SHA `39091ad385bd6167c8d0568db61d9c848f5fe8c96a2b4d208b56c225fd93e434`；14:39:27UTC 新65536服务首次启动，start receipt SHA `8c4d94af5ea11396c5042e8d81228b841a0c4e74356639561aba0c49986f5216`。启动前16卡各1MiB，普通bind第13次成功。准确停止手动API和首次启动均rc0。当前等待readiness/minimum，不能宣称性能/最小回归通过。用户测试原始证据已归档到 `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/results/manual-handoff-20261028-001`；完整观察receipt SHA `7b9c4da8399eb3987e39f9cf92b88f21cb96f8aa734037e61c05529008184214`。共享heartbeat已ACTIVE，旧暂停与旧服务身份仅留历史。

## 重点场景调整（plan-009）

用户明确优先优化4K与32K。先完成既有4K三阶段基线，不抢占当前任务；随后优先32K长上下文诊断，16K保留回归而暂缓专项调优，最终四场景目录不删减。32K手动输出吞吐28.54/31.48 token/s，长TTFT含排队/调度，整矩阵24次抢占不能直接归因32K。新32K实验先冻结低成本长上下文探针和有界C64压力观测，不盲目重复数小时全矩阵；缩减测试不得替代P32768/D1024/C64/N128最终验证。排名、证伪/停止条件、精度债务和后续Skill见state plan-009。当前14:47UTC服务尚在readiness等待，无失败或性能完成回执；未重启或重复派发。

15:16UTC只读核验：新65536最小回归14:48:22通过，service SHA `a9b3de2432d7ea696ef0b3733cdf00eed30624067c33f4a92a06c39128619f68`，instance `8f5b2b3eb93c22d091b812d6247fe3c82981d6b704a8b8716e984235e326cf1e`；minimum receipt SHA `eea7c80e5182ffcab1a53db8ea125dc3e5d5ebd50624ce284d6687fd9e28cf2b`。Prefill P4096/D1/C64/N64原生7轮完整并再次check_run通过，三轮总吞吐2288.246397/2288.218780/2288.137103 token/s，中位2288.218780；全部64/64零失败，输入262144/output64 token。p99 TTFT三轮113441.777/113448.102/113446.966ms，是客户端代理。run SHA `9a8c2f0852cab675633375e0606b197c50617124e9dfa16b87b00ce4680724de`，全部轮已写state。Decode运行中，Mixed尚未开始；同一控制器继续，无新任务或重启。瞬时running15/waiting49/KV16.71%/累计preemption0仅为观察，不能据此签发瓶颈或收益结论。当前仍无65536完整精度gate。

15:41:56UTC：Prefill和Decode均原生只读check_run通过。Decode P4096/D256/C64/N64三轮总吞吐1894.649631/1897.421650/1896.207842 token/s，中位1896.207842；输出吞吐中位111.541638 token/s，全部64/64零失败、input262144/output16384。p99 TTFT中位118391.076ms、TPOT515.986ms、ITL1139.027ms，均客户端代理，包含初始prefill及调度干扰。run SHA `f51a04a6ac3a415853a41522d81e785e0c13b390e7680c937ff7fbacf65736cc`，全部4warm+3measure已写state。Mixed已产生4份warmup validation，尚无最终run-record/cycle finished；同一控制器继续，无重启或额外评测。此刻累计preemption0，KV瞬时36.73%，不据单次观察排除32K压力或给出瓶颈归因。

三phase于15:48:01UTC全部完成，16:12再次原生重验passed。Mixed三轮2148.633469/2150.472648/2147.001200 token/s，中位2148.633469；output33.055900token/s；p99TTFT117960.693ms/TPOT918.789ms/ITL1142.537ms，全部64/64零失败。Mixed runSHA5376b65afce6aaa4258de5989778d3033373e2be7557b3ec967f057dae0c09aa；cycleSHAc80525a012338142dad116eef938e3e97545b272ae6835477e7e12410e56a522，measureSHAbf0e69d3ab3f70ca002f4618aada8d7386fdbc26cc46428e5e0613cbd92e82fc。当前idle且累计preemption0，不能据此排除32K压力。plan010按新证据准备p32k-diag-001：小并发三阶段与有界C64压力；4K较大ITL尾部支持进一步检查阶段干扰，未证明具体算子热点，不计算跨D加速比。
