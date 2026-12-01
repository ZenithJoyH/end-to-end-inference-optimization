# integration-004：以已接入Gems/FGV版本为父实现的优化

用户于2026-11-18纠正目标：优化对象是integration-002接入FlagGems/FGV后的版本，原适配路径仅作性能参照。上一轮opt003以base配置关闭多数Gems接入族，虽然固定场景实测小幅收益成立，但不满足此次用户目标；结论改标scope_mismatch，保留全部历史原件。当前运行的opt003服务在本轮变更前仍保持，服务事实需重新核验。

父版本固定 `/opt/h3-nongemm/integration-safe` + `/opt/h3-nongemm/configs/candidate-safe-nongemm.json`（29278a00ccf633510905e3f7253619803d09cd467f3e8b9dd8048588e0b97994）+ FGV af184e5/Gems63d484c8c。沿同一用户授权任务、Host mx-104、独立优化容器minimaxH3-gems-20261117及原远程case继续，原minimaxH3容器/源文件保持。新增独立opt004 run、源码/cache/端口角色结果；不覆盖前轮，不新增挂载。

硬约束：integration002已通过且当前有效的Gems Qwen/video RMS、video LayerNorm、owned Embedding、已验FP32/BF16 pointwise，以及FGV SiLU全部已验域/SP2 partialRoPE不得通过切Torch/vendor缩减覆盖。可以优化dispatch/实现或由Gems/FGV等价融合覆盖，但需旧→新覆盖映射与真实路径证据；旧不支持/精度失败域继续原fallback。Linear/GEMM、权重、tokenizer、vendor Attention、拓扑/eager/目标workload不变。上一轮51.7秒只作原路径方向历史，不可冒称本轮接入版优化结果。

主指标沿固定redball/seed42/T20、544×960/F124/29step/24fps/C1，DiT TP4SP2/text8。baseline必须是完整integration002接入版；同条件新的B/C/R，不将原路径52.6秒当接入版baseline。不以局部加速比相加；媒体正式质量标准仍缺，保留正式未验。

## 执行分配与预算

总周期初预算100分钟，收到有证进展时复盘而非机械终止健康请求。时间从本阶段派发开始计；阶段预算不得因恢复/换执行者重置。主负责约束、排名、原件/diff审阅、保留决定和本地state唯一写入，5.5例外1/2/3/4/5；具体执行继续委派现有三个执行者，不递归。

- env-004 / fw-002：/root/h3_environment，唯一资源/服务owner。前10分钟核当前服务、源保护、真实int002配置/覆盖与私有源码、dsh最高参数入口、同容器谱系挂载；建立opt004唯一远端run/lease。允许精确停止本任务opt003 Cfinal服务，保留两个容器/init与未知任务；不调用旧有期限start。父int002私有复制后，保留全部providers接入并移植已验证scope/cache生命周期修复，补覆盖/CPU计数/异常线程边界；首实验比较原fullsafe与fullsafe+FW fix的CPU路径与最小设备fixture，局部35分钟。基线/服务对照方案先给主审，不立即跑18条慢请求。
- op-007：/root/h3_current_operator_source，父fullsafe+原FGV，独立私有分支/设备lease（优先GPU0、同Host2–7备选）与CPU集。保持SiLU所有原已接入域，移植上一轮DiT/video优胜MetaX内核，对非优胜域继续原FGV而非native；数值/两变输入graph证据仍有效范围复用，受影响新dispatch/完整call重新核。首实验fullsafe真实GemsMode上下文下公共FGV端到端调用，与原fullsafeFGV比较，最多6trial/30分钟。shape/dtype/stride全继承，不缩白名单。
- op-008：/root/h3_fgvllm_feasibility，父fullsafe+Gems RMS+FGV partialRoPE，独立私有分支/设备lease（优先GPU1、备选同上）。用上一轮数值通过t6融合取代两Gems Norm+FGV RoPE已验链，逻辑覆盖视为融合保留；其他shape/边界必须继续原Gems+FGV路径，不允许退Torch。首实验含fullsafe scopes的实际公共API/consumer完整call、QKV三投影/Valias和unsupported来源fallback覆盖；最多4trial/30分钟，数值失败不放容差。

资源核验前各分支仅做CPU准备。env统一核0/1或2–7卡资源后下发lease；共享CPU/内存/存储与GPU计时干扰需核，独立设备正确性/开发可并行，完整call必要时串行计时。只授权mx104，无其他Host；不能扩scope找卡。若两个分支ready且独立可测须实际并行，不等待整模基线结束才开发另一方向。全部远端脚本执行前保存commands/SHA，dsh权限最高但业务范围不扩大；失败按既定2次有界恢复，不把测试失败当执行器失败。

先复用已有fullsafe perf001三轮退化日志/原生阶段证据，深入分析委派给env。CPU/内存泄漏或GemsMode开销优先；既有通信/rank证据未定位网络慢，不改通信/拓扑或强采Roofline。阶段视图为text encoder/denoise/VAE/完整请求，LLM Prefill/Decode不适用。C4复用当前已验证Triton原语，具体TLE/编译器修改需热点证据后再考虑。

集成触发：保留覆盖的FW修复及任一或两个局部winner就绪，或局部预算到点。先形成完整coverage不缩水候选，再冻结新baseline/候选/revert的原生请求/预热/稳态/timeout与正式边界；不默认重跑历史全部矩阵。保留/回退必须对完整接入版B做判断，原适配路径另列参照；不得通过关闭慢Gems算子宣称任务完成。

## 当前原生回执与调度

2026-11-18 10:17上海：连接维护入口限定mx104终态ok3/changed0/failed0。初sandbox本地Ansible RPC启动失败，原命令工具沙箱升级后通过，非远端故障，不复制认证信息。实际dsh0.2.2-rc.1/help已核，最高flags有效。env原生session5992fff3…root脚本SHA9a1ee59c…创建run `/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt004-20261118T021550Z-7cf66a`，private前缀 `/opt/h3-nongemm/opt004-20261118T021550Z-7cf66a/{op007,op008}`，image_lineage verified、runtime5项mount parity passed。两分支已收到CPU GO，GPU lease仍待当前Cfinal准确停止/空闲复核，未宣称设备测量开始。

总100min保守起点沿工作单元记录最初落盘UTC02:11:25，03:51:25为复盘窗口；不是每阶段重新计100分钟，也不是健康服务TTL。root只据原生回执更新本地账本，未代执行具体业务。

2026-11-18 10:22上海资源门禁：env原生dsh3433eeed…exit0，实际仅对本任务旧Cfinal父进程1次TERM，精确9成员absent；源/目标init及容器保持、无native GPU worker、八卡free64678MiB。主已审stop-handoff实际脚本的identity/startticks/argv/cgroup/queue/容器检查和未知worker拒绝分支，等待最小原件归档绑定，不将旧PID日志作为当前事实库。完整父safe29278/5源SHA/FGVaf/Gems63d/defaultresolver及e081/148保护fresh匹配。GPU0给op007、CPU32–39；GPU1给op008、CPU40–47，OMP1；2–7已查free并由coordinator保留备选。设备正确性可并行，完整call计时暂串行以控制共享宿主干扰；设备实验正式开始仍需分支原生回执，不以GO冒称已测。

阶段预算复盘：FW原35min窗口已到，四变体CPU机制已回报但真实API覆盖/主原件收尾未齐，主仅增加10min用于coverage/diff/兼容合并与服务契约冻结，不新FW方向、不重置100min；op007仅增加6min用于已发现FP32新增扩展失败的最小诊断与撤回/工程收尾，不放宽数值门禁、不新增kernel搜索。op008已完成工程交付/GPU1退租，仍pending整模/自动启动导入验证。

独立复核单元分配：/root/h3_current_operator_source局部op007交付后，纯本地读取本轮merged/config/父覆盖映射与原生模型结果最小投影，复核21旧策略值、原实际Gems/FGV域/融合映射、自动注册实际证据、源/实例/任务归属、所有已接纳样本及边界；不发请求/启停/改代码/远端采集。输入未齐时审已到部分，向唯一owner索取最小已有原件，不启动重复工作。预算完整输入到齐后10min并行于唯一owner的后续服务阶段，返回简短review JSON/MD及SHA，不作为新优化点/新独立重复，主仍负责决定与本地state单写。

预算B主已审contract+service/request最小diff+freeze脚本：修正继承旧owner/起点/revision/summary后合同98162ba4…，真实父integration-safe+FGVaf/Gems63d/29278，绝非cache-only。1warm300s+1diag360s，load300s/总900s，下一请求需GPUfree≥16GiB/HostAvail≥128GiB/空队列/余预算能容完整请求。没有稳态measured，不算one-diag speedup/CV。服务dsh859849a0…ready已原生核，窗口02:55:16.742–03:10:16.742UTC；CPU合并Host侧并行，不起容器额外helper扰动严格top guard。原适配容器/init保持，实际新log O_EXCL不覆盖旧文件。

## 必要最小回归失败与定位分配

H3-OPT004-CPU-EMBED-001：C首T5 task C6EG…11:14:23.774–11:14:28.583上海，No backend type associated with device type cpu。trace在Qwen embedding原_apply→dist.all_reduce，尚未DiT；新fusion/Silu未执行，不能归为kernel失败，也不能未经证实归为旧fullsafe T5问题。B仅T20成功，不是同样T5的良性对照；旧opt003T5有不同Gems覆盖，不能当因果基线。失败C源/config/实例/任务已冻，后5条C和全部M未开始，performance冻结。当前服务身份未变/healthtrue/queue0，未重试、未切native。

独立定位执行者/root/h3_fgvllm_feasibility，先≤8min静态读既有trace+最小精确源窗口，核新增register_ops eager import是否把minimax/qwen网络在server/device环境初始化前导入（与C启动驻留25.8GiB/B31.8GiB差异仅线索不作权重丢失定论）。env唯一生命周期，先不重请求、不改冻结C；需要最小faithful init-order元数据probe由env在独占资源/新私有copy下协调，最多2个子进程/不加载模型权重，不冒称正式质量。可证后只改私有Plugin初始化时机/adapter，全部21策略/GemsFGV覆盖与数学kernel不改，单变量/失败原件保留。若非此因，回主重新排序，不跳T5。

原100min已至后半，定位8min沿原cycle；若实质修复/完整原scope重验预测超03:51复盘窗口，先明确增量预算，不机械截断健康请求，不删除既定样本。修复后必须新source/config/实例/结果路径，原failedC不覆盖；同T5最小回归通过前不恢复性能采样。

窗口复盘与真实边：主延长内部窗口25min至04:16:25UTC，仅初始化故障最窄修复/原T5scope重验+原C/M12轮和最终化，原100min及failed8992字节不重置/重分类。failedC已精确停止，源/目标init保留，GPU2/CPU64–71独占给op008≤2metadata probes，正常GPU可见/不载模型权重。新比较修订comparison-initfix预留但未冻结/未请求。

静态危险边已具体化但因果仍待probe：triton_ops.py导入common.ops.rope，其父common.ops/__init__批量import embedding/mm等；EmbeddingWeight/WeightModule用from global_var import AI_DEVICE by-value导入，初值None，后init_ai_device赋cuda不更新旧模块绑定，to_cuda `.to(None)`可仍CPU。minimax_h3/__init__仅docstring是明确反证，不能误写成该包直接import model/Qwen。C启动resident差异仅线索非权重丢失/峰值结论；待独立normal baseline/C实际时序快照。

定位三元组与主审：主已读2probe原件与lazy最小patch，以及第3个修后fresh metadata。baseline两个to_cuda.__globals__.AI_DEVICE均cuda；原C均None，尽管global后来cuda；firstload栈来自LightX初始化device过程中plugin ep.load→register_ops→newmodule→triton_ops→common.ops。属于import-time by-value None，不是dtype/kernel问题或默认参数device=cpu。修后移唯一import到_eligible执行期，模块4cac→f20980401715da44e0af4524baf1f1a4f665d68df1a7e6f721b9e6d8fcfe398c，其余剔import AST一致，FGV8d4/3d84/21策略/cfg39bd/四ATen表和GEMM函数均保持；metadata两函数globals恢复cuda，autoRegistry仍存在，无模型/权重加载。根因confirmed、模型scope仍pending sameT5，不能仅metadata恢复性能。

主已审45c086修订只+1500秒与failed8992关联，新comparison-initfix/新privateintegration-initfix保留旧failed源/请求；conditional GO GPU2退租后newC2sameT5→成功后targetwarm2/meas3→M同6轮→合格完整覆盖C2新final实例非测smoke。M仅参照从不作为保留替代，所有源config/实例/统计重绑定，原failedC不删除/不转passed。

2026-11-18 12:00上海阶段回收：op007最终仅采用已验packed实现，撤回FP32 broadcast新增扩展并保留失败；op008原Gems RMS×2+FGV RoPE完整call融合局部通过；FW002 cache-only保持全部原策略/API覆盖。合并C2在最窄lazy import修复后完成同T5及目标warm2/measured3共6请求，媒体完整解码通过。C2三测68.949636173/66.936561293/69.567113247秒，median68.949636173/CV2.00862%；独立原路径M三测53.016631199/53.182773230/53.056904029秒，median53.056904029/CV0.16326%，六请求媒体通过。所有样本保留，C2尚慢M约29.954%，不能称超越。原21策略字面值不变，fresh真实请求cache出现Gems与两个优化kernel，但未观测所有键逐次命中。未做单点整模消融，局部收益不能相加或归因完整改进。

新增独立父稳态确认分配：env在同优化容器串行独占8卡执行，source reviewer纯本地复核最小数值投影及6请求绑定。输入为真实integration002父且源码字典逐项等于B0/配置29278，合同113913d5…；固定T5reg1、T20warm2、measure3；预热增长>1.5在采样前终止，不补轮，三测CV≤5%、全留，正式/漂移边界不变。M精确停止后父原生ready，T5媒体通过；原C2/M45c086合同与用途不修改。增量预算15min至04:31:25UTC，仅独立父确认和C2最终化，不新实现/新kernel。原B0仍1warm+1diag，不重新分类。主按5.5例外1/3/4/5审合同、最小diff、源码guard和薄driver，已GO。

最终化单位：父确认completed或有效incomplete且queue0后，env逐文件重验C2 runtime46cc、公共原源、cfg39bd/f209/8d4/3d84，精确stop父并恢复同源完整覆盖C2新实例，1非测smoke及最小身份/源保护/镜像挂载健康回读。若stop后guard非零只检查已知PID自然退出≤30s，不加宽TERM，不解释未知原因；遇未知owner立即停。最终化独立批准≤480s且不超过04:31:25，只修改最终启动/状态路径，原测量合同不动。M更快也不能被当作符合本目标的保留版本。

阶段结束：env004/FW002、op007、op008与纯本地独立复核单元全部交付；新增generic-v2数值失败、首C初始化故障及父CV失败保留，未完成正式媒体质量/跨workload/长稳/整模graph，整体超越目标仍open。C2新实例最终source46cc/cfg39bd及单非测smoke/媒体、原保护/5挂载谱系/双端口全部核过；8卡保留服务，默认safe安装不变。交付index SHA60d83eee…，原生session/call/result索引3826c39b…，独立final-review JSON f2a49c14…/MD2f5c32a0…/index134d940f…。主只执行5.5(1/2/3/4/5)规则与最小预检、派发、验收及本地记录；未接管业务实现或运行实验。没有新测量、新源码变更或新增Host，服务保留不是正式晋级。
