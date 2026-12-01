# integration-002 通过项白名单接入

- 状态：complete / experimental_safe_operators_installed；分类：operator/replace / 集成。用户明确要求有精度/功能问题的路径暂不接入，其他通过项接入。
- 输入：原integration六文件/35份Python冻结父身份（dense模块26dc3ae6…）、FlagGems5.5.0.dev0+g63d484c8c.d20261106、已更新FGV官方af184e5731c814883659f2e855209e14c349383d，当前H3 TP4×SP2/textTP8与既有实际shape审查。

## 选择与边界

按dtype/shape/实际调用路径白名单集成，保留已验证的Gems norms/embedding/pointwise/BF16文本SDPA，以及FGV SiLU×value；只在相同源码/依赖/契约绑定有效时复用前序通过结果。新增FGV版本及真实shape缺口补最小受影响验证。RoPE的SP2新pair来源命中尚有缺口，先单独闭合实际shape数值/路径，不能仅配置enable就计入已接入。

明确排除：视频FP16 SDPA、FP32 SDPA、失败的conv1d/conv_transpose1d、FGV DiT D128 dense attention（继续vendor flash_attn）、residual+RMS契约不匹配路径；其他未经验证的FP16 dense域继续原路。若任何新增实际shape/当前版本验证失败，同样移出白名单，不调容差，不升级编译器/库去强行通过。Linear/GEMM、权重、tokenizer、vLLM源码和原适配容器保持任务边界。

本轮为用户指定通过项的集成，不新开性能优化方向；scope选择变量是provider有效域，不以单点收益相加。无新E2E/质量通过声明。视频任务不套用LLM文本评测矩阵。

## 执行分配

| 工作单元 | 执行者/资源 | 输入、产物 | 预算/依赖/验收 |
|---|---|---|---|
| safe_actual_coverage | /root/h3_current_operator_source / GPU0 | 当前真实norm/SiLU/GQA/embedding/pointwise shape及前序有效绑定；当前Gems/FGV的受影响最小GPU验证与通过/排除清单 | 15分钟；最多1GiB allocator/native增量、源queue0/0/free>20GiB，先冻结shape/脚本/容差；无整模加载，不修改集成源码 |
| rope_sp2_closure | /root/h3_fgvllm_feasibility / GPU1 | 真实local SP2 QK `[9662,14,128]`/R96及来源变换，私有分支最窄来源接入或明确禁用；真实shape独立数值/路径 | 15分钟；同1GiB/源守护，独立cache/源码；与GPU0仅并行正确性，不作并行性能测量；不修改主集成 |
| safe_integration_single_writer | /root/h3_environment / CPU准备，最终GPU测试待前两任务释放 | 私有`/opt/h3-nongemm/integration-safe`、安全配置/版本覆盖矩阵/guarded launcher、默认Python Plugin安装、回退及最终组合/禁止项验证 | 20分钟；先复制父身份与准备配置，只有已验项能启用；最后合并和pip安装串行，GPU复验不得与其他worker重叠 |

每执行者先核当前Host/容器/路径和native身份；远端按已核dsh入口/最高引擎权限、真实回执及有界恢复执行。所有命令/脚本在远程case commands保存后运行，新文件`int002-*`，产物保存results并记录SHA。主Agent负责目标/调度、实际diff/原件/既有校验器复核与本地记录；具体分析/实现/测试均委派，不递归委派或提交推送。

## 验证契约与完成条件

- 单变量对照沿用未变的输入、参考和前冻结容差：FP32 rtol1.3e-6；FP16融合rtol1e-3；BF16 rtol1.6e-2；norm/fusion沿用atol1e-5，SDPA/RoPE沿用atol1e-4；embedding exact。各脚本执行前引用/冻结具体标准，失败不放宽。实际大张量用分块reference控制内存，不为测试缩小shape后称真实覆盖。
- 所有新测量必须记录实际公开API/路径/SHA和dtype/shape/stride、独立reference、backend命中、GEMM函数身份/次数、scope默认关/异常/其他线程/嵌套恢复。库内部不能被重复拦截，fallback只在执行前。
- 复用前序失败为负例：确认视频FP16/FP32 SDPA、卷积、FGV DiT、residual未启用；RoPE若仍不能证明当前SP2命中/数值，明确保持原路，不能冒称已接入。
- 成果落在独立容器默认解释器的真实Plugin安装与新安全启动配置中，保留原安装/父副本和回退；不得只给一段未生效补丁。pip禁止升级其他依赖，site-packages须私有。源适配容器不改、不停、不请求模型；新服务仍受显存/端口/源占用守护，资源不满足时只check-only并如实记录未启动整模。
- 正式current_combined_candidate仍空；代码/配置接入完成不等于整模质量、graph或性能验收。只有局部通过项进入这份实验候选，不把未知结果改成passed。

## 当前结果

受影响实际shape新验证已完成8PASS/3FAIL：norm4（QwenBF16 D5120/T20，video FP32 QK64/blockRMS2048/LN2048）、当前最新FGV fusion3（DiT BF16[9662,3584]、refinerBF16[20,3584]、videoFP16[1,1797,8192]，真实packed chunk stride/offset）、BF16 embedding[18992,5120]/T20 exact通过。实际文本GQA shape Q[1,8,20,128]/KV[1,1,20,128] causalTrue三seed全部未达冻结BF16 .016/1e-4，故撤销初始候选中的BF16 SDPA，安全版排除全部SDPA。GQA是合成输入/当前shape的公开API测试，Q为contiguous BHSD；本轮未做nativeTorchSDPA交叉对照，不将其称为源模型推理故障或确定GQA唯一根因。新证据优先于旧小shape通过，旧记录保留。

norm/fusion参考沿用原dtype舍入和冻结阈值，GQA参考独立FP32/禁TF32/AMP、上三角mask-inf、softmax后V乘积末castBF16；embedding为合成权重/IDs公开API，不是多rank owned模块遍历。后者实际scope命中由最终组合补核。pointwise沿用未变Gems源码/dispatcher的18＋4别名通过项，不计新测。GPU0各family独立进程，内存守护无触发，任务已释放；controller正常退出不改变GQA失败结论。

RoPE完整真实SP2 QK[9662,14,128] BF16/R96、真实producer FP32freq[9662,96]三case（含amp4）公开API均通过，与原H3 Triton RoPE逐位相同，suffix/input不变。来源补丁在已有原producer pair身份可信基础上，包装真实`MiniMaxH3Model._seq_parallel_pre_process`，仅原输入pair匹配时记录原方法生成的新pair，不按shape信任未知表。首个path probe rank0/1数值/1hit均过，但检查器创建多份FP32diff造成native增量1087MiB超过1GiB，controller精确终止exit143，此次资源门禁失败原件保留。只允许一次检查器低内存复验：同输入/shape/kernel/source不变，改`torch.equal`严格bitexact判定，不生成FP32多份diff，比原容差更强；确认旧worker退出后串行执行，原预算不足时最多2分钟收尾，仍失败即RoPE原路，不继续恢复循环。

低内存path复验已PASS：单GPU调用真实SP2预处理方法，mock的只有worldsize/rank元数据，不执行collective、不加载模型权重；逻辑rank0/1各恰1次FGV命中，QK与原Triton逐位相同，未知pair原路，scope恢复/GEMM身份保持。controller exit0/guardNone，Torchreserved631242752B、native增量采样719MiB，queue0/0/free26063MiB，GPU1已释放。CPU9项来源/unknownshape/线程/异常/清理通过。主已审该原件、来源patch和真实tuple身份检查；单写集成将进一步令所有未验证nonSP域走原路。分支源码16e240bfb14725396f53eb4826b860657f4ab83efac340af597684d28616bdee、parent patch16e19e167fad15fd17806f68ac0f81a528c9d23166e60be3f6786897c7a477a6，均不改变原Triton/模型/FGV数值源码。

安全版单写者应用＋CPU10项已通过：所有dtype SDPA/conv前置拒绝、默认关/torch、线程与异常恢复、GEMM身份；safe dense最终候选da209a53…、安全配置29278a00…（最终完整SHA以原件为准）。实际待切换安装包核定为lightx2v-plugin-fl0.1.0（原editable `/opt/lightx2v-plugin-FL`），独立vllm-plugin-fl0.3.0rc2不改。首次dsh将命令末句点当额外argv退出2，未应用业务payload，后用预存精确shell脚本成功；原失败回执保留。最终安装/组合工作若原20分钟检查点已到，允许最多5分钟增量，仅默认安装/组合/guard/readback收尾，不新增方向或重跑已验family、不重置总预算。

## 最终接入与验证

优化容器默认`/opt/conda/bin/python`的`lightx2v-plugin-fl==0.1.0`已通过no-deps/no-build-isolation editable安装至真实私有`/opt/h3-nongemm/integration-safe`。已用清空PYTHONPATH的新进程核验默认import路径，pip editable绑定与__file__一致；FGV仍为已更新af184e5。独立vllm-plugin-fl安装不动，其他293份distribution版本diff为空。相对父integration仅dense模块修改，最终SHA`da209a530f011209ceb976daeb1fc550b31aae9072f2741604c1a1aef0b83352`；原父35个Python文件未改。最终patch SHA`1530704cd8cfdadf1a6d5f3ea4d8f0f18fab4867c1e2fff3ca06e6715924ea97`：所有SDPA factory在计算前返回None，RoPE只允许已验证SP2来源/shape/stride域，原nonSP广域不选FGV。

启用配置`/opt/h3-nongemm/configs/candidate-safe-nongemm.json`，SHA`29278a00ccf633510905e3f7253619803d09cd467f3e8b9dd8048588e0b97994`；工作负载/并行/引擎参数与原配置相同。启用Gems Qwen/video RMS、video LayerNorm、owned local Embedding、FP32/BF16的silu/gelu/sin/cos/rsqrt/add/mul/sub/div/pow，及最新FGV SiLU×value和精确SP2 partial RoPE。SDPA与两种conv键显式torch，DiT attention仍vendor flash_attn；residual融合未安装；其他未验FP16 dense继续原路。非支持输入只在执行前选择原实现，不在计算异常后换backend重试。

最终CPU10项通过（mock/结构接线，非模型）；默认安装后的GPU1小组合10次真实API命中、9项独立参考输出通过，最大绝对差4.76837158203125e-7，owned embedding exact。Linear调用in/out2/2＋video1保持，mm/addmm/bmm/F.linear函数和ATen表未变，库内部没有二次拦截，默认关闭/线程/异常恢复通过。组合为owned structural fixture，不是完整引擎或模型；embedding collective为single-rank no-op，未验证真实通信。RoPE独立真实方法的逻辑rank路径证据复用，最终合并只进一步收窄未验nonSP域，没有重跑无影响矩阵。

组合controller exit0/guardNone，Torchreserved404750336B、native增量采样725MiB，前后sourcequeue0/0/free26063MiB，目标最终仅sleep。源全保护manifest仍`e08159fc9b5fa1ae8eb7ac42bf4cf7665fe7a7a8575a067f82b5aa09738b2938`，原始9925文件逐项source/target相同。target总manifest变为1480048d…是授权的两editable direct_url、单FGV.pth和单LightX editable finder路径变更；精确delta SHA`890a17e71b209e9a698072d820241af3b56022750cd4f3f30ead2a904d8fdfda`，不把所有pth/metadata泛化为允许。旧全hash相等finalize判据过严失败保留，修正只接受这些精确安装差异；没有重跑GPU。

## 当前入口与回退

在mx-104执行：

```bash
docker exec minimaxH3-gems-20261117 /opt/conda/bin/python /public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/commands/start-safe-integration.py --profile candidate --check-only
```

当前正式交付入口为上面的safe脚本，替代历史`start-integration-v2.py`。去掉check-only仅在资源门禁满足后启动，脚本不会停止源服务。新端口18000/18001、独立FlagGems/Triton cache；candidate和baseline两profile本轮check-only均exit3，只因8卡各free26063MiB小于49152MiB门槛，未加载第二整模。baseline profile绑定未修改`/opt/h3-nongemm/base`和baseline-safe.json（原SHA5121fc6e…）。启动脚本SHA`fb91218676bafe0606dba82ecf18fb215a0486eb540452a906f3416ef235b49f`。

回退默认Plugin：目标容器中用原解释器`-m pip install --no-deps --no-build-isolation --editable /opt/lightx2v-plugin-FL`。原安装元数据保存在私有`/opt/h3-nongemm/backups/int002-plugin-before/installation-metadata.tar`；FGV旧安装备份仍在fgv-before-af184e5，不自动回退用户已要求的最新FGV。既有父副本/原配置均保留，当前两个失败FP16分支不会被安装或引用。

## 原件与验收边界

远端根`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems`，本地`/private/tmp/h3-safe-integration-002/`三个单元目录。最终manifest SHA`aa10c8e8639944b324052304591c1f70b3eda8b6dd0a447f765243611a979b4b`、最终索引`results/int002-final-index-v2.json` SHA`d65189f8fa496349d03015ca1e359558823b9a58e3ec361c7aa57d861f36e578`；旧索引/失败回执不覆盖。组合结果SHA`8642b350535a349f99e2172f548630a94c199a7e6fcb62bfc0bd90438332e4a6`、controller SHA`1baeca971aae803924716c5cfaf79454c90b7fcbb09f576f491dd734ee7a1aa1`、安装SHA`b512ad66dd431c80df1ae4e9ff5b0a519ce479fcccb5d23ba577ab44ba2903a2`、check-only SHA`7dec28491ac00464667658251c41a62bd6ddfd520409a34a4efe8737aba899e1`。

算子规范A1/B1/B3/E1/E2：ATen Gems与FGV融合归属、公开API、独立参考、实际shape身份及失败域已核；Plugin B1/B4/C2/C3/F1/F2：现有dispatch、来源guard/原子恢复、默认安装/包绑定、GEMM与禁止域证明已核。当前experimental，不提交PR，非目标平台未验。正式模型质量/graph/性能和真实通信仍not_run，current_combined_candidate与retained仍空；不能将局部接入安装完成写成端到端优化达标。主直接执行只涉及规则/规划、原件与实际diff/配置/启动入口审阅、现成记录校验器和本地文档维护，具体执行均由既定三个工作单元交付。knowledge_delta refined：真实shape GQA失败使旧宽SDPA全部降级；来源闭合与更强且低内存的相等验证使SP2 RoPE能限域纳入。单案不修SOP。
