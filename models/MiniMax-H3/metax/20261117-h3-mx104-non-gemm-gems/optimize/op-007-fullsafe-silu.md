# op-007：完整接入版FGV SiLU优化

初始派发状态：CPU准备已派发，GPU待唯一owner lease。父/工作负载/覆盖硬约束见[integration004](integration-004-full-gems-coverage.md)。

执行者/root/h3_current_operator_source，局部预算30分钟、总周期100分钟沿原UTC02:11:25起点。FGV全部已验域保留，DiT/Video移植strided内核；Refiner/T5保持数值正确FGV。原generic特殊值失败保留并私有修复，不以历史bug豁免门禁。首比较在真实fullsafe scopes中经公共API实际dispatch，含完整调用成本。

仅mx104/指定专用容器/原case下opt004 run，私有源码及cache，不改共享或默认安装，不启失败SDPA/卷积、不改Linear/GEMM。数值先行，保留失败，入选时补适用边界/两变输入graph，服务验证按整批进行，局部数值或加速不冒称整模通过。具体真实回执/结果在该单元返回后由主核验更新，raw脚本/试验原件留远端。

设备原件主已审：DiT/Refiner/Video/T5/general各8check、各2变输入graph，共40/10全部PASS，各worker exit0无残留、max native增量628MiB；config29278各key不变、GEMM未变，vendor17543e2e…/原公共generic81914887…绑定。BF16高幅值case最大绝对差0.5仍在原rtol .016/atol1e-5内，不将其写成全部bitexact；特殊±0均bitwise、NaNInf及empty通过。regular推理API改变，原out/grad接口不扩改。

局部确认门禁原件主已审：contract e9ab15e5…、真实BenchConfig/get_latency同对象，warm10/rep30/3outerABBA，五shape各12sample共60全留。DiT .203792254→.195078055ms，父CV2.582%/新.0649%，各outer漂移1.033/2.118/1.769%，小4.28%收益置信边界如实保留；Refiner .196957588→.116066138ms，Video .210722287→.123047829ms，各门禁通过。T5父CV14.7677%、最大outerdrift35.8032%，该域perf incomplete（保留全部samples，不算精确收益）；generalFP32 .200966994→.223426024ms性能回归但修复已知数值边界，不退Torch、不隐瞒代价。overall_performance_gate_pass=false，不能写成全域性能通过；仅三个域赢与全域数值修复组成待整模批次。

工程反证与范围收敛：v2新pytest11PASS/1FAIL，新增FP32非连续+broadcast的±0断言candidate−0/nativeGPU+0，冻结general-v2不合入。最小诊断显示nativeGPU F.silu保−0但broadcast Mul把5zero canonical+0，CPU/同shapeGPU仍−0，原FGVbroadcast恰为+0；不能用通用xor规则宣称所有布局兼容。失败/CPU和GPU位证据原件保留，断言未放宽。源路径证明该新增FP32广播不是当前H3 FGV融合域：两个owned FF均同Linear输出.chunk，DiT/refiner BF16、Video FP16，FP32 norm/pointwise由Gems另走。主批准仅+6min诊断/收尾，不重置预算：撤回新增general数学、非packed恢复原FGV公共generic身份（provider/config覆盖不减），只优化实际packed域。v3不得整体搬用v2 40/10“全域PASS”；仅旧packed核/metadata相同的对应数值/graph/3赢家性能可精确复用，新增fallback身份/兼容与selector另核。原泛化API边界仍未修，不声称general特殊值全部通过。

最终packed-only收尾据原生工程原件PASS：9pytest、4benchmark collection、black/isort/flake8、严格AST、clean patchcheck/apply/hashmatch；vendor回到已审8d4dc079…/init113a888c…，最终patch ba88dd4866427698083943ef23ed162ade43c31f6187415655755bdbc1797d3f，GPU0已退租。非packed原FGV公共generic身份恢复，新增generic数学未入；精确复用四实际packed域8seed数值+8变输入graph，不搬v2全40/10/general性能。全部60samples、0sample错误和11pass/1fail原件保留，不新采样。整模与当前目标服务覆盖仍待统一验证。

## 最终状态

最终回收：packed-only 8d4进入完整覆盖C2，真实T5与T20请求的fresh cache有packed内核执行证据，非API次数；新增general-v2仍拒绝，域外原FGV generic保持。C2六请求/最终新实例smoke通过，T5局部性能incomplete与全部原60sample保留。父整模CV失败，不计算本点整模收益或把各局部加速比相加。[整批结果](perf-004-before-after.md)。
