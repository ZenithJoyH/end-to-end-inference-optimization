# op-005：SiLU×value真实布局完整调用优化

最新状态：已纳入opt003获益组合并保留健康实验服务；新B/C/R三测中位数52.5886/51.7143/53.0694秒，组合相对B耗时降低1.6626%。单点E2E贡献未消融，正式媒体质量未验。详见[完整整模对照](perf-003-before-after.md)。以下保留原始分配及阶段记录。

状态：assigned，operator/improve（若现有实现直接胜出则operator/replace）。执行者/root/h3_current_operator_source，独立于fw001/op006，禁止递归委派/提交。父FGV af184e5、Plugin safe da209a53；目标DiT BF16[9662,3584]、packed stride[7168,1]，refiner[20,3584]，video FP16[1,1797,8192] stride[29442048,16384,1]及非零offset。

输入feasibility002实际域/原native F.silu(gate)*value/FGV公开API与已有数值证据。环境核验/设备lease由h3_environment统一；该单元可先私有开发与CPU准备，确认物理GPU0及宿主资源独立释放后才测量，未释放不得争用。备选同Host2–7由主协调，不能扩Host。源码/导入/cache私有/opt/h3-nongemm/opt003/silu，不改af原副本或默认安装，所有脚本先存原remote case commands/opt003唯一文件并SHA。

初预算35分钟，最多8个有机制的配置/实现trial，数值先行、完整调用AB/BA测量，保留所有结果。先比较native完整call与当前FGV和Plugin接入成本；若真实stride已胜，保留并交付；若慢则优化既有MetaX vendor kernel或layout/向量化/块配置，不用contiguous拷贝隐藏成本。数值算法与FP32累加/输出舍入守约，FP16/BF16只在已验域；失败不放宽阈值。新数值实现归FGV，公开导出/注册/元数据/命中测试按库现有路径，不把kernel放Plugin。

明确API-only与dispatch→输出完整call，使用库现有benchmark/launcher，实际shape/stride/offset独立参考、边界/输入变化/无副作用及fallback验证。局部入选者补适用capture+两次变输入replay（若硬件/当前域不支持则如实pending，服务本来eager），非每trial整模。性能测量物理独占、固定warmup/轮次/同步/缓存，若与op006共享宿主争用影响证据则由主串行计时、开发可并行。

平台FlagTree0.7+metax/Triton3.6需实核具体原语，先普通实现比较；未支持TLE/pipeline不臆测。减访存/launch是机制，headroom未测不报整模百分比，不乘8rank。精度/资源/完整call无净收益即拒绝/分shape回原路。只交私有patch/源hash/公开API命中、trial表、独立数值/graph/完整call结果和依赖；获局部胜出交主待集成，未入组合前不得报整模保留。

验收与当前结果：pending。整模由fw001唯一流量执行者在局部设备释放后批次验证。遵守算子规范A1–F6适用条款及Plugin薄接入边界，Linear/GEMM不变。

### 首批执行回执

私有copy1025个Python文件由真实dsh bash准备完成，原af副本未改。公开generic SiLU源819148…，当前无MetaX专用实现；先比较现有public API，不预设必须新增kernel。库原生Benchmark.get_latency OPERATOR模式复用，API-only与Plugin完整调用分列。固定native warmup=10/rep=30参数、三shape各3个AB/BA外轮，参数实际单位由原生benchmark源码核实，不将毫秒预算误写为调用次数。

物理GPU0/PCl0000:2b:00.0准入后，14:18:51.837524 UTC首worker真实启动，dsh session b11d2caa…存在原生bash调用回执。冻结probeSHA517e1afd…/controller0f9c88a6…/contract45603bbd…，结果remote本run/op005/controller-full.json。当前actual状态为DiT full数值→完整调用→graph；未改FGV数值源码，不能把提交/开始当局部通过。op006首JIT短暂等首批计时slot释放，独立CPU开发继续，并非等待本方向整模验收。

### 局部优胜与工程收尾

原generic在三shape的常规/NaNInf行通过，但完整SiLU×value的signed-zero位型失败；GPU原native、CPU native与独立Python标量一致，generic全返回正零。原失败保留且未计时/graph。新私有MetaX vendor按packed2N直接寻址，无contiguous搬运，复现native激活dtype中间舍入并保护有限零符号，0×Inf仍NaN，关闭FP融合与符号保护各自贡献unknown。最多8trial预算实际只实现一个配置BLOCK4096/W4/stage1，未扫参数。

三个actualshape共27数值行/6变输入graph replay通过，公开vendor真实命中。第一次benchmark Config=None失败、trials为空，未收性能样本；薄控制按库真实BenchConfig修正，参数10/30调用数、3外轮ABBA不变，原失败留存。14:42:21.973–14:44:02.461 UTC实际完整调用计时、各shape36样本齐全，CPU32–39/OMP1，GPU0与op006正式计时不重叠。

| 域 | native完整call ms | 新vendor含dispatch ms | 结论 |
|---|---:|---:|---|
| DiT BF16[9662,3584] | 0.249870618 | 0.193027655 | 降22.749%，pending整模 |
| Video FP16[1,1797,8192] | 0.111818314 | 0.075658162 | 降32.338%，pending整模 |
| Refiner BF16[20,3584] | 0.018000603 | 0.052106380 | 负优化，native |

前两域ABBA最大native漂移0.1496%/0.2277%、provider CV0.0814%/0.0700%；Refiner API pair漂移8.699%单列不作稳定收益。旧generic有功能反例，其较快值只作诊断不采纳。local收益不是整模贡献。

初35分钟后给+5分钟仅修benchmark配置/交付，后单独10分钟工程收尾；未重置cycle预算。Repo实际质量工具起初缺失，后在独立lint-venv准备配置版本black24.8/isort5.12/flake87.1，未改conda/SDK。7项target pytest、3项benchmark selector、实际适用format/lint/whitespace/size检查、干净patch应用及文件hash均通过。新增metadata测试将ops顶层dict误当list的单失败、宿主/proc cwd导致的patch-check失败均保留，按真实schema/正确私有namespace修复后复验，没有改kernel或减数值断言。

最终vendor8d4dc079…、init113a888c…，完整kernel AST与已测94c59…严格相等，注册import仅排序；final patch d0707500366ae1db772d53b316bec74ad8203b4744e412d6b973fc56ec13f980。性能/数值/graph可绑定AST等价复用，不伪增重测次数。工程报告`/private/tmp/h3-opt003/silu/engineering-report.md`，远端op005同名SHAf3599b507106c3275b198b51702108218bb52532957d3fd882bd0dcaa9170a44。仍为local selected/pending集成，GPU0及CPU资源交回；目标形状外在Plugin执行前native，Refiner实例不patch。
