# perf-001 原路径与安全接入版同条件性能对照

12次原生请求已全部完成（每角色1次预热＋3次测量），输出规格与CPU完整解码sanity均通过。当前安全接入组合明显退化且不稳定，未晋级；当前服务保留原路径R角色，源服务按用户授权停止、源容器及文件保留。正式音视频质量与性能验收not_run。

| 角色 | 三次测量耗时（秒） | 中位数（秒） | sample CV |
|---|---|---|---|
| B 原适配执行路径 | 53.114913776 / 53.072897667 / 53.158089854 | 53.114913776 | 0.080198% |
| C 当前安全接入组合 | 108.763120347 / 252.010749905 / 286.069053029 | 252.010749905，仅诊断 | 43.637973% |
| R 原路径回测 | 52.719200499 / 52.653949775 / 52.700792960 | 52.700792960 | 0.063848% |

B/R中位数漂移0.779670%，低于10%约定；C远超CV≤5%约定，因此`comparison_valid=false`、稳态比较`incomplete`。所有admitted轮次保留，没有丢弃252/286秒慢轮、追加预热或现场改算子集。不能将C观测中位数包装为有效稳态加速比。诊断对照执行与收尾已完成，incomplete指稳态证据未通过。

## 已冻结条件

- H3为LightX2V文生音视频，项目inference-performance-evaluation采用baseline/targeted诊断流程，非formal。维护版vllm/sglang性能runner不支持此原生任务，不套用文本token吞吐、TTFT/TPOT、GPQA或prefix-cache gate。
- 相同8×C550、544×960、124帧、29步、24fps、C1、DiT TP4×SP2/text TP8、eager/no graph。权重、tokenizer、SDK/Torch/Gems和FGV af184e5恒定。
- 原UI80历史请求缺可恢复prompt/seed；明确选择既有HTTP003原生redball诊断样例，seed42，不称原业务请求复现。实际CPU原生tokenizer及8rank运行日志均确认T20/audio414/video18870/packedS19304/preSP9662，匹配安全RoPE形状范围。该条件证据不等于整模算子API命中计数。
- B/R在独立优化容器用`/opt/h3-nongemm/base`与原配置SHA5121fc6e…；C用`integration-safe`（dense da209a53…）与安全配置29278a00…。默认editable安装保留safe，实际运行R以PYTHONPATH显式绑定base，两者分别记录。
- 原生POST `/v1/tasks/video/`→GET status，主指标为远端Host单机monotonic POST前至首次completed观测；poll0.2秒，完整轮次逐请求记录。预热900秒、测量600秒、总预算90分钟；不使用硬件profiler/trace或新增模型仪表。
- 每角色唯一预热B62.049306733/C107.631002999/R61.582084920秒，全部另列排除。每次请求输出路径唯一，C1串行、队列空闲、启动及请求起止核验worker归属/源hash。起止snapshot不能证明请求期间持续排他；没有据此声称全时排他。

## 阶段证据与边界

原生同步墙钟timer包含CPU、设备/通信等待，不是纯GPU kernel时间。各轮8rank均有29条denoise step；逐rank求和，不能8rank相加，也不能把包含VAE/后处理的外层`Run DiT`称作纯去噪。B rank0测量median为text0.071125、29步denoise40.094472、video11.876818、audio0.214144秒。

C三轮rank0 denoise分别76.781711、232.531987、262.461359秒，波动主要出现在去噪区间。不能据此确定某个Gems/FGV kernel、dispatch或缓存是根因，单点贡献未隔离。全模没有原生算子hit导出，不以小组合API计数冒充真实服务计数。

先前进度将C1 client减rank0 pipeline的14.97147秒、C3的6.96906秒称为计时外差额，完整8rank后已更正：相对每轮最慢rank pipeline，C1/2/3差额约2.9351/3.0090/3.0069秒；保留rank不均衡，不能将rank0差额都当主机开销。C1 audio最慢rank13.5415秒（rank0约0.3445），C3 video最慢rank19.9961秒（rank0约15.3266）。阶段跨rank的最大值也不能简单叠加为端到端时间。20:39:42的step17 snapshot起初误名warmup，按逐请求byte窗口已更正为C measured1，原文件名保留。

已回收B/C1原生日志未见显式compile/autotune/non-sync记录；C2/C3/R主要核timer投影，不泛化完整日志检查结论，也不能由关键词缺失证明不存在隐式编译。媒体检查只证明124帧960×544/24fps、stereo32k、完整解码与有限值，音频每声道165888样本/5.184秒含codec padding。B自身same-seed媒体/decoded-frame哈希轮间已不同；未做像素/音频幅度质量评价，不能把后续B/C差异自动归因safe。

## 生命周期与最终服务

源`minimaxH3`只有精确parent963590/startticks1320646377收到一次TERM，8rank自行退出、未KILL，init957054保留。停止后8卡各858/65536MiB、native GPU表空。新容器`minimaxH3-gems-20261117`串行B→C→R，不在源容器运行benchmark。

最终R健康、queue0，端口18000/18001、runtime import=`/opt/h3-nongemm/base`、配置`/opt/h3-nongemm/configs/baseline-safe.json`。源端口8000/8001已关闭。候选源码、默认safe安装及全部原始产物保留，未启动可选C-final或追加smoke。8卡仍由healthy baseline占用，lease已移交`current-service/perf001/healthy-baseline-revert`，未虚称资源全部释放。

source保护manifest e08159fc…、target已授权安装manifest1480048d…、safe dense da209a53…、FGV af184e5 clean、两配置SHA均恒定。原服务恢复规格已在停前保存：先准确停止目标服务并核验8卡/端口空闲，再运行`commands/perf001-source-lifecycle-v2.py restore --authorize-runid perf001-20261117T120706Z`，readiness须另核，不自动同时起两整模。

## 控制修订与原始证据

B唯一预热生成completed/client62.049306733秒，但GET result因native下载接口只允许cache_dir/outputs子树、case绝对路径在树外而403；此为取件失败，不是模型生成失败。原failure/403保留，未重跑预热。主核准v2只从同bind精确round路径读取既有MP4，核状态路径、resolve/非symlink、mtime及原件/副本SHA；所有后续角色采用同一取件方式。拷贝/CPU解码在主计时外，record-v2不宣称HTTP下载成功，monotonic原计时不变。

C完整目录及env文件回收分别被自动审批拒绝，未执行被拒读取、未请求扩大权限。改为获准的明确非敏感数字/状态/media/Profile投影；原record/logSHA与派生字段SHA分别保留。完整原件在远端，未回收文件不称本地全字节验过。B54原件及C1身份包已独立验SHA；C2/3和R引用获准投影、已有身份包与最终非敏感readback。

远端根：`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems`，run-id `perf001-20261117T120706Z`。脚本执行前已保存与校验，源停止/恢复脚本SHA eb7547eeb76db3167939ef0baaf737e4c698c34a7eb080d55731bd96938d53cc；冻结契约SHA ca045496cbe8a958afb0057fd4bf888c4cfcc28893441d8dd5484cf8f3860b57。

- 最终服务/保护回执：`results/perf001-20261117T120706Z/final-readback-nonsecret.json`，SHA2851c25574737a17f4f83bdb42b295008de3a1dcd599223357b4a335d3b74a69。
- B原件索引SHA35ede612060474d03bfc5a6776bfeb18ec7d941f9068ad6b9c66a5f837812403；C数字投影SHA4a8e2ce69d717424281bef6d56c2247e10d9a7739209bbf4d8d92d960d2453c5；R投影SHA65659838dc0a20048a82b8074495a0fa07fddf9e9270a80f405d8220d141885b。
- 本地控制/原件与派生：`/private/tmp/h3-perf001-before-after/{lifecycle,plan,runtime-audit,raw,analysis}/`。完整大日志/媒体不复制到项目；最终报告/索引回执见本记录后附。

## 执行分工与验收

| 单元 | 执行者 | 产物与状态 | 预算 |
|---|---|---|---|
| 生命周期/请求/环境保护 | /root/h3_environment | 精确stop/restore、lease、离线controller、B/C/R12请求、媒体sanity、最终healthyR与保护回执，完成 | 预检8分钟，执行90分钟 |
| 原生场景与计划 | /root/h3_current_operator_source | 样例/tokenizer/契约，完成，无生成与停启操作 | 8分钟 |
| 入口/计时语义审查 | /root/h3_fgvllm_feasibility | 只读审查报告，完成，无设备实验 | 6分钟 |
| 独立结果验收 | /root/h3_current_operator_source | 逐轮time/task/hash/媒体/8rank阶段统计与稳定性，完成数据核验及最终报告 | 原件到齐后8分钟 |

dsh采用已授权最高引擎参数与原有有界恢复；原生tool_call/managed-job回执核对，不将dsh叙述视作执行。主Agent直接操作仅5.5例外1/4/5：读取规则/既有交付、针对性审实际脚本diff/原始证据、冻结契约、保留/回退决定及本地文档维护/现成检查。没有主Agent实现业务控制脚本或运行设备实验；没有源码提交/推送。C稳态gate失败而完整执行已收尾，不新增方向/仪表或以重新测量制造收益。

最终收尾：三个准备单元、唯一执行单元与独立统计单元全部完成，无未完成设备工作。结果报告/派生摘要/索引已远端落盘exit0，位置`results/perf001-20261117T120706Z/analysis/`：`comparison-report.md` SHA984649ea0e288274f9f7ed838c55d8bb4bdabb5d9130a3c75bcbaaa2abf71e3b，`comparison-summary.json` SHA736833197dc1ffdb83b4c816318b2742f932bd85277f6072391702c85dc941f7，`evidence-index.json` SHA73a790f2ffa6a6b2f12353558bb8d110784d871d1976b39a0eca9c976d8918e5。生命周期索引位于同run目录`lifecycle-evidence-index.json`，SHAc823733137b6ef20aac1937cb5d5bcf69d99d44d3060f8a66d00dc0d2a524310。主Agent重算上述本地SHA一致，审阅最终报告及nonsecret readback，保留/回退决定完成。

本地现成记录/Skill链接检查通过（仅1条既有历史process artifact迁移提示）；git diff --check通过。仅文档/记录维护，无业务代码本地变更，不新增模型/工具测试。

## feasibility-002：能否通过Gems/FGV优化超越原路径（只读评估完成）

用户本轮询问可行性。当前阶段仅复用perf-001证据做有限只读分析，不启动新GPU workload、不停启当前healthy baseline、不改业务代码。主负责证据复核与方向排序（5.5例外1/4/5）；具体分析分配如下。不是进入新实现/调参实验周期，不把分析并行称为实验并行。

| 单元 | 执行者 | 输入/产物 | 预算与边界 |
|---|---|---|---|
| request-scope/逐轮退化静态审查 | /root/h3_environment | 当前safe源码及已有完整/派生perf证据；指出重复包裹/dispatch/CPU/编译等可证或未知，给首个证伪实验 | 6分钟，仅精确相关代码/已有产物，只读，无设备/服务变更 |
| 算子优化机会与整模收益边界 | /root/h3_fgvllm_feasibility | 实际shape/库版本/安全域/阶段数据及现有平台经验；比较norm/fusion/RoPE候选、必要门槛、收益上界未知项 | 6分钟，仅本地已有证据；不报未经测量kernel收益，不重启失败SDPA/attention方向、不递归委派 |

本轮不为回答可能性新增整模测量。多方向实现/微测仅作为建议候选，尚未派发/开始；须先有可定位瓶颈与单变量对照设计，保留非GEMM及精度/功能排除边界。

### 评估结果

有机会，但没有原路径各non-GEMM算子的关键路径自耗时或完整调用微测，不能承诺快过稳定52.7–53.1秒，也不能把C252秒当可回收kernel空间。两个分析单元仅复用已有本地快照/产物，已完成，无新远端读取、实验、服务或业务代码变更；未伪造新live核验。

静态可证：safe dense324–326按键名前缀构造enabled，未排除order=['torch']，所以关闭的SDPA/conv仍被patch/Mode/dispatch，最后才选Torch。这是多余接入路径，不是错误执行Gems SDPA。dense540–550（SDPA482–488）的request-local fallback闭包经dispatch52–53→backends21–38，按fn作为signature LRU key、至多128项，有跨scope强引用保留路径。这是有界缓存风险，尚非显存泄漏或逐轮退化根因的实证。patch/Mode/ContextVar有finally恢复，未发现wrapper每轮越套越深的直接证据。

主已针对性复核dense enabled/Mode及signature缓存关键源码，SHA与冻结交付相符。每请求对象遍历、全线程Mode入口、RoPE prefix contiguous/suffix cat也属于完整调用成本，现无耗时归因。C3端点驻留显存已平台而延迟继续增加，不能以简单显存增长解释全部退化。

后续建议顺序（未派发实现或测量）：

1. 隔离CPU fixture证伪禁用路径仍拦截、弱引用/cache-clear前后闭包存活及scope恢复；单变量修正接入，先恢复多请求稳定。该收益属于Plugin dispatch/生命周期，不能称Gems kernel加速。
2. 从B仅启一组，优先真实stride的FGV SiLU×value，比较原路径与包含分配、转换、dispatch、提交/同步的完整调用。API快而接线慢先修接线；kernel确实慢才针对向量化、块配置、布局调优。未获完整call净收益则保原MetaX实现。
3. 条件融合候选：QK norm→partialRoPE（保留BF16舍入、R96/suffix32）；VAE FP32norm→FP16cast（不改FP32 residual/scale）。目标减少中间读写/launch，属于新契约候选，须独立数值与完整call验证，不把原数值PASS转成性能PASS。

保持Linear/GEMM及vendor attention原样，已失败SDPA/FGV D128/conv仍不接。原路径40秒去噪与12秒video混含GEMM/attention/通信，不能当作上述算子独占可优化量；未量化份额，不承诺整模提升百分比，不相加局部加速比。具体TLE/pipeline支持和收益仍unknown，版本号不能代替能力与性能验证。通信overlap暂缓，现有rank区间差不证明暴露通信服务瓶颈。先做CPU接入证伪和完整call筛选，再按具体kernel证据决定Roofline/编译器投资。

成功标准：在对应同条件回测基线上，可重复且稳定地缩短整模耗时，数值/输出及适用质量标准通过；先赢实际shape/stride完整调用，再按批次集成。当前数值正确或单次低于53秒不足以宣布超越。

报告：`/private/tmp/h3-feasibility002/scope-review.md` SHA9952c8f9726198e7cf1b7d163f8b6de10b26de283cc3959c3b9a993ce2ab3709；`kernel-opportunity.md` SHA621f604e37ae2ffd2f844b9081fe4a96ee702e7008262dd973151374983c33f2。无新设备结果，只有本地分析并行，未声称实现或实验并行。
