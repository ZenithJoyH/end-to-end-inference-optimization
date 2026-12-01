# opt003：非GEMM优化组合的原生整模对照

用户于2026-11-18澄清后，本轮标记为目标范围不匹配：opt003以原适配路径为父，关闭了多数已接入Gems族。下列计时仍是对应固定配置的有效历史观察，但不能证明“完整Gems/FGV接入版优化”完成；后续见[integration004](integration-004-full-gems-coverage.md)，并保持完整有效接入覆盖。原Cfinal已在opt004资源交接中精确停止，不能将本文历史健康状态读作当前运行事实。

当前状态：B/C/R完整18轮通过，选择保留优化组合为实验服务；独立新实例最终单条非测smoke通过、服务健康/队列空闲。历史perf001退化候选与本轮新组合分别记录，不用历史252秒作加速比分母。

| 角色 | 三次测量（秒） | 中位数（秒） | sample CV |
|---|---|---:|---:|
| B：原适配路径 | 52.588612415 / 52.542939595 / 52.604911017 | 52.588612415 | 0.06110% |
| C：FWscope-v2 + SiLU两域 + QK Norm/RoPE t6 | 51.713792976 / 51.756190866 / 51.714275798 | 51.714275798 | 0.04705% |
| R：原路径回退 | 53.034829854 / 53.087888417 / 53.069434663 | 53.069434663 | 0.05076% |

B/C观察差为0.874336617秒、耗时降低约1.6626%，R回测中位数比B高0.91431%，满足预冻结10%漂移门槛；C相对R降低约2.5535%。server active median减少0.762620秒，逐请求max-rank pipeline的median减少0.797677秒；B/C measured最大实际poll间隔0.228008/0.232601秒，方向与client结果一致。不是正式SLO、尾延迟或跨负载总体结论。

## 冻结场景与计时

LightX2V t2av，mx-104，8×MetaX C550，独立容器`minimaxH3-gems-20261117`。544×960、124帧、29步、24fps、C1、eager，DiT TP4×SP2、text TP8。redball示例seed42，text20/audio414/video18870、packed19304、SP2本地9662。每角色短T5回归1条、目标预热2条、目标测量3条，共18条，顺序/负载/单请求超时一致；全部已接纳measured保留。短回归与预热不计性能。

Host `monotonic_ns` POST前至首次completed观察为主指标，poll0.2秒，CV≤5%、B/R中位漂移≤10%。原contract-v3 SHA`0c4c0ea2acefc80abe0fd46e3d62514e90aa54dfb8b40690c69e99bc068c1a55`、freeze SHA`514337b52664ba205d606490d8e4a4f6c60d44fa6c3c24939b7094d197573702`保留原字节。独立预算amendment仅将最大执行窗口16:05延至16:15 UTC，未改18请求或收益门槛。原生日志ProfileLevel2同步wall region三角色相同；这不是设备profiler kernel时间。

## 实际组合与路径证明

- FWscope-v2旁路torch-only无效拦截、避免本地闭包签名缓存保留owner/tensor；CPU四变体证明生命周期与异常恢复，不能直接归因为旧整模退化的唯一根因。
- FGV MetaX packed SiLU×value直接按真实stride读输入，保留native中间dtype舍入/特殊值规则。只接入DiT BF16 `[9662,3584]`与Video FP16 `[1,1797,8192]`；慢的Refiner `[20,3584]`保持原路。
- 新FGV QK Norm/partial RoPE融合，BF16 `[9662,14,128]`、rotary96、row4/W8；保留FP32统计和BF16中间舍入、原三次投影与V存储。未启用fused QKV GEMM。严格shape/dtype/layout/eps/频率/provider guard在计算前fallback。
- 原有Gems RMSNorm与vendor FlashAttention维持基线配置；新增广域norm/pointwise/dense/SDPA/conv及失败路径未启用。Linear/GEMM、权重、tokenizer、SDK及共享安装未改。

合并树实际GPU pytest 13项通过（SiLU7、Norm/RoPE6），局部独立数值、signed-zero、suffix/alias、变输入graph replay通过。历史失败试验和旧reference反例保留，没有放宽容差；Norm参考v2变更原因、LLIR与CPU归约树证据见[op006](op-006-norm-rope.md)。当前整模eager，未声称整模graph验收。

C使用fresh私有编译cache：启动目标kernel为空，短T5后仅packed SiLU，首T20 warmup后新增QK Norm/RoPE，route gate通过。compiled Norm metadata W8/stages3/shared32B，TTIR/TTGIR有4×128 tile；绑定config/source/task。这证明本轮目标路径被执行，API调用次数及各rank逐次计数unknown。

## 阶段与适用边界

rank0的29步去噪wall-region和中位数40.001888→38.904805秒；Video VAE 11.377200→11.578333秒，模块整体未获益。阶段嵌套/重叠，不相加；各独立改动的单点E2E贡献未做消融，保持unknown。资源前后快照核验，持续排他与峰值显存unknown。

全部B/C/R 18次生成成功，完整CPU解码检查124帧960×544/24fps、双声道32kHz有限音频。媒体完整性不是正式视觉/音频质量评分，正式媒体质量契约与正式性能验收未建立，不宣称生产晋级。相同seed的基线自身媒体hash也有变化，不以hash不相同认定精度失败。

## 产物与复核

远端根：`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt003-20261117T140639Z/`；原生结果在`perf-batch-001/{baseline,candidate,revert}/`，完整record/log、Profile/身份与原SHA保留远端。本地复核最小非敏感投影，完整日志原件字节未全部回收。

B numeric SHA`7e11606775c9203fa34f76a33848adcfd8c9401d8926aadcd9c9bbb69eab1ecb`；C numeric SHA`a8590485a0169f8edb3a014c2718f59584fd00eb2c3fb0d6ebd9725edb774373`。C source manifest`125c628dacb330cce8e3401720ef33f4ca15a617693e66f96eebea30ab8690cd`，config`ba44f45fdd4a0e5084693b247026ae4dac4925b88047516d21b364666c0443a5`。执行者`/root/h3_environment`，独立统计/路径复核`/root/h3_current_operator_source`，主负责实际diff/原件审阅与决定。

实现、失败项和环境门禁详见[集成记录](integration-003-local-winners.md)、[FW](fw-001-scope-lifecycle.md)、[SiLU](op-005-silu-layout.md)、[Norm/RoPE](op-006-norm-rope.md)。

本地文档门禁：本案例双视图使用原生case_records渲染。全仓`check-project-records.py`在16:04检查时仅报告另一个285b案例缺失两个point链接，另有1条既有process-artifact待迁移warning；未为本任务修改无关案例。该校验器的`--root`意为项目根，不能以案例根调用来假冒定向通过。最终检查结果继续如实记录，不将无关文档失败算作设备实验或掩盖为全仓PASS。

### 最终保留与回退边界

主已复核独立report（SHA28d84db650bc631582c4831fb6db5accd95882e01e8fd06415900e5d2b18ebc9）与summary（48620a4eae876f9068f366568310d6d256b5da137736664397265f704f14db46），并审R六轮numeric原件（511e54c1609a67f03250bc3953125b598b9d1ef438068b2af17c9da94d963c91）。全部原18轮/9测量不变。

最终新candidate-final实例保留，配置与完整source identity均同已测C，identity不同；额外唯一smoke60.619339677秒completed并媒体完整CPU解码PASS，单独记录不计入三测。最终readback healthy、active/pending均0，源容器init保留/源服务仍停止，原source保护e081…、target原库metadata1480…均匹配，挂载与镜像谱系未变。八卡各39751MiB驻留、非peak；服务继续占用八卡，不能误称资源已释放。

非敏感readback原件位置在本轮`perf-batch-001/final-readback-nonsecret.json`，origin reported SHA d0058676ca19935b3103d55288ba80e505483df61f9cfad1aadc03f337f8d6d9；smoke原record SHA100338f02d7ef9d2ca761da0ab3596f210971aa90b8fd39042f9555a0756afc7。主审最小非敏感回收投影，原生PIDs/argv/身份原件保留外部，不另在本案例存瞬时进程TXT。

最终化独立8分钟仅约束本次执行，不是健康服务TTL。R精确stop末端guard非0保留，由已保存driver仅对已知旧PID自然退出最多等30秒、无新增信号、未知owner即停止；fresh满足无GPU worker且仅原init后才startC。源码/配置未改，不重复三测，不追认此前缺失的guard操作数。

本案例baseline/optimize/acceptance双视图已渲染；`git diff --check`通过。最终全仓文档校验重复仅报另一个285b案例缺两个point链接及1条既有迁移warning，本案例无报错；没有修改无关案例来伪造全仓PASS。

最终归档原生exit0、无在途操作。完整索引`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt003-20261117T140639Z/int003-final-delivery-index.json`，SHAcd12824a46a7b816ec6db1045b2f34d844f5e96efa9f9d4104c879a44f2d306e。独立report/summary/finalreview原样归档`review-final/`，原SHA未变。[当前实例状态/停止与日后复用profile](frozen-candidate-operations.md)和[回退说明](rollback-operations.md)已保存可读副本，SHA分别744eef147ac2d71b4511e42ae2c473476580eb0ae700cc285e62306634ca7805、02068e9c1e077c7eb7f96578f24e75d3631d234fbe82a821cbb9742edd7874f9。当前健康Cfinal保留，旧B/C/R及原source推理服务停，两个容器均保留；无新增请求或设备任务。
