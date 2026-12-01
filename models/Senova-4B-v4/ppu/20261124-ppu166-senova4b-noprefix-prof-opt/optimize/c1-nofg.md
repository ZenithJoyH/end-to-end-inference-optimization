# c1-nofg / c2-fg0-mnbt16384 — 非 prefix cache 服务优化实验

日期：2026-11-24。远端：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/07-opt-20261124-noprefix-prof-opt/03-experiments/

## 契约

| 项 | 值 |
|---|---|
| 场景 | openai-chat，1024 in / 1024 out，max-concurrency 64，128 prompts，ignore-eos，temperature 默认（与基线一致） |
| 服务 | 独立优化容器，PPU11，端口 18201，mml 262144，max-num-seqs 256，gmu 0.95，graph FULL_AND_PIECEWISE，`--no-enable-prefix-caching` |
| 指标 | 主：req/s、out tok/s；守护：mean/p99 TTFT、mean TPOT、128/128 成功、精度重放 |
| 停止条件 | 4 轮完成且 128/128 成功；c1 另在全新实例复测 3 轮 |

## c1：USE_FLAGGEMS=0（retained candidate）

- 变量：环境变量 `USE_FLAGGEMS=0`（vllm-plugin-FL 关闭 FlagGems ATen 替换，GEMM/pointwise 走
  PPU vendor/native + inductor 路径）。其余启动参数与基线完全一致。
- 结果（4 轮）：3.233 req/s，3311.0 out tok/s，mean TTFT 2021.0 ms，p99 TTFT 4473.8 ms，
  mean TPOT 17.350 ms，128/128 成功。
- 跨实例复测（新实例 3 轮）：3.240 req/s，3318.2 out tok/s，mean TTFT 2079.3 ms，
  p99 TTFT 4470.7 ms，mean TPOT 17.254 ms，128/128 成功。
- 相对基线（3.136 / 3211.7 / 2598.8 / 4694.7 / 17.385）：吞吐 +3.1~3.3%，mean TTFT -20.0~-22.2%，
  mean TPOT -0.2~-0.8%，p99 TTFT -4.8%。
- 机制：decode kernel 路径不变（GEMM 已走 vendor），收益集中在 prefill：关闭 FlagGems 对
  prefill 侧 ATen op 的替换后 TTFT 明显下降；TPOT 基本不变。
- 数值/精度守护：
  - chat 模板（enable_thinking=false）greedy：10/10 文本一致、所有位置 top-1 token 一致，
    top-5 logprob 最大绝对差 0.185。
  - 正式验收样本重放（GPQA 198 + MMLU 100）：基线重放精确复现正式分数（0.4293 / 0.6800）；
    c1 为 GPQA 0.4242（-0.51 pt，3/198 答案改变）、MMLU 0.6800（100/100 一致），
    均高于验收门槛（0.40 / 0.55）。
- 证据：03-experiments/c1-nofg/bench/c1{1..4}.json、04-verify/final-bench/final{1..3}.json、
  04-verify/c1-vs-baseline-chat-numeric.json、04-verify/accuracy-replay.json。

## c2：c1 + max-num-batched-tokens 16384（not retained）

- 变量：在 c1 基础上 `--max-num-batched-tokens 16384`（默认 8192）。
- 结果（4 轮）：3.233 req/s，3311.0 out tok/s，mean TTFT 2646.1 ms，p99 TTFT 4443.1 ms，
  mean TPOT 16.75 ms。
- 相对 c1：吞吐不变，mean TTFT +31%，mean TPOT -3.5%。属调度权衡（更大 prefill chunk 让
  decode 更少被小块 prefill 打断，但首 token 更晚），不作为候选保留。
- 备注：增大 batched-tokens 会改变 torch.compile 范围（compile_ranges_endpoints 8192→16384），
  首次启动需重编译；未出现 BGE 案例中 65536 档的灾难性退化。
- 证据：03-experiments/c2-fg0-mnbt16384/bench/c2{1..4}.json。

## 未采用/失败方向

- MTP speculative decoding：权重无 mtp 张量，不可行。
- 正式 accuracy gate：容器 lm_eval 依赖栈（datasets 4.8.5 vs lm_eval<4；numpy 1.26.4 vs pyarrow≥2）
  互斥，无法起跑；源容器同样存在，属环境既有问题。已用正式样本重放替代并验证重放有效性。
