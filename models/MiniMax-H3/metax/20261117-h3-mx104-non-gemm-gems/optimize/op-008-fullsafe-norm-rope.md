# op-008：完整接入版Gems Norm与FGV RoPE融合

初始派发状态：CPU准备已派发，GPU待唯一owner lease。父/工作负载/覆盖硬约束见[integration004](integration-004-full-gems-coverage.md)。

执行者/root/h3_fgvllm_feasibility，局部预算30分钟、总周期100分钟沿原UTC02:11:25起点。旧两Gems RMS→FGV partialRoPE为基线，row4/W8融合属逻辑覆盖保留；guard外继续旧Gems+FGV而非native。原三GEMM及Vstorage不变，首真实fullsafe scopes producer/consumer完整调用比较。

仅mx104/指定专用容器/原case下opt004 run，私有源码及cache，不改共享或默认安装，不启失败SDPA/卷积、不改Linear/GEMM。数值先行，保留失败，入选时补适用边界/两变输入graph，服务验证按整批进行，局部数值或加速不冒称整模通过。具体真实回执/结果在该单元返回后由主核验更新，raw脚本/试验原件留远端。

首设备数值原件主已审：两seed1801/1802、BF16[9662,14,128]，旧Gems RMS+FGV RoPE vs融合Q/K maxabs0/bad0，旧rope hit1/新fused hit1，Vstorage保持，原/新合计各投影2次（即每路径仍原3投影）。Keps1e-4拒绝融合仍hit旧ownedFGVrope；21旧provider configkey逐项保留，退出恢复。max allocated545141760B/reserved673185792B，非整模。原dense da209…未改；fusion c7d…尚需沿上轮MetaX log-only修正映射最终SHA。计数栏混比对/统计操作，不能作生产内部重复拦截结论；计时前将单独清洗API证据，timed无spy。完整call未回，局部未正式入选/整模未验。

首完整call raw 1.576587→1.115483ms、约1.41336×（6round 1.4087–1.4157），仅diagnostic保留，因本轮事前未显式落数值CV/drift阈值不追认为局部门禁。主在读原raw后明确批准同源同参数一次局部确认：warm10/6outerABBA/每段20call，每provider全样本sampleCV≤5%，每outer父前后漂移≤5%，candidate median低于父，全部raw保留，不重数值、不重置budget。这里父为原两Gems RMS+FGVrope，不能标成Torch native。logger映射正确3d84…/kernel AST不变。清洗单次路径proof：旧publicGems RMS2/FGVrope1，新fused1；4library entry均suspended，计时前spy/MM计数恢复，不把统计153/152计数作为生产内部额外拦截。

局部确认原件主已审：contract3b29576b…，6完整ABBA（每段20call）两provider各12sample全留；父Gems2+FGVrope1 median1.576860249→fused1.115345163ms，约1.41378×/29.27%降低。CV父0.065825%/新0.186216%，每block父前后漂移≤0.084%，均过5%预冻门槛。production source3d84f07a55d886bee403796f91361a2fcef0d3180d16c9546a26e8e40ace86c8，dense仍原da209，timed无spy/counter，所有旧provider keys保留。入选pending工程/API元数据边界收尾及统一整模验证，不重开kernel搜索。

## 最终状态

最终回收：已完成工程交付并入C2；首实例CPU Embedding故障来自auto-register阶段的顶层triton_ops import提前绑定AI_DEVICE=None，最窄修复将类型import移入_eligible，最终模块f209、核3d84，数学及21旧策略未变。新C2同T5及全部六请求通过，首T20 fresh cache出现fusedQKNormRoPE；最终新实例smoke通过。guard外仍旧Gems+FGV，融合属逻辑覆盖保留。整批父CV失败，本点单独整模贡献unknown。[集成定位](integration-004-full-gems-coverage.md)与[整批结果](perf-004-before-after.md)。
