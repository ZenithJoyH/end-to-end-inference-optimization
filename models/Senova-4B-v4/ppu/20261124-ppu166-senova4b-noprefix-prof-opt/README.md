# 20261124-ppu166-senova4b-noprefix-prof-opt

Senova-4B-v4 在 PPU-166 上的非 prefix cache profiling 与优化案例（诊断轮）。

- 模型：Senova-4B-v4（Qwen3.5-4B 架构；32 层 = 24 层 GatedDeltaNet linear_attention + 8 层
  full_attention；hidden 2560；16 Q / 4 KV heads，head_dim 256；MLP inter 9216；vocab 248320；
  tied embedding；视觉塔未使用；权重无 MTP 张量）
- Host：PPU-166（16 × PPU-ZW810E 96 GiB，本案例使用 PPU11，TP1）
- 栈：vLLM 0.32.0 + vllm-plugin-FL 0.5.0-dev + FlagGems 5.5.0-dev + FlagGems-vllm 0.3.0 +
  FlagTree 0.7.0+ppu / torch 2.13.0 / bf16
- 服务：minimal launcher（python -m vllm.entrypoints.openai.api_server），max_model_len 262144、
  max_num_seqs 256、gpu_memory_utilization 0.95、graph FULL_AND_PIECEWISE、`--no-enable-prefix-caching`
- 远端记录：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/07-opt-20261124-noprefix-prof-opt/

## 结论

1. Decode（batch 64）是主耗时且访存主导：GPU 14.14 ms/step，其中 GEMM 7.03 ms（49.7%）、
   GDN decode 2.73 ms（19.3%）、flash attention 2.20 ms（15.5%）、lm_head 1.07 ms（7.5%），
   另有约 3.25 ms/step 主机侧空隙。
2. 保留候选 `USE_FLAGGEMS=0`：吞吐 +3.3%，mean TTFT -20.0%，TPOT -0.8%；验收样本重放
   GPQA 0.4242（≥0.40）、MMLU 0.6800（≥0.55）。正式 accuracy gate 因容器环境问题待补跑。
3. 调度候选 max-num-batched-tokens 16384 不保留（TTFT 回退，吞吐不变）。

## 目录

- [baseline](baseline/README.md)：基线冻结与复测
- [optimize](optimize/README.md)：profiling、候选实验、精度守护
- [acceptance](acceptance/README.md)：本轮未做正式验收（诊断轮）

## 2026-12-01 本地记录审计

本案例 2 个过程文件已按原目录层级归档至[本地归档副本](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/files/models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt>)，逐文件原路径、大小和 SHA-256 见[迁移清单](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/migration-manifest.json>)；另保留[原模型记录备份](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/before-models.zip>)。

原脚本、JSON、patch 与日志逐字节保存，历史命令和远端证据路径保留原文；旧相对路径通过清单映射到归档副本。未修改实验数值、保留/回退决定、契约内容或验收状态。归档位于本机 Git 忽略的 `.cache/`，不是远端长期备份；复现前先校验并恢复到新的检查目录，不直接执行历史脚本。
