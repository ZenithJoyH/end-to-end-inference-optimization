# act+quant 集成：单测通过，服务期集成仍被 NCCL 超时阻断（2026-11-23，mx-125）

## 单元测试（新增，已通过）

`18-quant/unit_test.py`：直接调 `flaggems_vllm.fused_experts_impl`，用 `FGV_FUSE_ACT_QUANT=0/1` 在同一进程内对比两条路径。

| 项 | 结果 |
|---|---|
| shape | (8,256) bf16，两条路径一致 |
| 输出最大绝对差 | **0.000e+00（bitwise 相同）** |
| allclose(rtol=1e-2, atol=1e-2) | True |
| 融合 act-quant vs 参考 | scale 最大差 3.7e-9，int8 不匹配 **0/2048** |

结论：小 shape 下**契约正确、数值 bitwise 一致**，说明 shape/stride/scale 布局与 GEMM2 期望匹配。

## 真实 shape 的单 kernel 测试（通过）
`18-quant/big_test.py`：直接调融合 kernel，覆盖真实 MoE 中间张量形状：
- rows=16384, n=2048 -> OK
- rows=16384, n=4096 -> OK
- rows=2048/512 多种 n -> OK（含 `view(-1, 2n)` 的 3D 视图路径）

## 服务级集成仍失败
把融合分支接回 `fused_moe.py` 后，引擎初始化阶段再次失败：
- 日志出现 `Engine core initialization failed`，伴随多个 rank 的 **ProcessGroupNCCL checkTimeout / DistBackendError**；
- 但日志中**没有任何 Python traceback** 提到 `act_quant_i8`/`fused_silu_mul_quant_i8`/shape 错误 → 不是逻辑异常，而是**卡住导致的集合通信超时**。

最可能的原因：初始化/graph capture 阶段，新引入的 Triton kernel 在某些 rank 上首次编译较慢，其它 rank 已进入 NCCL 集合通信 → 触发 60s 级超时。这与之前 mHC autotune 在 capture 期编译导致的现象同源。

## 当前状态
- `fused_moe.py` 已回滚（`.bak-actq` 恢复，`grep act_quant_i8 = 0`）；
- 融合 kernel `act_quant_i8.py` 与单测/压测脚本保留（未被引用）；
- 服务已停，8 卡空闲。

## 下一步（若要继续）
1. **先把融合 kernel 预热/编译挪到 capture 之前**：在 `fused_experts_impl` 首次调用（dummy run）时用代表性 rows/n 跑一次融合 kernel，或复用我们已有的 warmup 钩子；
2. 或者临时提高 NCCL 超时（`NCCL_TIMEOUT`/`VLLM_NCCL_TIMEOUT`）验证是否单纯是超时；
3. 通过后测端到端，预期 MoE 部分 5-10%。

## 证据
- 单测：`18-quant/unit_test.py`（输出 bitwise 一致）
- 大 shape：`18-quant/big_test.py`
- 集成/回滚：`18-quant/reapply.py`、`fused_moe.py.bak-actq`