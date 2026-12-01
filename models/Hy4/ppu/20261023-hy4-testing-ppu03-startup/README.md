> 当前（2026-10-26）：100组合候选原7仅3项通过，单红64仍错、双图与重复图退化；已停止service53并恢复clean66，当前无活API。实际量化权重核验通过；78335项证据已冻结并二次独立SHA复核。99无采样72次线性graph逐位通过、79全78层末Decode复算通过均不能替代完整模型修复。继续核对固定token的逐层graph证据缺口，根因未确认，性能优化继续暂停。以下旧“当前”为历史快照。

# HY4-testing-W8A8 多模态启动适配


> 当前：98干净新实例已完成原始七项：重复四图、双图及四项守护通过，单红64回答“紫色”失败。未执行C8、未保留量化候选；服务52及控制器均退出，恢复clean66。80832项/约7.21GB失败证据已冻结，第二次全SHA和日志前缀复核通过。继续99无采样量化→GEMM算子graph诊断（零模型请求）；根因未闭合，性能优化继续暂停。下方各“当前”段落均为历史快照。

Current: 80 rejected and frozen. 81 actualM1/syntheticmultiquery math identical; 82 unique42 initializing for actualPrefill shared-generic-shared originalred64 localization. No fix retained; performance paused. Later current-status paragraphs are historical.

当前：80候选已被真实原始三例否证（单红64/双图失败），服务41精确停止且恢复clean66，无活API；全部失败证据已冻结。81仅离线比较已保存的真实操作数，尚无新修复或模型结果。性能优化继续暂停。后续旧时间点段落是历史记录。

当前：79全层/实际量化证据已冻结；80恢复实际动态KV_B路径的正确性候选已启动服务41，等待真实TP16和原始三例验证。尚未宣布修复完成，性能优化保持暂停。后续旧时间点段落是历史记录。

2026-10-25 19:06+08 当前：单红64原始误判仍未修复。77中再次答“蓝色”，全16rank新实例的31376项实际注意力/HC/归一化/派生权重完整值匹配，末步cache与KC/KPE等31520项检查通过。整轮因JIT加剩余预留量超8GiB约50MiB停止，1例闭合，其余8请求未派发，不能判整轮通过；39已精确停止并恢复clean66。77/78共78317项冻结、第二次SHA核验通过；78另以纯CPU直接INT8×scale核验1248组派生权重，与实际加载结果相同。

当前唯一新诊断40（PID2198320/ticks564216946）由79协调器单次启动，正在初始化，尚无新请求。数值程序与77相同，仅把所有stock三例都保存78层cache，依据实测JIT冻结10GiB新容量及2400MiB采集预留。原始请求、GPU/RSS/时间/数值标准不变，旧77不改判，不自动重试或保留候选。性能优化、profiling、正式精度及自动跟进继续暂停；根因与修复仍未闭合。下面保留各历史阶段及其当时状态，当前实例以上述事实为准。

2026-10-25 最新：首个可复现的数值偏差已定位到第0层RoPE编译后的BF16乘法/加减边界。三例、16rank的48组实际Q/K操作数均能逐位复现原graph偏差；保留native边界后的同输入结果及改变输入的graph replay逐位相等。实际78层注意力的18816个参数张量（约53.8GB）完整值与checkpoint正确TP分片一致，未发现该范围的错载；Q非旋转部分、KCnorm、注意力尾部及输出头参考也逐位一致。范围不等于全部expert或完整模型验收。

66干净service-34已完成原始七项各一次：单红64回答“红色”、重复四图及蓝96/文本/视频通过，但双图仍答“红色，蓝色，蓝色”，原红96守护答“洋红色（品红色）”失败。未执行C8、不重试，不宣称三例修复完成。原生回归和85项独立审查一致，123项证据冻结并二次核验。34在新70回执已精确停止。67全部78层MLP真实选中输入复算逐位匹配；68未发现MLA指数溢出；69全部78层MLA按现有矩阵吸收路径重放也逐位匹配。显式KV_B激活量化与吸收并不等价，尚不构成误判根因证明。70首个stock红96请求实际完成，但Python回调仅覆盖Prefill、未覆盖热FULL Decode；该轮不完整取证67469文件已在新71冻结并第二次SHA复核，没有运行两个显式控制。35已在新71精确停止。72真实TP16 FULL对照已停止并进入73归档复核：14次派发、13项完成，weight-only视频触发每rank额外显存1GiB门禁，超时请求未作为语义结果，dynamic W8A8共0请求。stock重现单红64答蓝色、双图多报一项；weight-only单红64答对，但双图仍多报、重复四图变为五项，不能作为修复。实际78层、16rank热Decode GPU路径证明有效。13项闭合请求的15930项独立审查仅1项CPU64数值限失败；该点只有1个元素相差1 BF16 ULP，原生PPU M1/M105均逐位复现实际graph，旧限失败保留。实际投影与checkpoint分片的192项CPU sanity无警报；原始三例×两模式×16rank×Prefill/Decode的192组第0层Q/K原生复算逐位一致，没有在该范围发现新的Decode入口/RoPE偏差。三例整体根因仍未闭合，不能据此宣布修复或精度通过。

75新38已完成原始三例：单红64与双图本轮通过，四重复图仍多报一项。16rank全78层GPU状态和每rank941所选实际加载张量/派生buffer完整值经48,764项独立复核通过，没有该范围错载；不等于全MoE权重或语义根因闭合。38已精确停止、观察器撤除、私有Plugin恢复clean66，当前无活推理API、容器保持运行。75–76共13,206项原生同输入复算在覆盖范围内全部逐位相等，尚未找到新的graph数值偏差。75–76证据已冻结并二次SHA核验；正在准备77量化执行契约及更深Decode KV读取控制，尚未部署或发送新请求。性能优化、profiling、正式精度及自动跟进继续暂停。

已用真实视觉投影输入复现形状相关的BF16通信缺陷：16/24patch归约的跨rank偏差最高约0.76%，40/72patch对照一致。改为FP32累加并转回BF16后，192项严格比较全部与参考逐位一致。仅将视觉attention输出和MLP输出两处行并行层改为已有稳定归约类；语言计算、权重、tokenizer及启动参数不变。性能优化、profiling、正式精度及自动跟进继续暂停。

55干净service-30原始七项中单红64仍答蓝色失败，其余通过，未运行C8；证据冻结不改判。56临时取证实例31也已精确停止。58撤下观察器、保留55视觉与47语言修复，仅新增有条件的完整门控边界；干净service-32实际全16rank的78层均命中新边界。原始七项各一次：重复四图及四项守护通过，但双图仍答三项、单红64仍答蓝色。未执行C8，不能宣称语义根因闭合。58共180项证据及日志前缀冻结并二次核验；56–57的226项和51–54的346项旧冻结保持不变。59首层Dense MLP与60首个稀疏MLP均逐位匹配三例真实写回，拒绝新增SiLU/专家补丁，14项证据冻结。旧32已精确停止；临时取证33保留58数学，已完成原始三例各一次：单红64答洋红色失败，双图与重复四图本轮通过。61已核验全78层、16rank的18816个实际注意力参数张量（约53.8GB）完整值与checkpoint分片一致；完整prompt归一化输入、KC和KPe均跨rank逐位一致。62以同一真实输入复算全部78层的Q非旋转部分、KC归一化及注意力尾部，均逐位一致。63按真实paddedM复算HCHead/最终归一化/FP32输出头，三例全16rank亦逐位一致。64–65首个新数值偏差收敛到第0层RoPE：原编译旋转在48个rank操作数上逐位复现实际保存的偏差，保留原生BF16乘法/加减边界后逐位匹配native。66实际helper的三例和六次改变输入graph replay预检通过，61–65共243项/约9.53GB证据已冻结并二次复核，旧33已精确停止。66当时启动干净34并撤除观察器；该实例的原始七项结果见顶部，已在70精确停止，不能视为当前服务。证据均在原优化容器，并非独立备份。详见[同一问题记录](optimize/vl-correctness-002.md)。


历史诊断：通用W8A8 routed-expert缺失swiglu_limit=10已修复，原graph13中重复四图和tiny64双图通过，单红64仍失败。实际MoE18全16rank 10325项/1440组数值核验通过。编译舍入21单独候选原始tiny64双图和单红64均失败，原失败及41项冻结证据不改判。23观察器成员名错误在readiness前退出，0请求；修正后的MLA25完成23253项/640组检查，实际KV量化吸收、causal物理索引、cache值、attention核心和V投影均通过。Decode位置及采样token交接已覆盖旧15的完整completion；不能把首层数值通过等同于整个模型语义通过。19/18等旧实例均已精确停止，详见同一问题记录。

2026-10-24 上轮结果：两类问题仍未修复。已撤掉全部临时观察器与CPU参考替换，恢复干净v12源码和原graph配置，当轮service-10曾健康空闲（API1271494/start_ticks549060420）。同样7个原始请求按原顺序重跑，4项守护通过、3项失败：四重复96px图答五项，tiny64双图答蓝／蓝，red64单图答紫色。eager对照也未修复，未保留eager或升精度补丁。658项诊断证据及服务日志固定前缀的第二次独立SHA复核通过。性能优化及原自动跟进继续暂停。

真实TP16已核验7824个已加载视觉参数分片和6991项同输入数值／交接比较；实际16rank MRoPE、cache、文本行和回填的1600项检查通过。原生单图编码后，四张重复96px图再次回答五项；仅替换为完整FP32视觉参考后返回四项，但tiny64双图仍返回三项、red64单图仍回答蓝色，未形成共同修复。单图与合批视觉编码有约2.2%–2.8%的embedding相对L2差异，说明数值敏感性，尚未确认根因。详见[固定失败用例与真实TP16诊断](optimize/vl-correctness-002.md)。

2026-10-23：已在 PPU-03 的 `hy4-preview-perf-20261021-01` 容器启动 `/mnt/cpfs/models/Hy4-testing-W8A8`。历史 service-06 支持每请求传入最多 4 张图；四张不同96×96图片的正序、倒序识别，以及原文本、单图、视频回归通过。四张重复图被回答为五个颜色，小尺寸64px图片仍有颜色误判；完整多图功能验收仍为 incomplete。性能优化及自动跟进按用户指令保持暂停。

历史27：原始三例当时全部失败，实例现已停止。接口配置仍为8010/v1、hy4、TP16、context100000、batch2048、max32seqs、prefixOFF；当前实例身份及状态以上方最新段落为准。性能优化和自动跟进保持暂停。

| 历史 service-06 有界功能回归08 | 实际输出 | 结果 |
|---|---|---|
| 文本 17+25 | 42 | 通过 |
| 红色96px图片 | 红色 | 通过 |
| 蓝色96px图片 | 蓝色 | 通过 |
| 短视频先红后蓝 | 红色→蓝色 | 通过 |
| 四图：红/蓝/绿/黄 | 红色，蓝色，绿色，黄色 | 通过 |
| 四图倒序：黄/绿/蓝/红 | 黄色，绿色，蓝色，红色 | 通过 |
| 四图重复：红/蓝/红/蓝 | 红色，蓝色，红色，蓝色，红色 | **失败：多一项** |
| 五图超过上限 | HTTP 400，明确最多4图 | 通过 |

共8项，其中7项通过（含负例）、1项失败。失败请求正常 stop 并排空，running/waiting/preempt 均0，8份适配源码SHA保持一致。原请求、响应和结果在远端 `service06-functional-regression08/`；结果SHA `07080ab708c91d8dadd38058634fddc893624db47e0c8f0b752aaefc0b8aec71`。

service-06 的六项有界定位也在单张红64×64上复现颜色失配；96×96双图可正确回答。因此暂不能将故障归为跨图串扰。20项 CPU 像素/grid/cache检查、原生聊天模板/placeholder/MRoPE逐轴核验、设备MRoPE、异长分段attention隔离和embedding写入检查已通过。真实权重40层单设备分片模拟共12763项检查中，12003项孤立算子检查均满足预定阈值；760项累计检查有256项超出诊断标记，最终相对L2差异约3.4%–4.9%，不能视为整条视觉链路通过。该模拟不覆盖实际TP16通信、活服务权重加载和graph。真实40层末端hidden上的merger同输入比较72项通过。原失败及所有响应均保留；未建立累计数值差异与最终语义错误的因果关系。

CPU09重放实际四重复图请求：无缓存、冷缓存、全命中均保持四个图像区域、每图12个视觉pad、105 tokens及MRoPE delta−32，12份原生产物SHA独立核验通过。该证据仅证明CPU重放输入链路，不能代替活worker取证或证明权重本身存在问题。用户暂无已验证的多图参考环境。实际engine/worker源码审查未发现确定性重复图映射错误；原样提取gather/merge函数的62项CPU夹具检查也通过，覆盖完整105-token请求、边界分块及双请求顺序。这些夹具使用标记值，未覆盖活worker真实视觉数值或TP16通信；独立复核发现两组跨hash行标记值相等，因此不宣称排除所有潜在行错配。

这些都是有限的启动与诊断检查，未进行正式精度或性能评测。新权重不继承 Hy4-preview 的正确性、性能或 gate。

参考用户指定 `vLLM-hy-v4-day0(3).zip`，在 Plugin 注册多模态配置、预处理、视觉模型和 MRoPE，保留既有 PPU 文本路径。已修复交错权重分片加载、dummy 字符串 token 替换、平台池化输入维度及视觉位置插值布局兼容性；vLLM、FlagGems 两库、权重和 tokenizer 未修改。

service-04 曾 ready，但红图重复误判为蓝紫色。诊断确认注册服务同样的算子后，非连续 NCHW 的 bilinear 插值与 CPU 参考严重偏离；仅将视觉位置输入转为 contiguous 后，5 种真实权重网格对齐参考，service-05 相同请求恢复为红色。原失败响应、停止回执和源码版本均保留。CPU 集成检查、PPU 算子回归、21 文件源码保护核验及 19 项原始回执 SHA 独立复核已记录。

用户指定远端父目录 `/mnt/nfs/users/jinghao/hy4`，本次产物根为 `/mnt/nfs/users/jinghao/hy4/20261023-hy4-testing-ppu03-startup`。历史候选启动日志 `service-20/service.log`（历史 `service-06/service.log` 保留），历史日志 `service-05/service.log`，请求与输出在 `service-05/smoke/`、`service-05/video-smoke/`，历史候选精确启动参数在 `service-20/launch.json`、多图配置在 `commands/argv-multi-image-06.json`，环境脚本在 `commands/launch.sh`，安装文件快照在 `staging-v12/`，备份在 `installation-05/`。旧 007 冻结证据保持原位置。当前复用客户端为 `commands/hy4_multi_image_client.py`（1–4张原图，保留顺序和重复项，不自动改图或改答案）。

在该容器内可用客户端发送一次多图请求，图片会按参数顺序传入，重复路径也会保留：

```bash
python3 /mnt/nfs/users/jinghao/hy4/20261023-hy4-testing-ppu03-startup/commands/hy4_multi_image_client.py \
  --prompt '按上传顺序分别描述每张图片' /path/a.png /path/b.png /path/a.png
```

支持PNG/JPEG/WebP；默认请求最大生成512 tokens，不覆盖模型的thinking设置。加上 `--dry-run --request-output request.json` 只保存请求、不调用模型。上述未解决语义失败不因使用此客户端而消失。

- [启动与环境记录](baseline/README.md)
- [暂停的性能优化与错误修复记录](optimize/README.md)
- [未执行的正式验收](acceptance/README.md)


82 completed and frozen: 79,032 items, 7,079,580,930 bytes; terminal 065526b845fcc07d0449e035789b5d359d54b1b45f7e13441d46c80f10841429, independent c9418dd0463b91e1df8187803cc6269f7da5f93e33c4133008a34b9de8c117e1. API42 exited and clean66 restored. All three red64 shared/generic/shared outputs remain repeated red; actual Prefill all78/all16 paths and Q handoff exact. First cross-instance difference versus79 successfulD is L0 KC/KPE only image patch rows16/17/19/20, tokens/positions exact. No confirmed root cause/fix; performance paused. New83 controls frozen for actualvision weights, encoder merge and L0 input boundary diagnostics; not yet service started.

2026-10-26 13:30+08: user-directed bilinear102 re-read confirmed old noncontiguous NCHW bug and current contiguous workaround; fresh operator test stopped before torch/model requests because all16devices belong to separate hy4 container. No service/source changes. Remaining red64 root unconfirmed; performance paused. See optimize/vl-correctness-002.md and diagnosis102 in state.
