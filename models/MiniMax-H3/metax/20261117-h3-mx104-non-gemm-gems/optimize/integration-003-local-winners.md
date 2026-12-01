# integration-003：框架修正与算子优胜批次

最新状态：已纳入opt003获益组合并保留健康实验服务；新B/C/R三测中位数52.5886/51.7143/53.0694秒，组合相对B耗时降低1.6626%。单点E2E贡献未消融，正式媒体质量未验。详见[完整整模对照](perf-003-before-after.md)。以下保留原始分配及阶段记录。

状态：私有组装已分配，不启动服务直至本记录候选冻结/资源交还/可达性复核。延续同case/opt003 run（原容器谱系及挂载不变），执行者/root/h3_environment唯一服务/流量owner；主负责选批次、审实际diff和原件、冻结契约/保留决定。组装与质量工具准备初15分钟；整个cycle120分钟/16:05UTC截止沿原契约，不重置。op005目标pytest与op006final graph可与私有CPU组装并行，整模启动须0/1卡交还且全8卡无无关GPU负载。

父：FWscope-v2（torch-only旁路/闭包缓存生命周期修正，CPU四变体有原件），baseline仍privatebase+SHA5121配置，不把历史53秒混成新基线。C为独立integration-batch-001 Plugin及独立FGV/src，原Gems/af/defaultsafe不改；仅包含通过适用局部验证的实际winner。工程pending不伪报生产就绪。

op005待入选域：DiT BF16[9662,3584] packed stride7168/1与Video FP16[1,1797,8192] stride29442048/16384/1。完整dispatch native .249870618→.193027655ms、.111818314→.075658162ms，ABBA漂移<0.23%、provider CV<0.082%；Refiner20×3584为稳定负优化，必须native。私有vendor解决原generic正负零错误，并按native激活dtype中间舍入；27数值行/6变输入replay已实测。pytest/selector/工具格式检查收尾尚未全齐，待回传；完整call脚本ConfigNone的0样本失败保留，修正沿库真实BenchConfig、同参数重跑没有丢已采样数据。

op006 t6候选：默认row4/W8，原链bitexact及独立reference-v2在原容差内、真实shape两变输入graph通过；完整call native1.864266→1.099557ms（6ABBA，1.69547×），只为该shape链。t1编译不支持、t2舍入布局不同、t3/t4/t5慢分别保留；t6源fdd65a1a…待最终公开API/patch/hash。原独立Torchsum参考v1在baseline同点同误差失败，CPU float32/LLIR证明归约树不同引起1ulp并被BF16边界/RoPE抵消放大；主已审并批准全输入独立显式tree参考v2，阈值不变、旧fail不覆盖、未调用目标helper。

接入可达性是硬门槛：不得为启用QK Norm/RoPE把原use_fused_qkv=False三投影改为一投影；原GEMM/Linear函数及调用计数保持，不能把GEMM融合收益记作本任务。原生QKV_NORM_ROPE_REGISTER入口若仅fused投影内可达，须最窄Plugin shim/原子owned patch，维护原3投影、BF16舍入及unsupported执行前原路；不得复制数值kernel进Plugin、改LightX2V源码或以fallback证明目标命中。主待源码路径和CPU/GPU接线计数证据后再选入；未闭合则该成员pending，SiLU子集可先集成。

广域Pointwise/旧FGV partialRoPE/SDPA/conv/失败融合不加入；实际新FGV API guard以验证shape/dtype/stride/offset/weight/频率契约为界，未支持形状在计算前原路，不执行后重试。新norm/rope保持V、原alias/视图与q/k output契约，q/k eps从实际模块取得并绑定，不硬塞boundary eps。

模型验证：新固定原生契约各B/C/R2warm+3measured（15请求）、900/600s/poll0.2/CV≤5%/B-R漂移≤10%，所有measured保留。先模型最小回归覆盖新路径与必要fallback；高风险新融合的正式媒体质量范围缺失则记formal_quality未验，不能用LLM GPQA或解码sanity冒充正式模型质量。完整源码/源hash/依赖/allocator/编译缓存冻结后才开始；startup/module导入GPU2通过是独立环境证据，不是模型加载/请求通过。

工程：只在任务私有lint-venv可准备repo锁定black24.8/isort5.12/flake87.1，不改conda/SDK/共享安装；公共索引及权限不可用就如实记缺项，不能自动放宽权限或阻止不依赖工具的目标pytest。纯format若改变sourceSHA，需AST等价与最终测试/补丁绑定；实际语义变动补受影响数值/graph/性能，不盲复用旧source gate。主无业务实现或设备实验，仅5.5例外1/3/4/5维护协调与验收。

### 批次入选与测前主审

主选择两项局部winner+FWscope-v2的严格域组合。op005最终vendor8d4dc079…、op006c7d2548…原样合入私有FGV，公共MetaX ops导出并集。新Plugin仅owned DiT `_ff`与videoSwiGLU、非候选形状native；Refiner实例不patch，norm只有原有Gems策略，广域DenseMode不进入。QK入口通过独立registry而不改3投影，原V storage不变。

合并CPU正例/短T5/eps/provider反例各3MM及V同storage通过；合并后GPU2新13项pytest（op0057+op0066 device）全部实际通过，测试/reference与API全来自merged树，两个kernel原SHA一致；不是将原collection冒充运行。原resultSHA2c1ec1f4…，GPU2增量664MiB/reserved492830720B，子进程退出无残留，测试cache与服务fresh cache分开。source保护e081…、target原库/metadata1480…及默认editable/GEMM/Attention精确未变，主已审final-proof原件、Plugin完整diff、两个FGV数值实现和service/request脚本。

仅一条F6日志标签需纠正：MetaX Norm/RoPE入口原GEMS_VLLM改GEMS_METAX，不改kernel或数值路径；执行者已收精确单项修正，保留旧c7d证据并以kernelAST/入口扣除该log后AST等价映射新SHA、静态prefix核验、finalproof/patch/index v2绑定，不重跑不受影响GPU检查。公共导出集合静态比较必须仅新增fused_qk_norm_rope，不因大段格式/引号diff丢其它导出。

测量前统一修订为18请求：每B/C/R先1条最小回归short prompt `A blue ball rolls.`（native CPU tokenizer真实T5/packed19289/local9647），然后仍2条redball目标预热+3条目标测量。三角色同顺序/额外形状，最小回归和预热不进性能样本。原15契约保留，新contract-v3 SHA0c4c0ea2acefc80abe0fd46e3d62514e90aa54dfb8b40690c69e99bc068c1a55；900s回归/预热、600s测量、poll0.2、CV5%/B-R漂移10%/绝对16:05UTC截止不变，尚未有模型请求，不是见数据改轮。

主的批次冻结决定：上述仅日志/导出集合静态证明通过并写新freeze/source manifest后，直接回收0/1 lease并启动B；无需再次等待用户或主确认。C在新fresh cache的短回归/首目标预热前后保存两个target kernel名字与元数据/原SHA；成功请求+registry/config/source条件与新编译路径共同取证，API计数保持unknown，不在测量轮加hook。若C首目标预热后缺目标路径证据须先报主、不能用native fallback当FGV收益。最终保留依同条件B/C/R与实际质量/稳定性决定，局部入选不等于服务retained。

### 独立整模结果复核分配

执行者/root/h3_current_operator_source在本地接收本批次18请求的最小非敏感numeric/status/media/Profile/cache投影及freeze/index，不发请求/启停服务/改候选。输入原native B/C/R契约v3与源绑定，产出各role完整6轮归属、目标3测median/CV/范围、B-R漂移、rank阶段与目标cache证据边界、比较结论。预算原件到齐后10分钟，可先审B与C，和唯一执行者的服务加载/后续测量并行。只复用已有分析方式，不新建通用benchmark/stat框架、不替代主state写入，完整env/大日志原件留远端。未知API次数/持续排他/峰值显存不推定。成功标准为全部已接纳测量保留、完整task/source/时间绑定与客观结论，不能用微测加速比相加作整模收益。

### B完成与C实际路径证据（15:53 UTC）

B全部6轮完成，目标3测52.588612415/52.542939595/52.604911017秒，中位数52.588612415、sample CV0.06110%；不把短回归和warmup放入样本。独立复核者已检查全部轮次归属及8rank×29step完整性，max observed measured poll gap0.228008秒；原record/log远端原件保留，当前仅回收最小numeric投影，完整原件字节本地核验unknown。

C短T5回归64.023916952秒及首T20warmup52.297013747秒媒体sanity通过。fresh cache启动无两个目标kernel；T5后仅packed SiLU；首T20后新增fused QK Norm/RoPE，自动route gate通过。compiled metadata num_warps8/num_stages3/shared32B，TTIR/TTGIR均含4×128tile，绑定row4/W8实际源码。主已审route JSON与constants projection原件，绑定config ba44f45fdd4a0e5084693b247026ae4dac4925b88047516d21b364666c0443a5、source manifest125c628dacb330cce8e3401720ef33f4ca15a617693e66f96eebea30ab8690cd；API次数及各rank逐次命中仍unknown。C和R正式测量未齐，不作收益结论。

### 执行窗口复盘（15:57 UTC）

C和R健康请求/角色加载接近原16:05绝对执行窗口，主已先审`execution-window-proposed.json`（84d23eb2…）及两个controller最小diff（e1c4b7ef…）。批准仅最大执行时间+600秒至16:15 UTC，以双绑定原contract/freeze的独立approved记录传参启用；原冻结字节不改。18请求、工作负载、回归1/预热2/测量3、900/900/600s单请求timeout、poll0.2、CV5%、B-R10%、所有measured保留及源/config身份完全不变。不是根据收益增删样本，也不按内部计时边界截断健康原生请求。R后如胜出，精确Cfinal重启+单条非测smoke预算8分钟，在独立新实例/结果目录记账；须先经BCR结果保留决定，不能混入测量样本。

### C完整结果与阶段交叉检查（16:03 UTC）

独立复核C全部6轮归属/identity/launch/source绑定、每rank29steps、packed规格与媒体解码。三测51.713792976/51.756190866/51.714275798秒，median51.714275798、sample CV0.047054%；相对新B中位数少0.874336617秒（约1.6626%）。server active median减少0.762620秒，逐请求max-rank pipeline的median减少0.797677秒，观察与client方向一致。B/C最大measured poll gap0.228008/0.232601秒。R未完成，仍不作保留决定。

rank0同步wall region中位数：29步去噪40.001888→38.904805秒，Video VAE11.377200→11.578333秒；VAE整体未加速，不能以SiLU局部赢外推模块或将重叠/嵌套阶段相加。各独立方向单点E2E贡献unknown，本轮只验证组合净收益。C投影SHAa8590485a0169f8edb3a014c2718f59584fd00eb2c3fb0d6ebd9725edb774373，原件与完整source/profile mapping留远端，当前完整日志字节未全部回收本地。

C→R精确停止后9成员均absent；旧offline合取guard一度失败但未保存当时两个操作数，具体owner/原因unknown，不能追认。fresh只读检查target仅原init979605、无native GPU PID、八卡free64678MiB；从stopped checkpoint只startR，无补TERM、无外来工作负载争抢。保留历史失败回执。

### 条件最终化分配（16:08 UTC）

执行者仍为唯一生命周期owner `/root/h3_environment`。输入为完整18轮原件/源config绑定、C实际路径与局部数值门禁；若B/C/R全部媒体/身份/源config核验通过、各CV≤5%、B-R漂移≤10%且C中位数快于B和R，主条件批准精确停R→原冻结C源码/config新建`candidate-final`实例→一次独立非测smoke→health/queue/source保护回读。预算自开始起8分钟；任一前提失败不执行，先报告并保留健康原路径。主与独立复核并行验完整数字，如发现否决立即停止最终化。

最终C新实例与原C测量目录分开，不能把原C计时绑定到新PID；smoke不并入三测。一次实验v5启动器绑定16:15和唯一目录，不伪称日后任意重启入口；另交准确原生argv/private导入与config的可读说明，日后重启必须新实例身份与同等独占/端口门禁，不改默认editable或共享安装。主直接执行仅本地记录、实际diff/原件审阅和协调，未代写业务实现或重跑设备实验。

### 阶段收尾

三方向已交付并完成组合18轮原生对照；独立最终化复核另分配/root/h3_current_operator_source，预算原件到齐后3分钟，仅核新旧源/config、smoke独立、health/queue与旧统计SHA，实际通过。finalization-review JSON SHAe5cb03594cc2a135e3cee5847f0c2bca1e6b0e5ffba8fea99cb9db64e5f84086、MD51c2d9609f88ce21fc84b89670cdb735e14717b07755c8be6e057a0a12f62101；旧report/summary/18轮structured/index四SHA均未变。唯一owner保留健康C服务、八卡lease持续占用，局部worker全部退出。主直接执行限5.5例外1/3/4/5：规则、派发、原件/diff验收与本地记录；未代写实现/脚本或运行设备实验。

未完成项明确保留：正式媒体质量、跨prompt/seed/长度/并发、长期稳定性、峰值显存、各单改动E2E消融与整模graph；不阻止本固定诊断场景保留实验组合，不标为生产晋级。知识证据足以增加本案例观察，不足以修订通用SOP。
