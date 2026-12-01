# Senova-4B-v4 / PPU-166：非 prefix cache 下的 profiling 与 FlagGems 后端替换

- 日期：2026-11-24
- 平台 / Host：平头哥 PPU / PPU-166，单卡 TP1（PPU11）
- 模型：Senova-4B-v4（Qwen3.5-4B 架构：24 层 GatedDeltaNet linear_attention + 8 层 full_attention，
  hidden 2560，GQA 16/4，head_dim 256，MLP 9216，vocab 248320；纯文本，视觉塔未使用）
- 服务：vLLM 0.32.0 + vllm-plugin-FL 5.0.0-dev + FlagGems 5.5.0-dev + FlagTree 0.7.0+ppu，
  graph `FULL_AND_PIECEWISE`，bf16，max-model-len 262144，max-num-seqs 256，prefix cache off
- 主记录：[optimize](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/optimize/README.md) ·
  [baseline](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/baseline/README.md) ·
  [acceptance](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/acceptance/README.md)

## 结论

1. Decode（batch 64）是主耗时且访存主导：GPU 14.14 ms/step 中 **GEMM 7.03 ms（49.7%）**、
   **GDN decode 2.73 ms（19.3%）**、flash attention 2.20 ms（15.5%）、lm_head 1.07 ms（7.5%），
   另有约 3.25 ms/step 主机侧空隙（wall TPOT 17.39 ms）。
   每 step 权重 8.4 GB + KV ≈4.3 GB + GDN 状态 ≈3.2 GB ≈16 GB；实测 copy 带宽 1.89 TB/s，
   下界 ≈8.4 ms/step → 当前约 60% 效率。
2. 关键 shape：M=64 GEMM（gate_up [64,2560]x[18432,2560]、down [64,9216]x[2560,9216]、
   GDN in_proj [64,2560]x[12288,2560]、qkv [64,2560]x[10240,2560]）；GDN 状态
   [64,32,128,128]；lm_head [64,2560]x[248320,2560]；prefill 侧 M=8192/chunk=64。
   M=64 GEMM 微基准 1.13-1.29 TB/s，是 decode 最大可优化面。
3. 保留候选 **`USE_FLAGGEMS=0`**（关闭 FlagGems ATen 替换，GEMM/pointwise 走 PPU vendor/native）：
   主场景 req/s 3.136→**3.240（+3.3%）**、out tok/s 3211.7→**3318.2（+3.3%）**、
   mean TTFT 2598.8→**2079.3 ms（-20.0%）**、mean TPOT 17.385→17.254 ms（-0.8%）。
   收益集中在 prefill（TTFT 明显下降），decode kernel 路径不变。
4. 精度守护（正式验收样本重放，GPQA 198 + MMLU 100）：基线重放精确复现正式分数
   （0.4293 / 0.6800）；候选 GPQA **0.4242**（≥0.40）、MMLU **0.6800**（≥0.55），
   GPQA 3/198 答案改变（一致率 98.5%），MMLU 100/100 一致。
5. 调度候选 `max-num-batched-tokens 16384` 不保留：吞吐不变、TTFT +31%（vs 候选）、
   TPOT -3.5%，属权衡。

## 算子级实验（未保留）

- M=64 decode GEMM split-K/stream-K 特化：vendor BLAS 全通 8.402 GB = 7.35 ms / 1.14 TB/s
  （实测冷权重读 roof 1.68 TB/s，达 68%）。自写 Triton split-K 仅 down(+8%)、qkv(+3%) 胜出，
  gate_up(-17%)、lm_head(-15%) 落后；按 shape 混合全通 7.14 ms（-2.8%）。
- graph-opaque custom op 集成后服务 E2E 无可测量收益（TPOT 17.30 vs 17.25 ms），已回退。
- FlagGems stream-K（0.22-0.61 TB/s）与 vendor split-K/workspace 环境开关全部无效。
- 结论：接近 roof 需 vendor/汇编级实现；算子级下一步优先 GDN decode 与主机侧空隙。

## GDN decode 归因（gdn-001）

- recurrent kernel：服务 profiler **24×120.6 µs = 2.895 ms/step**（占 profiled decode GPU 20.5%），
  加 conv1d_update(0.175) 与 launch(≈0.10) 后 GDN 路径 ≈3.17 ms/step。
- 同 shape 隔离复测 84.5–91.5 µs/layer（2.03–2.20 ms/step）= **1.59 TB/s**（读 roof 1.68 的 95%）；
  state 流量 3.22 GB/step（bf16），kernel 调参（BV/warps/stages）全部更慢 → 内核已到带宽上限。
- 服务内比隔离慢 32–43%，但所有 kernel 同样慢约 25% → 服务上下文放慢，非 kernel 配置问题。
- 非 packed（update）路径实测 TPOT 18.34 vs packed 17.25（+6.3%）→ 否决。
- 可行方案：P1 conv1d_update 融合（-0.8~1.0% TPOT，低风险）；P2 FP8 state（理论 -5~6% TPOT，
  需私有 kernel + 1024 步递推精度门禁）；P3 gating 预计算（<0.05 ms，低优先）。
- 记录：[gdn-001](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/optimize/gdn-001-attribution.md)

## FlagGems 窄黑名单（flaggems-002，替代全量关闭）

- 用户要求不要用 `USE_FLAGGEMS=0` 全关，改为黑名单只关有害算子。本容器 plugin 把
  `VLLM_FL_FLAGOS_BLACKLIST` 应用到 FlagGems **ATen 注册层**（`flag_gems.enable(unused=…)`），实测生效。
- 7 组配置扫描结论：**只黑 GEMM 家族**（mm/addmm/bmm/matmul/linear/*_out）即拿到主要收益
  （prefill GEMM 换 vendor ACBLAS，kernel 数 1152→512）；再叠加顶层点/拷贝类 20 项最平衡。
- 保留 BL-GM（20 项）同窗口 A/B：3.146→**3.217 req/s（+2.3%）**、mean TPOT 17.52→**16.94 ms
  （-3.3%）**、p99 TTFT 4665→4603 ms，代价 mean TTFT 2400→2533 ms（+5.5%）；对照全关
  `USE_FLAGGEMS=0` 为 3.239 / 2192 / 17.16。
- 反例：黑名单含 embedding/gather/topk/argmax/flash-attention → 吞吐掉到 0.9–1.7 req/s；
  60+ 项全量黑名单 → 启动即 CUDA illegal memory access。
- 精度：chat greedy 10/10 一致（maxerr 0.185）；正式样本重放 GPQA 0.4242(≥0.40)、MMLU 0.6800(≥0.55)。
- 交付脚本已切换为该配置：[start-model-opt.sh](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/optimize/flaggems-002-blacklist.md)；
  记录见 [flaggems-002](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/optimize/flaggems-002-blacklist.md)。

## 交付

- 优化版启动脚本：`/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/start-model-opt.sh`
  （设置 `VLLM_FL_FLAGOS_BLACKLIST` 窄黑名单；原脚本未改动，仍为适配/验收基线）。
  用法：`./start-model-opt.sh`（prefix cache 开）/ `./start-model-opt.sh --performance`（关，
  本案例性能数字均为该模式）。冒烟 3.242 req/s、mean TPOT 17.19 ms，与 c1 一致。
- 记录：[delivery-launcher.md](../../../models/Senova-4B-v4/ppu/20261124-ppu166-senova4b-noprefix-prof-opt/optimize/delivery-launcher.md)

## 适用边界

- 仅限本 host/卡/独立优化容器、graph FULL_AND_PIECEWISE、prefix cache off、
  1024/1024 C64 N128 与已测 shape。
- 未覆盖多卡 TP/PP、视觉输入、>1k 长上下文吞吐、fp16。
- 正式 accuracy gate 未执行：容器 lm_eval 依赖栈（datasets 4.8.5 vs lm_eval<4；
  numpy 1.26.4 vs pyarrow≥2）互斥，源容器同样存在，属环境既有问题；已用正式样本重放替代，
  并验证重放对基线能精确复现正式分数。
- 未保留代码级 patch；`USE_FLAGGEMS=0` 是运行环境变量候选，若作为平台默认需跨模型回归。