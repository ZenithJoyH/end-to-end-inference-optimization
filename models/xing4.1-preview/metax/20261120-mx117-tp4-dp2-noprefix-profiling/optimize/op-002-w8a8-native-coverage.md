# op-002 W8A8 原生 ScaledGEMM 覆盖扩展

- 状态：superseded_by_op-005（op-002 的 8 shape 基线上再补 (2112,4096)）
- 分类：operator/replace
- 目标场景：p1024-d1024-c64-n64
- 目标阶段：prefill / mixed / decode
- 依赖：profile-001 / op-001

## 优化方向与瓶颈依据

profile-001 中 scaled_mm_kernel 累计 7,117.9 ms（31.15%），是最大单项；mixed 5,808 ms、decode 1,084 ms。检查安装 Plugin 后发现，W8A8 线性只有在权重 shape 属于：

----
weight.shape in ((8192, 1536), (9216, 4096))
----

时才走 mctlassEx.ScaledGEMM 原生路径；其余 shape 在 w8a8_linear.py 中 fallback 到 vLLM TritonInt8ScaledMMLinearKernel，也就是 scaled_mm_kernel。profile 的 service log 也出现 "Triton kernel JIT compilation during inference: scaled_mm_kernel"。

模型 TP4 下其他 W8A8 权重至少包括：

- Q A (1536,4096)
- KV A (576,4096)
- Q B (6144,1536)
- O proj (4096,4096)
- dense down (4096,4608)
- shared expert (4096,2048)

因此大部分 W8A8 线性仍在 Triton fallback，而不是原生 SDK。

## 优化内容与适用边界

只改安装 Plugin 的一个文件、一处 shape 白名单：

/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/impl/w8a8_linear.py

----
weight.shape in ((8192, 1536), (9216, 4096),
                 (1536, 4096), (576, 4096), (6144, 1536),
                 (4096, 4096), (4096, 4608), (4096, 2048))
----

保留 bias/params_dtype/INT8/FP32 scale/contiguous/C550 等全部既有 guard；MoE 3D 专家权重不经过该路径。回退方法：用 analysis/w8a8_linear.py.before 覆盖该文件并重启服务。

| 文件 | SHA-256 |
|---|---|
| 修改前 | 7f5f5e75f95a0472cf692ee14acec7c7a5728be558bc4e50053e21d8412d5921 |
| 修改后 | dee9a39e9cd74ef88d83587230179e13d88dd0d0fe201fd26f0bc711d9da2944 |

## 正确性与路径命中

- 同卡 M=32 逐 shape 对比 native 与 dequant FP32 参考：8 个 shape 均能运行，输出绝对值约 100–200 时 max_abs ≤ 0.515，mean_abs ≤ 0.030；与 Triton 输出 max_abs ≤ 0.5。属于 BF16 累加/顺序差异量级。
- 候选服务 P1024/D1024/C64/N64 共 2 个 measured 轮、每轮 64 请求全部成功，无 failed request。
- 服务日志没有推理错误；仅在显式 SIGTERM 停止时出现 EngineDeadError，属于 shutdown 时序，不是请求失败。
- 尚未做正式 GPQA/业务精度；当前只保留性能候选。

## 性能效果

同配置、非 prefix cache、TP4/DP2/EP8，vllm_profile.py --no-profile --runs 3 --warmup-rounds 1，两个 measured 轮取中位数：

| 角色 | 输出 token/s | median TTFT ms | median TPOT ms | median ITL ms |
|---|---:|---:|---:|---:|
| baseline（首次） | 438.35 | 45,726.5 | 101.14 | 94.43 |
| candidate（原生覆盖） | 635.96 | 15,034.2 | 85.78 | 80.59 |
| revert2（恢复原文件） | 523.63 | 21,513.3 | 101.06 | 94.37 |

- candidate vs revert2：输出吞吐 +21.5%，TTFT -30.2%，TPOT -15.1%，ITL -14.6%。
- candidate vs 首次 baseline：吞吐 +45.1%，TTFT -67.1%。
- baseline 初次与 revert2 之间有约 +19.5% 吞吐漂移，因此不采用首次 baseline 作为唯一对照；candidate 在两个 measured 轮（632.66 / 639.25 tok/s）均显著高于 revert2（513.41 / 533.72 tok/s），且 TPOT/ITL 的改善方向一致。
- profiler-on 数据不用于此表。

## 决定、风险与回退

- 决定：保留为性能候选，安装态已重新应用该白名单；正式精度、GPQA 和四场景验收未执行，accuracy_status=not_run。
- 风险：扩展 shape 覆盖后，原生 ScaledGEMM 的数值/边角 shape 未在整模所有层逐一验证；当前只验证了 8 个代表性 shape 和一次 64 请求负载。若精度异常，优先回退该文件。
- 另一个风险：当前只是本地安装态改动，尚未整理为可提交的 Plugin 补丁/测试；PR 前需补 shape guard 测试和多平台默认路径检查。
- 回退：cp analysis/w8a8_linear.py.before .../w8a8_linear.py，重启服务。

## 外部证据

/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-noprefix-opt-20261120-01/

- 修改前后备份：analysis/w8a8_linear.py.before
- 逐 shape 探测：analysis/w8a8_probe.py、w8a8_probe.out、w8a8_correct.py、w8a8_correct.out
- candidate 结果：profile-results-w8a8-native/**/diagnostic.json
- revert2 结果：profile-results-revert2/**/diagnostic.json
- 候选服务日志：service-w8a8-native.log
- sanity：sanity-w8a8-clean.json（SHA 111f14afe5e67d02c7618bd52e9b5c006ba4cb57622b85ed9d1fdf95781d0a53）

## Sanity 结果（2026-11-20 23:51）

按 op-002 安装态重启服务，发送 4 条 chat 请求，全部 HTTP 200：

- "5*(12-3)+10" → 内容含推理过程，最终答案 55，finish=stop
- "85 这个数字本身是多少" → 最终答案 85，finish=stop
- 冰箱/房间变热 → 正常中文解释，finish=length
- 冰与水密度 → 正常英文解释，finish=length

原始结果：sanity-w8a8-clean.json，SHA-256 111f14afe5e67d02c7618bd52e9b5c006ba4cb57622b85ed9d1fdf95781d0a53。
安装态文件 SHA-256 保持 dee9a39e9cd74ef88d83587230179e13d88dd0d0fe201fd26f0bc711d9da2944。
这些只是功能 sanity，不是正式精度。
