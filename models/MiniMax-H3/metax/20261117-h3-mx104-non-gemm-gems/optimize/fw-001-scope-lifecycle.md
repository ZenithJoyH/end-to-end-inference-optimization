# fw-001：请求级接入与生命周期优化

最新状态：已纳入opt003获益组合并保留健康实验服务；新B/C/R三测中位数52.5886/51.7143/53.0694秒，组合相对B耗时降低1.6626%。单点E2E贡献未消融，正式媒体质量未验。详见[完整整模对照](perf-003-before-after.md)。以下保留原始分配及阶段记录。

状态：assigned，延续同一H3优化案例，用户本轮明确要求实施优化。主指标为固定原生redball/seed42、544×960/F124/29步/24fps/C1、DiT TP4SP2/textTP8的稳态整模延迟；历史B53.115/R52.701秒仅参考，候选晋级需同条件新基线/回退。Linear/GEMM、权重、tokenizer、vendor Attention及失败数值/功能域不变。H3不是文本LLM，正式画质/音质标准未提供，原生最小回归及诊断性能不能宣称正式验收。

方向：framework。父实现safe dense da209a53及backends27071884，历史C不稳定已拒绝。假设为torch-only仍dispatch、request-local closure签名缓存保留引用与广域Mode/重复遍历带来额外成本；静态路径不等于根因。

执行分配：/root/h3_environment为唯一环境/生命周期/整模流量执行者，并负责本方向实现与CPU反证。输入feasibility-002报告、perf001受保护manifest及恢复/lease协议；产出精确preflight、私有Plugin候选、单变量CPU对照/weakref与恢复证明、patch、原生部署/请求回执。初始局部实现预算35分钟、环境预检/资源交接10分钟；整体本轮初预算120分钟，按实质进展复盘，不机械终止运行任务。

先核目标mx-104/原源容器minimaxH3仍保留、优化容器minimaxH3-gems-20261117、当前精确service PID/startticks/argv/cgroup/queue、镜像谱系与挂载，真实导入/源hash/依赖及磁盘权限、dsh入口和资源占用。复用当前任务私有容器，不修改共享或源容器。当前任务R服务允许精确停止以释放全部GPU供局部并行；原源容器/init不动，禁止停止未知任务。新命令执行前归档到原远程case的commands，唯一opt003 run子目录；使用用户指定原根，不新增挂载。

私有源码候选分别放/opt/h3-nongemm/opt003/{scope,silu,norm-rope}，FGV各自私有副本，缓存/结果分开，不改变default editable或原库。确认8卡释放且无无关负载后先给op005物理0、op006物理1，各自独占测量；CPU/内存/磁盘准备也须检查争用。只授权mx-104，无其他Host可迁移；2–7可作为同Host替代卡，若实际不可用记录占用/准备成本和释放条件。

本方向先CPU独立fixture证明torch-only真正旁路、scope恢复、弱引用/缓存边界；各修正保留单变量证据后组合。不得以全局cache_clear或改数值掩盖问题。可另交仅owned module的lean配置变体，关广域pointwise Mode以核接入成本；未测单项贡献unknown。纯代码对照期间不得并发整模占用op005/006测量卡。整模待局部阶段完成/资源交还后由唯一执行者串行运行。

整模同原生API/v2安全取件，不复制完整env/未知目录；非敏感数字/状态/媒体/Profile派生与原件SHA可回收。第一请求前保存冻结契约，目标steady-state；每role固定2次预热+3次测量，B/C/R同规则，预热900s/测量600s/poll0.2s/CV≤5%/B-Rmedian漂移≤10%，所有measured保留。较perf001预热增加是测前统一新契约，不追改历史或见慢值剔除。每个tile不跑整模，入选批次最小回归/适用质量触发后才测组合。当前单样本仅诊断，不自行宣布正式精度或性能达标。

工程约束：Plugin规范A1–A4/B1–B4/C1–C4/D/E/F适用条款，执行者按任务读具体正文。框架不新增数值kernel，任何执行后异常直接抛出。dsh headless显式danger-full-access/approval-policy never，有界恢复至多2次、确认旧任务终态后才回退内置执行者。主仅规则/记录/最小预检/审实际diff和原件/协调（5.5例外1/2/3/4/5），不实现控制或业务脚本。

### 环境准入回执

run-id `opt003-20261117T140639Z`。fresh source e081/target1480、R9成员startticks/argv/cgroup及queue0、FGVaf clean/defaultsafe未变；Host160CPU/load8.1/约814GiB内存可用/1.37TiB盘，由执行者原生预检报告，未将历史PID当新live核验。主已审原挂载fail、转换ledger与canonicaldiff：原validator仅因source缺省BindOptions={}与target显式Propagation=rprivate报5missing/5extra；5项effective Source/Dest/RW/rprivate逐项相同，表SHA7d0447b18d8aab8cb918b01cbd3b9d3cc0a9e697e19413090f94f290a679b2da，其余option/subpath/Extra字段均无差异。

未改checker/真实容器，只有新只读输入副本将缺省传播声明补为记录中的effective值；原failed保留，转换ledger SHAaaa64786690e5a79d326918b08e6a6507ed75bb6c1646d54fd533675a3e53f40，现成validator canonical输入passed。主接受语义等价规范化，仍要求独立image lineage与当前精确服务身份通过后方可停R/移交GPU。三份最小回执在`/private/tmp/h3-opt003/env/mount-{diff.json,canonical-transform.json,diff-canonical.json}`。

状态：环境最小核验完成，精确stop/lease与局部实现进行中。成功条件为CPU接入/生命周期正确，整模多请求稳定、候选不因框架浪费回退；真正超过原路径需新同条件整模证据，框架修正不能包装为算子kernel收益。

14:15:52 UTC原生checkpoint确认R9身份全部absent、target仅sleep、native无GPU进程，每卡free64678MiB。snapshot镜像c646…的parent1e73934a…与sourceimage精确相等，lineage独立核验通过。原stop控制已发送信号，但后置旧onlysleep guard失败；保留失败，后续只读检查并从已停止checkpoint继续，未重复发信号。source/target init957054/979605保留。

资源已交：物理0 lease归op005、物理1归op006，2–7空闲由coordinator持有作备选；同Host160CPU/load0.36、MemAvailable1032108240KiB。主授op005首个短计时slot，op006开发/数值/JIT可并行，实际测量错峰，首批结束即交slot而非等待整方向验收；整模须局部卡归还后统一独占。检查/恢复回执`results/opt003-20261117T140639Z/release-summary.json`，本地env同名，主已核原件。
