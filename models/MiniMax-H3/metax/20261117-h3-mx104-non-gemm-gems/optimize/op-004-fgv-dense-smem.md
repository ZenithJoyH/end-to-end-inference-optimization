# op-004 FGV dense FlashAttention：stage1与共享内存准入

本side conversation用户明确要求在已建优化容器中修改并验证：先stage=1，仍超限再缩tile。独立于主对话op-003视频VAE工作，不写主对话并发维护的state.yml，不操作其执行器/worker。用户在本side conversation禁止子Agent，本单元由当前会话直接执行；此明确限制优先于项目默认委派流程。主对话已有产物仅作输入事实，当前环境重新最小核验。

## 冻结范围与执行计划

- 对象：mx-104 / minimaxH3-gems-20261117；原适配minimaxH3只读。FGV官方af184e5731c814883659f2e855209e14c349383d为父源码，在容器未挂载的新私有目录建立真实实验副本，不改默认editable安装、主对话Plugin/FGV副本或其他依赖。
- experiment-id：op-004；执行者：当前side conversation；预算25分钟；只做一个有先后关系的配置修复方向。第一候选保留现有BM128/BN32/warps4组合，加入MetaX attention stage1配置。若仍资源失败，再试更小tile，并同步调整原keep筛选；保留失败原件，不隐式更换后端。
- 原始问题：BF16 BSHD `[1,19304,7,128]`、noncausal/dropout0/defaultscale，shared196608B>65536B。该shape来自已有请求packed日志与TP4/SP2代码变换；使用随机值，未捕获模型QKV。
- 资源：优先物理GPU2，与主对话GPU1隔离；先核设备/进程占用。只在源服务active/pending均0、该卡free>20GiB、无未知额外worker时执行；Torch allocator上限1GiB，原生显存增量上限1GiB；独立FG/Triton缓存、精确任务PID和内层timeout。源活动时终止本任务，不争抢源资源。不运行性能验收、不加载模型。
- 成功依据：公开FGV API实际从私有副本命中dense kernel，读取实际编译metadata.shared和stage，shared≤硬件上限；完整shape数值对独立vendor FlashAttention和分块FP32数学参考。BF16容差预冻结rtol=0.016、atol=1e-4，不在结果后放宽。先两随机seed及零QK/合理压力输入，禁止物化完整S×S矩阵。记录max_abs、相对误差、超阈值数、原生reference偏差。数值失败不得算通过。
- 产物：远端既有case下`commands/op004-*`、`results/op004-*`与私有源码/patch；本地`/private/tmp/h3-side-fa-stage1-20261117/`回收索引。脚本/配置先保存SHA再执行。源/默认安装身份前后复核。无提交、推送、issue写入或主服务切换。

## 状态

completed_limited：共享内存问题在实际shape上已解决；固定双重数值门槛未全面通过，保留实验副本，不切换默认安装/模型路径。核心实验完成后仅做原件回收、补丁check和记录结算，不新增GPU trial。

连接检查首次被本地沙箱RPC启动限制阻断；授权范围内的升级权限重跑已通过项目原生connectivity-check，未以SSH退出码代替连接验证。实际容器/设备预检已核验。

预检已确认原/优化容器ID、镜像和挂载与前序一致，目标仅sleep；GPU2无额外worker、free26063MiB、源queue0/0。父FGV af184e5 git clean。执行前脚本SHA：prepare `59ea87da86ebe932eed542104402ad39af95f09bc9d627881198fc4828ed1688`，worker `916bbce7144dd6cb01b0b43667a55cc06a569c53fb5037f4d0761f57a1ecc8eb`，controller `82c419ed8415f363a5b81debb14c986521d8ae0379673d5e9ad7f11da4285623`。阶段1只新增私有副本MetaX attention YAML单项BM128/BN32/W4/stage1，kernel Python保持原文；实际编译shared由测试探针记录。

### 阶段1回收

第一版准备严格拒绝了上游AGENTS文档的内部符号链接，保留局部副本后以逐文件同SHA检查恢复，并将指向父仓库内部文件的链接物化为普通文件。父仓库/默认安装未改。准备v2成功，脚本SHA`1c1210bbce4184c88231458f01a24c31ab34626915d7f626517cfa0f65d4f949`。

首个probe在API调用前发现runtime自动追加了stage2–4扩展候选，calls0/allocated0；在私有flash_kernel的autotune候选入口加仅MetaX的stage1过滤后，有效候选唯一。一次kernel已完成但测试元数据探针误把libentry返回的`(kernel,constexprs)`当kernel对象，原失败保留；修正探针后参数完全不变继续数值验证，不是失败后自动换后端。

128×32/W4/stage1实际编译shared=49152B（48KiB），BLOCK_K128、PRE_LOAD_V=False，完整BF16 BSHD `[1,19304,7,128]`可执行。seed1701的17296384个输出中：FGV vs vendor有147个超固定容差，max_abs0.00048828125、max阈值比1.4472；FGV vs分块FP32 reference全部通过，max_abs0.000262633；vendor vs同FP32 reference亦全部通过，max_abs0.000225648。保留这一三方差异，不能因为双方分别过reference而追认pairwise通过。该配置不满足本轮预冻结的双重对拍门槛，暂不启用。

原件`results/op004-numerical-v3-result.json`及controller，私有stage1补丁`patches/op004-stage1-v2.patch`。Torch maxreserved583008256B、原生采样增量867MiB<1GiB；前后源queue0/0/GPU2 free26063MiB、目标仅sleep。下一单变量试验将BM128缩为64、BN32/stage1/W4不变；MetaX keep允许新增64行候选，其他平台筛选保持。

### 完整结果与决定

三组均由FGV公开`flash_attention_forward`调用，真实effective config只有该组配置；元数据取自libentry返回的CompiledKernel，不以解析源码估计替代。

| Trial | BM×BN | Stage / warps / D | 实测shared | 数值结论 |
|---|---|---|---:|---|
| v3 | 128×32 | 1 / 4 / 128 | 49152B = 48KiB | seed1701对FP32全部过；对vendor147项超阈值；按冻结门槛失败后停止其余case |
| v4 | 64×32 | 1 / 4 / 128 | 28672B = 28KiB | 同seed与v3的误差统计完全一致，缩BM未解决vendor对拍差异；其余case未测 |
| v5 | 64×16 | 1 / 4 / 128 | 22528B = 22KiB | 完成全部4组输入：两随机seed和zero-QK对FP32通过；qk_scale2压力失败；整体不通过 |

v5在两随机seed1701/1702对FP32的max_abs为0.000262633/0.000251979，均无超阈值；但FGV-vendor仍分别145/119个元素超阈值，max_abs0.00048828125/0.000244140625。zero-QK的FGV-vendor逐位相同，对FP32 max_abs0.0000602193，均通过。q/k乘2压力case中FGV-FP32超阈值211492/max_abs0.01542997，vendor-FP32亦超阈值211993/max_abs0.01542997；FGV-vendor超阈值395774/max_abs0.015625。保留共同反例，不能将其直接归因于本次配置改动，也不能删除压力case或放宽容差。v5继续全部case仅为收齐诊断，不改变先前失败的判定。

资源结论：原失败的192KiB请求可通过stage1降至48KiB；进一步缩tile降至28/22KiB，均低于当前C550硬件65536B。数值结论：普通输入的独立数学参考检查通过，但严格vendor一致性及压力域尚未全面通过，因此不宣称数值全面正确或可直接替换生产推理。没有性能测量、graph、整模生成或质量验收。

### 交付、隔离与回退

- 实验源码：容器内`/opt/h3-nongemm/branches/fgv-dense-smem-op004`，最终为64×16/stage1。仅两个文件变化：`ops/flash_kernel.py`（keep允许MetaX小tile，autotune候选筛除非stage1）和`runtime/backend/_metax/tune_configs.yaml`（attention候选）；Triton计算体、公开接口、FGV默认安装与依赖未改。过滤目前是固定MetaX stage1实验策略，只验证此shape，不作为全shape可推广的最终PR实现。
- 最终补丁：远端`patches/op004-final-stage1-tile64x16.patch`，SHA`76e4556f40574d34e827aa5112194a51b4314a3c2ec886984f7da06696a2699b`；本地[补丁](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-104/host/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/patches/op004-final-stage1-tile64x16.patch>)（原路径：`/private/tmp/h3-side-fa-stage1-20261117/collected/patches/op004-final-stage1-tile64x16.patch`；[HP01：副本已核验](../../../../../docs/historical-artifact-path-review-20261201.md#hp01)）。stage1/128×32版本的独立补丁保存在`patches/op004-stage1-v2.patch`。父源码仍af184e5、git clean，逐文件hash与准备时相同。默认editable仍`/opt/h3-nongemm/FlagGems-vllm-latest-af184e5`，所以回退无需执行任何安装变更，退出实验进程即回到默认路径。
- 源服务仍running/unpaused、init957054；前后queue0/0。GPU2真实hostPID v3=1047604、v4=1048693、v5=1057956均由native样本映射确认，任务结束已退出；GPU2回free26063MiB。v5 Torch maxreserved652214272B，原生采样增量953MiB，均在既定上限内；采样增量不是精确物理峰值。主对话曾在其他GPU运行独立probe，本实验未触碰其进程，不据此计算性能收益。
- 原件索引：远端`results/op004-artifact-index.json`，本地`/private/tmp/h3-side-fa-stage1-20261117/collected/results/`。包含prepare/配置变体/资源元数据、完整数值JSON、controller、原生隔离和默认安装保护证据；所有早期准备/仪表错误原件均保留。未提交/推送、未修改issue1288、未改主对话state.yml或其执行任务。
- 知识差量：confirmed/refined。硬件资源感知的stage/tile缩减可修复此固定stack的资源准入；实际effective configs必须核验，runtime可能自动追加候选；缩BM不保证数值变化。后续通用化应按device上限与compiled.metadata.shared筛选并保留安全候选，数值/模型质量及性能必须独立验收。

## 后续：数值归因与资源约束下的性能选择（用户2026-11-17明确追加）

用户要求保持容差，继续区分普通输入差异是否BF16舍入，以及压力输入下FGV/vendor共同超差的原因，并在不超shared的配置中尽量提高性能。执行仍为本side conversation（禁止子Agent），总预算40分钟，使用原独立副本和物理GPU2，原源队列/显存/精确PID守护保持；不改主对话state/执行器、不改默认安装、不停止源服务。

阶段A数值归因（20分钟）：重放同BF16输入seed1701普通、seed1704 QK×2压力。全输出保持rtol0.016/atol1e-4；输出BF16 ULP直方图、正确FP32参考仅在输出端舍入的误差、fast输出对舍入参考及FP32的误差。选择代表/最坏query，以CPU FP64交叉校验FP32参考；对softmax概率量化做独立反事实（FP32/P-BF16/P-FP16），并用诊断性FP32输出存储观察最终舍入之前误差。若仍需因果区分，在另一个私有诊断副本仅改变P/V点积输入为FP16，保持BF16 QK、原值V、原算法/调度，输出FP32；诊断分支不作为生产候选或替换API dtype契约。

阶段B资源准入与性能筛选（20分钟）：依据已测48/28/22KiB而非最小tile优先，有限比较原tile/更大BN和更深stage，包含已知128×32/s1、64×32/s1及候选64×32/s2/s3、64×64/s1、128×16/s2、128×32/s2。每配置独立进程，实际compiled metadata确认配置和shared；资源拒绝不能进入计时。性能主指标为完整公开API的同步wall时间，辅以CUDA event设备时间，预热后3轮每轮5次，vendor前/后回测检查漂移，不含编译。只在源及同容器其他workload静止时计时，发现其他工作不停止对方。对通过资源准入的最快候选补数值检查；原冻结数值失败约束保持，不把诊断性性能探索写成精度通过/生产保留。无整模E2E收益声明。

计时前冻结：vendor前后中位数漂移≤5%，candidate三轮范围/中位数≤10%；不满足标记unstable。增加64×16/s1锚点和128×64/s1/W8有限候选；此次仅测完整API普通seed1701，不推广压力性能。

### 数值阶段首批回收与追加

bf16p与pvfp16诊断均正常结束，内层返回0、源queue0/0、显存守护无触发；原生增量887MiB。BF16输出重新由同kernel FP32诊断输出cast回，普通/压力均逐位相同。仅FP32数学参考转BF16输出在全17296384项中均0超阈值；说明最终输出舍入不能解释失败。原FGV普通pair145项失败均>4 BF16 ULP；其舍入前误差RMSE1.9127e-5。压力原FGV舍入前已有209223项失败，最终211492项；vendor211993项。CPU FP64选取代表/最坏query交叉校验FP32参考，原压力最坏样本最大误差4.0747e-6。

PV-FP16诊断将两处P和V点积输入换FP16、QK仍BF16，原普通pair145→0、压力FGV-FP32211492→153，舍入前140项。不能把此对照叫“输入值完全相同”：BF16→FP16→BF16的全输入检查返回false（极小值不能全部精确表示），因此追加纯P拆分对照，V始终原BF16。新副本`/opt/h3-nongemm/branches/fgv-dense-smem-op004-psplit-diag`，把P表示为BF16高位+残差BF16，做两次PV点积；只针对当前无dropout场景的归因诊断，不改变生产实现。追加CPU FP64对FP16输入转换本身的影响量化及取消错误same_values标签。脚本先保存SHA，前一GPU试验完全退出再启动，预算仍在本轮内。

性能首批已观察64×32/s1优于64×16/s1，而64×32/s2、s3更慢；大tile可能存在执行效率/寄存器压力，但未以猜测当结论。追加有限64×32/W8、64×64/W8、128×32/W8和32×64/32×128/W4（均s1）对照并读取n_regs/n_spills，按同一计时稳定性标准，不做无界参数扫描。

### 纯P表示对照结果

psplit当前shape s1/BM64/BN16：BF16输出shared24576B，诊断FP32输出shared32768B，均合法。普通与QK×2压力全17296384项FGV-FP32均0超阈值，precast-FP32亦0；precast max_abs分别9.1642e-7/3.7193e-5、max阈值比分别0.00421/0.0641。FP32诊断结果cast回BF16与公开API输出逐位相同。因此当前FGV的P→BF16是失败主要因果点，不能归结为最终输出BF16舍入。输入/算法/调度/V dtype未改，只增加P残差与第二次PV点积。

原FGV ordinary145个pair超阈值均>4 ULP，两实现各自对FP32均过，属于近零/抵消值上的内部量化误差叠加，而非双方只是对同一个精确结果做最终舍入。压力下原FGV precast已有209223项超差，故最终output cast之前已经存在问题。数学参考BF16输出自身全过，尽管压力max_abs0.01543；该大绝对误差出现在大幅值项，不应单看max_abs判断失败。

CPU FP64对固定最坏query交叉核对FP32；基线压力代表行最大差4.075e-6，远小于快算子偏差。压力示例h0/q19089（具体最大量化项在JSON detail内）：P量化的正负抵消放大可达上千倍；概率量化反事实为支持机制，和online unnormalized P量化不完全相同，不能把反事实数值逐元素当成kernel内部值。修正FGV压力对vendor仍214981项超差，vendor对FP32211993项超差；这不是修正FGV对数学参考失败，原双重门槛依然未全面通过。vendor内部概率实现未取得源码，具体发生点保持unknown；FP16 vendor反事实仅作精度敏感性证据。FP16转换并非全输入逐位无损，但对所选query的CPU FP64纯输入转换影响max_abs约1e-11（普通）/1e-13（压力），已单独记录，不能误标same-values。

性能阶段追加：观察到更大tile可能严重寄存器spill，新增W8与BM32有限对照，仍固定shape/seed/容差。compiled n_regs/n_spills仅作为定位，不替代完整API计时。第一轮共14个配置，其中资源超限在编译准入被拒；均保留结果。选定普通实现最快合法配置后重放原4用例；为避免仅优化数值不合格实现，再对psplit的64×16/W4、64×32/W4、128×32/W8（全部stage1）比较公开API并给最快修正配置重放4用例。两种实现分别选择，不混算收益。不把vendor一致性失败改成通过。

### 本轮最终验收（completed_limited）

本轮完成数值归因、14个普通FGV配置与3个P残差修正配置的有限性能筛选，以及两种最快配置的原4用例回归。没有放宽rtol0.016/atol1e-4，没有移除失败输入。每次full shape `[1,19304,7,128]` BF16、noncausal/dropout0/defaultscale；输入为可复现随机值，不是捕获的真实模型激活。

最终四组结果（每组17296384输出）：

| 实现/配置 | seed1701 对FP32 / vendor超差 | seed1702 | zero-QK | QK×2压力 |
|---|---:|---:|---:|---:|
| 原FGV 64×32/s1/W4 | 0 / 147 | 0 / 129 | 0 / 0 | 211647 / 395739 |
| P高位+残差BF16，64×32/s1/W4 | 0 / 0 | 0 / 1 | 0 / 0 | 0 / 214975 |
| vendor 对FP32 | 0 | 0 | 0 | 211993 |

P残差修正的压力max阈值比0.24294，全部对数学参考通过；即便压力max_abs0.01542997仍满足幅值相关阈值。修正前该比为21.5237。完整双重门槛仍failed，程序非零返回由numerical_failed原样记录；不能把数学参考通过写成vendor一致性通过。对vendor内部，只确认BF16 fast path在压力/抵消情况下出现精度损失；P转换位置属于推断，尚无vendor内核源码直接证明。已核验vendor为当前安装的flash-attn（接口为flash_attn_interface.py；未获得vendor内核C++/设备源码）；FP16转换诊断及纯输入转换的CPU64反事实只提供辅助证据。

完整公开API warmed计时：3轮×5调用，编译排除，同轮vendor前/后；均通过预冻结漂移≤5%和轮间范围≤10%的筛选。以下ms为同步wall中位数，CUDA event结果接近；无profiler、未测graph或整模。

| 实现 | BM×BN / stage / warps | compiled shared | wall ms |
|---|---|---:|---:|
| 原FGV | 64×16 / 1 / 4 | 22KiB | 44.657 |
| 原FGV，有限集合最快 | 64×32 / 1 / 4 | 28KiB | 29.787 |
| 原FGV | 64×32 / 2 / 4 | 52KiB | 56.267 |
| 原FGV | 64×32 / 3 / 4 | 52KiB | 64.062 |
| 原FGV | 128×32 / 1 / 8 | 48KiB | 34.866 |
| 原FGV | 128×32 / 2 / 4 | 需要72KiB>64KiB | 资源拒绝，未计时 |
| P残差修正 | 64×16 / 1 / 4 | 24KiB | 47.845 |
| P残差修正，有限集合最快 | 64×32 / 1 / 4 | 32KiB | 34.132 |
| P残差修正 | 128×32 / 1 / 8 | 56KiB | 40.480 |
| vendor | 原公共入口 | 未读取内部shared | 约8.464 |

其它有限候选原始结果完整保留。shared是准入约束，不是最小化目标；stage更深不保证快。资源合规的大tile仍可能寄存器spill：原FGV 64×64/W8为n_regs256/n_spills149、231.481ms；32×64/W4为256/160、358.588ms；32×128/W4为256/464。最快原版与修正版64×32/W4均n_regs220/n_spills0。未知其它慢配置的spill不凭时间推断。原版64×16→64×32延迟降低约33.3%；修正版对应降低约28.7%；不能作为相对vendor或整模收益。修正版34.132ms仍约为vendor4.03倍，当前无性能依据切换生产。

交付绑定：最快配置目前由可重放runner显式设定effective config并核验metadata，不把私有分支原YAML64×16误记为已全局改成64×32。P残差分支仍为`/opt/h3-nongemm/branches/fgv-dense-smem-op004-psplit-diag`，源码patch `patches/op004d-psplit-diagnostic.patch`；仅适用于当前无dropout归因，未做全shape/其他dtype/graph/模型质量验证。完整回归`results/op004s-psplit-64-32-1-4-numerical-numerical-result.json`，计时同前缀`bench-bench-result.json`。默认FGV安装仍official af184e5、git clean，attention/API/kernel hashes与初始一致；mount_parity=true，源容器仍running/unpaused、PID957054。23个controller回执全部源queue0/0、guard未触发、最大采样显存增量887MiB、结束GPU2 free26063MiB；两个完整数值回归返回1是冻结gate失败，另一个早期返回1是已修正的FP32输出诊断仪表错误，均保留原件。优化容器最终仅sleep，无本任务worker。

外部原件：远端case下`commands/op004{b,d,s,f}*`、`results/op004{b,d,s,f}*`和P诊断patch；索引`results/op004f-artifact-index.json`。本地回收`/private/tmp/h3-side-fa-analysis-20261117/collected/`，161个索引文件已逐项SHA核对。本轮不修改主对话state.yml/执行器、默认安装或服务路由，不提交/推送/issue写入。

知识差量：refined。资源与精度必须分别归因：降低stage修复shared准入，P量化误差须修改计算精度；最小shared不是性能最优，寄存器溢出亦须观察。当前固定C550/FlagTree/FGV版本和shape下，P残差能在原容差内通过数学参考，但尚无整体替换vendor的性能与双重数值依据；不外推到其它平台/shape。
