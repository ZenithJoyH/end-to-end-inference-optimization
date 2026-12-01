# MiniMax-H3 / MetaX · 完整Gems/FGV接入版优化

当前对象是integration002完整安全接入版，所有已验有效Gems/FGV域保留。opt003以原适配路径为父并关闭多数接入族，属于范围不符的历史观察，不计为本目标完成。

opt004实现dispatch缓存修复、FGV packed SiLU×value和QK Norm/partial RoPE融合。首实例初始化导入时机故障已定位并用lazy import修复；新C2同T5及全部六条生成、完整CPU媒体解码通过。T20三测中位数68.950秒、CV2.009%，原路径参照M中位数53.057秒，仍慢约30%。完整接入父版独立三测median70.134秒/CV6.079%超过5%而incomplete，不报告精确父版净收益；已保留同源完整覆盖C2新实例，非测smoke、源保护和挂载谱系核验通过；不保留更快的M作为本目标替代。

边界：LightX2V t2av、8×C550、DiT TP4×SP2/textTP8、544×960/F124/29步/24fps/C1/eager固定示例。正式媒体质量、跨负载及整模graph未验。源适配容器/共享代码/Linear/GEMM/权重不变，原失败SDPA/卷积等不启用。

[案例入口](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/README.md) · [整模结果](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/optimize/perf-004-before-after.md) · [集成与分配](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/optimize/integration-004-full-gems-coverage.md) · [父版确认](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/baseline/perf-004-fullsafe-confirmation.md)

知识差量暂为observation/refined：实际shape、stride与中间dtype舍入决定替换等价性；插件自动注册的导入时机可改变设备绑定。局部完整call变快不能相加为整模收益，必须保留原接入覆盖并与正确父版本测量。单案与未正式质量验收不足以修改SOP。历史接入和资源/数值反例保留在[旧接入记录](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/optimize/integration-002-safe-operators.md)、[视频FP16 SDPA](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/optimize/op-003-video-fp16-sdpa.md)、[初次整模退化](../../../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/optimize/perf-001-before-after.md)。
