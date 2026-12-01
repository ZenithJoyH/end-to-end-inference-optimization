# op-005 补齐 fused_qkv_a_proj W8A8 原生 GEMM

- 状态：candidate_retained_pending_accuracy
- 分类：operator/replace
- 目标场景：p1024-d1024-c64-n64
- 目标阶段：prefill / mixed / decode
- 依赖：op-002

## 优化方向与瓶颈依据

op-002 已把 8 个 W8A8 权重 shape 接入 mctlassEx.ScaledGEMM，但 post-op-002 profiling 仍看到 scaled_mm_kernel 1,441 ms（overall 2.59%），mixed 1,254 ms、decode 142 ms；decode 的 1,395 次调用正好是 45 层 × 31 个 graph-break 步，说明每层还有 1 个 W8A8 线性未命中原生路径。

在安装模型里核对到 fused_qkv_a_proj 的实际权重 shape 是 (2112, 4096)（q_a 1536 + kv_a 576 融合），而 op-002 白名单里分别写的是 (1536,4096)、(576,4096)，没有覆盖融合后的 (2112,4096)。

## 优化内容与适用边界

只改同一文件的一处 shape 白名单，在 op-002 基础上追加 (2112, 4096)。最终白名单为：

(8192,1536), (9216,4096), (1536,4096), (576,4096), (6144,1536), (4096,4096), (4096,4608), (4096,2048), (2112,4096)

保留 bias/params_dtype/INT8/FP32 scale/contiguous/C550 等全部既有 guard；MoE 3D 专家权重不经过该路径。

| 文件 | SHA-256 |
|---|---|
| 修改前原始文件 | 7f5f5e75f95a0472cf692ee14acec7c7a5728be558bc4e50053e21d8412d5921 |
| op-002（8 shape） | dee9a39e9cd74ef88d83587230179e13d88dd0d0fe201fd26f0bc711d9da2944 |
| op-005（9 shape） | 388306350cf1a7d1addc5d0b0ba4810b46ef25daa6aed70ba8d0280ae93877b7 |

回退：用 analysis/w8a8_linear.py.op002 覆盖安装文件并重启；完全回退用 w8a8_linear.py.before。

## 正确性与路径命中

- 单卡 native ScaledGEMM 对 (2112,4096) 的 M=8/32/1024/4096 均可运行；M=32 延迟 23.3 µs、M=4096 205.0 µs。与 dequant FP32 参考的 max_abs 约 0.50–0.55，属于 BF16 累加差异量级。
- A/B 服务均正常完成 64 请求 × 3 轮，无 failed request。
- 4 条 chat sanity 全部 HTTP 200；算术题得到 55 / 85，冰箱与冰密度解释正常。
- 正式 GPQA/业务精度未执行，accuracy_status=not_run。

## 性能效果

同配置 P1024/D1024/C64/N64，非 prefix cache，TP4/DP2/EP8，vllm_profile.py --no-profile --runs 3 --warmup-rounds 1。为保证归因做了 op-002 → op-005 → op-002 的 A/B/A，两个 measured 轮取中位数：

| 角色 | 输出 token/s | median TTFT ms | median TPOT ms | median ITL ms |
|---|---:|---:|---:|---:|
| op-002 A | 635.10 | 14,910.3 | 86.03 | 80.82 |
| op-005 | 672.90 | 14,315.4 | 80.97 | 76.13 |
| op-002 B | 634.86 | 15,153.2 | 85.83 | 80.59 |

op-005 相对两次 op-002 平均：

- 输出吞吐 +5.9%
- TTFT -4.9%
- TPOT -5.8%
- ITL -5.8%

两次 op-002 之间吞吐差异 <0.1%，TTFT 差异约 1.6%，说明本轮漂移很小，可以归因给 op-005。

## 决定、风险与回退

- 决定：保留为当前性能候选，安装态已恢复为 op-005 版本（SHA 38830635…）。
- 风险：新增 (2112,4096) 后，融合 QKV A 的数值/边界 shape 只做了单算子与 4 条 sanity，未跑整模全部层与正式精度。若精度异常，优先回退到 op-002 或原始文件。
- 仍需整理成可提交的 Plugin 补丁、shape guard 测试和多平台默认路径检查。
- 回退：analysis/w8a8_linear.py.op002 或 w8a8_linear.py.before。

## 外部证据

/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-op002-prof-20261121-02/

- A/B/A 结果：profile-results-op002a、profile-results-op005、profile-results-op002b
- 每角色服务日志：service-op002a.log、service-op005.log、service-op002b.log
- 单算子 shape 基准：analysis/qkv_bench.py、qkv_bench.out
- sanity：sanity-op005.json
- 安装态 SHA：capture/sha-*.txt
## GPQA 精度（2026-11-22）

完整 198 题、C32、temperature=1.0、top_p=0.95、repetition_penalty=1.05、enable_thinking=true（模板默认）、max_gen_toks=30000：

- strict-match exact_match = 0.6768（67.68%），stderr 0.0333
- flexible-extract = 0.3081（30.81%）
- 198/198 完成，0 timeout；约 39 题未形成可提取结论，主要是 30k 上限下 thinking 截断/格式

本轮未预冻结 threshold，也未走 formal gate（缺 image_lineage/mount_parity 与独立验收容器），因此只记录实测分数，不声明正式精度通过/失败。详见 acceptance/accuracy-gpqa-c32-20261122.md。
