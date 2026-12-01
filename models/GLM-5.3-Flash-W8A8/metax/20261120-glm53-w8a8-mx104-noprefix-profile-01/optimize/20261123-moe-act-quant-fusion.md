# MoE 量化融合：算子原型验证通过，框架集成回滚（2026-11-23，mx-125）

## 结论先说
- **算子级融合原型验证通过**：silu+mul+per-token INT8 量化单 kernel，比现有两步（eager 激活 + `_int8_quantize`）快 **5.4x-19.3x**；
- **框架内集成未成功**：把融合 kernel 接进 FGV `fused_experts_impl` 的 GEMM2 前量化后，引擎初始化出现 **NCCL 集合通信超时**（一个 rank 卡住导致其他 rank timeout），已回滚 `fused_moe.py`，服务状态恢复。

## 背景（为什么要做）
融合后 py-spy 稳态画像里 MoE 占 28.3%，其中 `moe_kernel_quantize_input` 8.4% + `_int8_quantize` 3.9%。FGV 的 W8A8 MoE 路径是：
1. GEMM1 -> `intermediate_cache1`（bf16，M*topk x 2*I）
2. 激活（`apply_moe_activation`，或 GEMM1 epilogue 内融合）写 `intermediate_cache2`（bf16）
3. `moe_kernel_quantize_input`（per-token int8）再读一遍 bf16 写 int8
第 2、3 步各读写一遍中间张量；大 M 时（2048 token x topk8 = 16384 行 x 4096 bf16 ≈ 128 MB）值得融合。

## 原型（已验证）
`18-quant/proto_act_quant.py`：Triton kernel，每行一个 program，读 gate/up（bf16）→ clamp(可选) → silu*mul → 行内 amax → scale=amax/127 → `libdevice.rint` + clamp → 写 int8 + scale。

| rows | N | limit | 与参考一致 | ref | fused | 加速 |
|---|---|---|---|---|---|---|
| 64 | 2048 | 无/10 | 完全一致 | 0.15-0.18 ms | 0.03 ms | 5.4-5.9x |
| 2048 | 2048 | 无/10 | 非 bitwise（±1） | 0.51-0.57 ms | 0.03 ms | 18.0-18.5x |
| 6144 | 2048 | 无/10 | 非 bitwise（±1） | 1.35-1.49 ms | 0.07-0.08 ms | 18.7-18.9x |
| 16384 | 2048 | 无/10 | 非 bitwise（±1） | 3.42-3.78 ms | 0.18-0.20 ms | 19.1-19.3x |

scale 最大差 6e-8；int8 值偶有 ±1 差异，来源是 Triton `exp/sigmoid` 与 torch sigmoid 的 fp32 末位差异在 quant 边界被放大，属可接受范围（需端到端精度确认）。

## 集成尝试与失败
在 `flaggems_vllm/runtime/backend/_metax/ops/fused_moe.py` 中把第 4/5 步替换为：当 `not do_fuse_silu and use_int8_w8a8 and per_channel_quant and block_shape is None and ocp_mx_scheme is None and activation_enum == MoEActivation.SILU` 时调用融合 kernel，直接产出 `qintermediate_cache2`(int8, M,topk,I) 与 `a2q_scale`(M,topk,1)。

结果：引擎初始化阶段 **ProcessGroupNCCL checkTimeout / DistBackendError**，一个 rank 在集合通信中等待，其余超时，`Engine core initialization failed`。说明融合路径在真实 MoE 调用里存在 shape/语义不匹配或某 rank 异常，需要单独定位（建议先写独立单测直接调 `fused_experts_impl` 对比输出，再上服务）。

回滚：`fused_moe.py.bak-actq` 已恢复，`grep act_quant_i8 = 0`，8 卡回到空闲。原型 kernel 文件 `act_quant_i8.py` 仍保留在 FGV `_metax/ops/` 下（未被引用，安全）。

## 下一步
1. 写独立单测：固定小 shape 调 `fused_experts_impl`，对比「原路径 vs 融合路径」输出（bf16 与 int8 量化后张量），确认 shape/stride/scale 布局；
2. 确认 `activation_enum`/`activation_out_dim`/`N` 在 GLM5 的真实取值，以及是否存在 clamp 需求；
3. 通过后再上服务测端到端（预期 MoE 部分收益 5-10%）。

## 证据
- 原型与测试：`18-quant/proto_act_quant.py`、`18-quant/act_quant_i8.py`
- 集成脚本：`18-quant/integrate.py`；失败日志：`18-quant/serve-noft.log`；回滚备份：`fused_moe.py.bak-actq`