# op-103 EP 通信 / MoE overlap

- 状态：blocked_infeasible（三种 DeepEP a2a backend 均无法在本镜像启动）
- 分类：framework/communication
- 场景：4K1K C128 D1024（TP4×DP2×EP8）
- Host：mx-119 / xing4.1-preview

## 背景

profile-001（C64）显示 EP 通信占比较重：

- `mcclKernel_AllGather_RING_SIMPLE_Sum_int8` 8.49 s，11.50%，2672 次，p50 3.18 ms
- `mcclKernel_ReduceScatter_FC8_Sum_mccl_bfloat16` 2.76 s，3.74%
- decode 段 `mcclKernel_Broadcast_RING_LL_Sum_int8` 0.468 s，占 decode 43.7%

假设：把 MoE dispatch/combine 从 AgRs 换成 DeepEP（HT/LL）可减少通信并实现通信-计算 overlap。

## 实验与结果

同一服务配置（TP4/DP2/EP8、block 64、max-model-len 65536、max-num-batched-tokens 4096、FULL_DECODE_ONLY、no-prefix-cache），仅替换 `--all2all-backend`：

| backend | 结果 | 根因 |
|---|---|---|
| `deepep_low_latency` | 启动失败 | `ValueError: FL W8A8 MoE currently requires the standard activation format; batched-experts dispatch is not supported` |
| `deepep_high_throughput` | 启动失败 | `TypeError: Buffer.__init__() got an unexpected keyword argument 'explicitly_destroy'` |
| `deepep_v2` | 启动失败 | `AssertionError: The installed DeepEP predates v2 (no ElasticBuffer)` |

代码定位：

- `use_batched_activation_format` 仅在 `deepep_low_latency` / `nixl_ep` 下为 True（`vllm/model_executor/layers/fused_moe/config.py:1057`）。
- FL W8A8 MoE 适配器明确拒绝 batched activation format（`vllm_fl/quantization/w8a8/moe.py:74-99`），而本模型是 W8A8 量化的 MoE，因此 LL 路径结构性不兼容。
- HT 路径走 `DeepEPHTAll2AllManager`，但镜像内 `deep_ep` 版本早于 vLLM 0.32 期望的 Buffer API（缺 `explicitly_destroy`）。
- v2 路径需要 ElasticBuffer，当前 `deep_ep` 无此符号。

## AgRs 基线（C128 / D1024，runs=3 warmup=2）

| 角色 | throughput tok/s | TTFT ms | TPOT ms |
|---|---:|---:|---:|
| baseline（allgather_reducescatter） | 412.33 | 17,635.1 | 135.23 |
| 参考：series2 baseline（同配置） | 428.52 | 17,589.7 | 133.41 |
| 参考：series2 candidate（op-102 triton） | 428.22 | 18,429.7 | 132.68 |

AgRs 基线的轮间漂移约 ±3–4%，后续任何 op-103 候选都需要在这个带外才有意义。

## 结论

- 在当前镜像（vllm 0.32.0 + deep_ep 旧版 + FlagGems W8A8 MoE）下，**DeepEP 三条路径都不可用**，op-103 无法以“换 all2all backend”的形式落地。
- 要推进 op-103，必须先满足下面任一前置条件：
  1. 升级 `deep_ep` 到与 vLLM 0.32 匹配的版本（支持 `Buffer(explicitly_destroy=...)` 与 v2 ElasticBuffer），再试 HT/v2；
  2. 给 FlagGems W8A8 MoE 适配器实现 batched-activation-format 支持，才能用 `deepep_low_latency`；
  3. 走 NVLink/CUDA 专属的 `mori_*` / `nixl_ep` / `flashinfer_*`——在 MetaX 上不可用。
- 在上述前置条件满足前，EP 通信优化只能停留在 AgRs 内部调优（例如减少 dispatch 次数、调整 chunk/EP 布局），不属于本轮可执行范围。

## 证据

/public-flash/jinghao/xing4.1-preview/09-profiling-mx119/xing41-mx119-tp4-dp2-4k1k-prof-20261123-01/

- `service4-candidate.log`（deepep_low_latency 失败）
- `service5-candidate.log`（deepep_high_throughput 失败）
- `service6-v2.log`（deepep_v2 失败）
- `run_103.out`、`run_103ht.out`、`run_103v2.out`
- `profile-results4-baseline/`（AgRs 基线）