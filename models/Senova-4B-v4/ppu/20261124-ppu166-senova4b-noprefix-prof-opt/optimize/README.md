# 20261124-ppu166-senova4b-noprefix-prof-opt / optimize

<!-- e2e:summary:start -->

- 案例：20261124-ppu166-senova4b-noprefix-prof-opt
- 当前状态：diagnostic_completed
- 当前候选：USE_FLAGGEMS 窄黑名单 BL-GM（GEMM 家族 + 顶层点/拷贝类 20 项）：3.217 req/s(+2.3%)、TPOT 16.94(-3.3%)、TTFT 2533(+5.5%)；已写入交付脚本 start-model-opt.sh；正式 accuracy gate 仍待环境修复
- 下一步：run formal accuracy gate when lm_eval stack is usable; then decide deployment

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| prof-001 | diagnostic_completed | chat-1024-1024-c64-n128 | [prof-001.md](prof-001.md) |
| c1-nofg | retained_candidate | chat-1024-1024-c64-n128 | [c1-nofg.md](c1-nofg.md) |
| c2-fg0-mnbt16384 | not_retained | chat-1024-1024-c64-n128 | [c1-nofg.md](c1-nofg.md) |
| final-verify | reproduced | chat-1024-1024-c64-n128 | [c1-nofg.md](c1-nofg.md) |
| op-gemm-splitk | not_retained | gemm-m64-decode-suite | [op-gemm-splitk.md](op-gemm-splitk.md) |
| gdn-001 | diagnostic_completed | chat-1024-1024-c64-n128 | [gdn-001-attribution.md](gdn-001-attribution.md) |
| delivery-launcher | delivered | chat-1024-1024-c64-n128 | [delivery-launcher.md](delivery-launcher.md) |
| flaggems-002 | retained_candidate | chat-1024-1024-c64-n128 | [flaggems-002-blacklist.md](flaggems-002-blacklist.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|
| chat-1024-1024-c64-n128 | candidate | request_throughput | 3.2403 | req/s | c1 fresh instance 3 rounds mean (final1-3), 128/128 success |
| chat-1024-1024-c64-n128 | candidate | output_throughput | 3318.16 | output tok/s | c1 fresh instance 3 rounds mean |
| chat-1024-1024-c64-n128 | candidate | mean_ttft_ms | 2079.32 | ms | c1 fresh instance 3 rounds mean |
| chat-1024-1024-c64-n128 | candidate | mean_tpot_ms | 17.254 | ms | c1 fresh instance 3 rounds mean |
| chat-1024-1024-c64-n128 | candidate | p99_ttft_ms | 4470.67 | ms | c1 fresh instance 3 rounds mean |
| accuracy-replay | guard | gpqa_diamond_exact_match | 0.4242 | ratio | 198 formal acceptance docs replayed, answer-letter filter; baseline replay 0.4293 equals formal 0.4293; threshold 0.40 |
| accuracy-replay | guard | mmlu_abstract_algebra_exact_match | 0.68 | ratio | 100 formal acceptance docs replayed; baseline replay 0.68 equals formal 0.68; threshold 0.55 |
| gemm-m64-decode-suite | diagnostic | gemm_full_pass_vendor_ms | 7.347 | ms | 129 GEMM / 8.402 GB 冷权重全通，3 次中位 |
| gemm-m64-decode-suite | diagnostic | gemm_full_pass_hybrid_ms | 7.142 | ms | vendor + Triton split-K 按 shape 混合，3 次中位 |
| gemm-m64-decode-suite | diagnostic | cold_read_roof_tbs | 1.68 | TB/s | 2 GB 自写流式读 kernel 冷权重实测 |
| gdn-decode-b64 | diagnostic | gdn_recurrent_kernel_profiled_ms_step | 2.895 | ms | 服务 profiler，24 次/step，56 个满 batch step 均值 |
| gdn-decode-b64 | diagnostic | gdn_recurrent_kernel_isolated_ms_step | 2.03 | ms | 同 shape 隔离复测 84.5us/layer × 24，1.59 TB/s |
| gdn-decode-b64 | diagnostic | gdn_state_traffic_gb_step | 3.22 | GB | 24 层 × 64seq×32HV×128×128×2B×2 (bf16 读+写) |

<!-- e2e:summary:end -->

## 当前进展

- 案例：Senova-4B-v4（Qwen3.5-4B 架构），PPU-166，单卡 TP1 PPU-ZW810E，graph
  FULL_AND_PIECEWISE，prefix cache off，1024/1024 C64 N128。
- 已完成：源适配交付只读核验、独立优化容器复刻（image lineage verified / mount parity passed）、
  无 profiler 基线复测（与适配期正式性能差 <3%）、图模式 steady-state profiling（热点算子 + shape，
  含 eager shape 归因）、2 个候选实验、候选跨实例复测、chat 模式数值对比与验收样本重放精度守护。
- **当前候选：`VLLM_FL_FLAGOS_BLACKLIST` 窄黑名单**（GEMM 家族 + 顶层点/拷贝类共 20 项；
  相比全量 `USE_FLAGGEMS=0` 改动面显著收窄，保留 rms_norm/rotary/silu/gelu 等无害 FlagGems 算子）。
  同窗口 A/B：3.146→3.217 req/s（+2.3%）、mean TPOT 17.52→16.94 ms（-3.3%）、
  mean TTFT 2400→2533 ms（+5.5%，代价）、p99 TTFT 4665→4603 ms；精度守护同下。
  历史候选 `USE_FLAGGEMS=0`（全关，吞吐 +2.9% / TTFT -8.7%）作为对照保留记录。主场景
  req/s 3.136→3.240（+3.3%）、out tok/s 3211.7→3318.2（+3.3%）、mean TTFT
  2598.8→2079.3 ms（-20.0%）、mean TPOT 17.385→17.254 ms（-0.8%）；固定 seed 128/128 成功。
  精度守护（正式验收样本重放）：GPQA 0.4242（门槛 0.40）、MMLU 0.6800（门槛 0.55），
  基线重放精确复现正式分数；答案一致率 GPQA 98.5%、MMLU 100%。正式 accuracy gate 因容器
  lm_eval/datasets/numpy 环境互斥未执行，待修复后补跑。

## 实验索引

| 实验 | 方向 | 场景/阶段 | 主要变量 | 性能效果 | 正确性 | 决定 |
|---|---|---|---|---|---|---|
| [prof-001](prof-001.md) | profiling | decode/prefill/mixed | 无（诊断采集） | — | — | 归因完成 |
| [c1-nofg](c1-nofg.md) | operator/replace | 1024/1024 C64 N128 | USE_FLAGGEMS=0 | +3.3% 吞吐，TTFT -20.0%，TPOT -0.8% | 重放 GPQA 0.4242≥0.40、MMLU 0.6800≥0.55；chat 模式 10/10 文本与 top-1 一致 | **retained candidate** |
| [c2-fg0-mnbt16384](c1-nofg.md) | framework/调度 | 同场景 | c1 + max-num-batched-tokens 16384 | 吞吐不变，TTFT +31%（vs c1），TPOT -3.5%（vs c1） | 未测 | not retained |
| [op-gemm-splitk](op-gemm-splitk.md) | operator/split-K-stream-K | M=64 decode GEMM 算子树 | 自写 Triton split-K + graph-opaque custom op | vendor 全通 7.35 ms/1.14 TB/s（读 roof 1.68）；混合 7.14 ms(-2.8%)，服务 E2E 无收益 | 数值一致（捕获/重放） | not retained |
| [gdn-001](gdn-001-attribution.md) | operator/attribution | GDN decode（B=64） | 归因 + 非 packed 路径 A/B | recurrent 2.895 ms/step（profiled），隔离 2.03-2.20 ms/step = 1.59 TB/s（读 roof 95%）；update 路径 TPOT 18.34（-6.3%） | — | diagnostic_completed |
| [flaggems-002](flaggems-002-blacklist.md) | operator/replace | 主场景 | 窄黑名单 BL-GM（GEMM 家族 + 顶层点/拷贝类 20 项）替代 USE_FLAGGEMS=0 | 3.217 req/s(+2.3%)、TPOT 16.94(-3.3%)、TTFT 2533(+5.5%)，相对全关 c1 吞吐 -0.7% | chat 10/10 一致、maxerr 0.185；重放 GPQA 0.4242 / MMLU 0.6800 | **retained candidate** |
| [delivery-launcher](delivery-launcher.md) | delivery | 主场景 | start-model-opt.sh | 已更新为 BL-GM 黑名单版本（sha256 49e31a28…）；冒烟 3.194/3.217 req/s、TPOT 17.22/16.95 ms | 冒烟 128/128 | delivered |

## 瓶颈与证据

| 阶段 | 结论 | 证据 |
|---|---|---|
| Decode（batch 64） | 访存主导：每 step GPU 14.14 ms = GEMM 7.03（49.7%）+ GDN decode 2.73（19.3%）+ flash attn 2.20（15.5%）+ lm_head 1.07（7.5%）；另有 3.25 ms/step CPU 空隙。权重 8.4 GB + KV 4.3 GB + GDN 状态 3.2 GB ≈16 GB/step，实测 copy 1.89 TB/s → 下界 ≈8.4 ms | [prof-001](prof-001.md)，远端 02-profile/traces-graph |
| Prefill（8192 chunk） | 557 ms/chunk：GEMM 405 ms（73%）、GDN prefill 61 ms（11%）、flash 47 ms（8%）；≈14.7k tok/s | 同上 |
| 形状 | M=64 GEMM：gate_up [64,2560]x[18432,2560]、down [64,9216]x[2560,9216]、GDN in [64,2560]x[12288,2560]、qkv [64,2560]x[10240,2560]；GDN state [64,32,128,128]；lm_head [64,2560]x[248320,2560] | eager 实例 shape census |

## 关键对比（主场景 1024/1024，C64，N128，prefix cache off）

| 配置 | req/s | out tok/s | mean TTFT | p99 TTFT | mean TPOT | 轮次 |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 3.136 | 3211.7 | 2598.8 ms | 4694.7 ms | 17.385 ms | 3（4 轮去首轮） |
| candidate c1（4 轮） | 3.233 | 3311.0 | 2021.0 ms | 4473.8 ms | 17.350 ms | 4 |
| candidate c1（新实例 3 轮） | **3.240** | **3318.2** | **2079.3 ms** | **4470.7 ms** | **17.254 ms** | 3 |

## 交付物

- 优化版启动脚本：`/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/start-model-opt.sh`
  （sha256 `49e31a28…`，使用 BL-GM 窄黑名单；原冻结 `start-model.sh` 未改动）。
  说明见 [flaggems-002-blacklist.md](flaggems-002-blacklist.md) 与远端 `09-flaggems-blacklist/`、
  `08-delivery/`。
- 不要使用：`USE_FLAGGEMS=0`（过宽）、含 embedding/gather/topk/argmax/attention 的黑名单
  （吞吐掉到 0.9–1.7 req/s）、60+ 项全量黑名单（启动即 CUDA illegal memory access）。

## 请求示例（examples/）

- `examples/demo_request.py`（仅标准库）/ `examples/demo_request.sh`（curl + python）：
  对 `start-model-opt.sh` 启动的服务（默认 `http://127.0.0.1:18081`，model `senova-4b-v4`）发请求。
  要点：`enable_thinking=false`、`temperature=0`、Read Twice = 把渲染后的完整问题在同一 user
  message 里重复两次；`logprobs/top_logprobs` 可直接读下一个 token 的决策分布。
- 远端同一份：`/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/examples/` 与
  `07-opt-20261124-noprefix-prof-opt/10-examples/`。

## 失败/未采用经验

- c2：把 max-num-batched-tokens 提到 16384 只换到 TPOT -3.5%，TTFT 反而 +31%（vs c1），
  总吞吐不变；不保留。
- MTP speculative decoding 不可行：checkpoint 无 mtp 权重。
- 正式 accuracy gate 当前无法执行：容器 numpy 1.26.4 与 pyarrow（要求 numpy≥2）/
  datasets 4.8.5 与 lm_eval（要求 datasets<4）互斥；源容器同样存在，属环境既有问题。
  已用正式验收样本重放替代，并验证重放能精确复现正式分数。
- GDN decode update 路径（`VLLM_ENABLE_FLA_PACKED_RECURRENT_DECODE=0`）：TPOT 18.34 vs packed
  17.25 ms（+6.3%），已否决；packed 路径保留。
- M=64 GEMM split-K/stream-K 特化（op-gemm-splitk）：vendor BLAS 已在读 roof 的 68%；
  自写 Triton split-K 仅在 down(+8%)、qkv(+3%) 上小幅胜出，在 gate_up(-17%)、lm_head(-15%)
  上落后；混合全通 7.14 vs 7.35 ms（-2.8%），服务 E2E 无可测量收益（TPOT 17.30 vs 17.25）。
  FlagGems stream-K（0.22–0.61 TB/s）与 vendor 环境开关（IGEMM_SPLITK_*、ACBLAS_GEMM_*、
  DEFAULT_WORKSPACE_BYTES）全部无效。→ 不保留；接近 roof 需 vendor/汇编级实现。

## 下一步

1. 环境修复后补跑 formal accuracy gate（GPQA diamond + MMLU abstract_algebra，Read Twice）。
2. GDN decode（gdn-001）：kernel 本身已到 state 读写带宽的 95%，调参无收益；可行方案为
   P1 conv1d_update 融合（-0.8~1.0% TPOT）与 P2 FP8 state（理论 -5~6% TPOT，需精度门禁，先做离线仿真）。
   GEMM split-K 已证伪（op-gemm-splitk）；decode 主机侧 3.25 ms/step 空隙仍待分析。
3. 若要把 `USE_FLAGGEMS=0` 作为平台默认，需在其它模型（至少 BGE-reranker 已同向）回归；
   与 BGE 案例的 `USE_FLAGGEMS=0` 结论方向一致。

## 2026-12-01 本地记录审计

本案例 2 个过程文件已按原目录层级归档至[本地归档副本](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/files/models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt>)，逐文件原路径、大小和 SHA-256 见[迁移清单](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/migration-manifest.json>)；另保留[原模型记录备份](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/before-models.zip>)。

原脚本、JSON、patch 与日志逐字节保存，历史命令和远端证据路径保留原文；旧相对路径通过清单映射到归档副本。未修改实验数值、保留/回退决定、契约内容或验收状态。归档位于本机 Git 忽略的 `.cache/`，不是远端长期备份；复现前先校验并恢复到新的检查目录，不直接执行历史脚本。
