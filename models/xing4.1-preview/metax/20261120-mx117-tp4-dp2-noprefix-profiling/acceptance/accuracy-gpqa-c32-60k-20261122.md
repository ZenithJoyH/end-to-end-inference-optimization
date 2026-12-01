# GPQA Diamond 60K 预算 / thinking / C32 完整 198 题

- 状态：完整 198 题已执行；19 题在 3600s 单请求超时，lm-eval strict 以 179 题计分
- 模型：xing4.1-preview
- 服务：Xing4.1-Preview-opt，TP4×DP2×EP8，FULL_DECODE_ONLY，prefix cache 开启
- 评测镜像：harbor.baai.ac.cn/flageval/flageval-llmeval:v1

## 参数

- task：gpqa_diamond_generative_cot，198 题，limit=0，C32
- temperature=1.0，top_p=0.95，repetition_penalty=1.05
- max_gen_toks=60000，服务 max_model_len=65536
- 单请求 timeout=3600s，api_max_retries=1
- thinking 显式开启：`--default-chat-template-kwargs '{"enable_thinking": true}'`
- seed=42，offline=true

## 结果

| 指标 | 数值 | stderr | 计分口径 |
|---|---:|---:|---|
| exact_match,strict-match | **0.9050279329608939（90.50%）** | 0.02197 | 179 个非超时样本 |
| exact_match,flexible-extract | 0.46368715083798884（46.37%） | 0.03738 | 179 个非超时样本 |
| 若 19 个 timeout 全部按错误计入 198 | **162/198 = 81.82%** | — | 198 个样本 |

- `n-samples`: original=198, effective=198, timeout=19，refusal_rate=0.096
- samples 行数 396（strict/flexible 两个 filter），唯一 doc_id 198
- 19 个 timeout doc_id：12, 15, 47, 64, 71, 74, 79, 81, 88, 94, 99, 102, 115, 121, 127, 130, 145, 147, 185

## 提取与错题诊断

- strict 判对：162
- strict 判错、最终答案本身错：11
- strict 判错、回复中有正确最终答案但格式未命中：1（doc 181，gold D，strict [invalid]，flexible (D)）
- 无最终结论：24（其中 19 是 3600s timeout，5 是长 thinking/未写出最终答案）

修正 doc 181 的格式后 strict 约 163/179 = 91.06%（或 163/198 = 82.32%）。

## 与 30K 轮对比

| 轮次 | strict 官方口径 | 若 timeout 计错的 198 口径 |
|---|---:|---:|
| 30K，完整 198 | 67.68%（134/198，无 timeout） | 67.68% |
| 60K+thinking，198 | 90.50%（162/179） | 81.82%（162/198） |

在同样把异常样本计错的口径下，60K+thinking 相对 30K 提升约 **+14.1 个百分点**；若采用 lm-eval 官方排除 timeout 的口径，则为 90.50%。


## 19 个 timeout 的流式复现（2026-11-23）

从 samples 取回 19 个 timeout 题的完整 messages，在相同 60K/thinking 服务上以 C19 重新流式请求 600 秒：

- 19 题全部在 20–36 秒内收到第一个 token，之后持续输出，没有 0 token 或完全停滞的请求
- 600 秒内每题为 5,482–5,760 个流式 chunk、15–22K 字符
- doc 47、doc 99 在 10 分钟内自然结束并给出正确最终答案：
  - doc47 gold B，输出 "The best answer is B"
  - doc99 gold C，输出 "The best answer is C"
- 其余 17 题 600 秒时仍在 thinking，尚未写出最终答案
- 部分长尾出现重复/多语言乱码（如 doc74、doc121），属于退化推理，但仍在持续生成，不是进程 hang

结论：这 19 题不是死锁，而是**长 thinking + C32 下每请求约 8 token/s 的慢 decode**；60K token 生成需要约 2 小时，3600s 上限会把它们截断。复现证据：
/public-flash/jinghao/xing4.1-preview/08-eval/timeout_stream2.json

## 判定边界

- 本轮完整执行 198 题并生成 results/samples；但未预冻结正式 threshold，也未走 `formal_accuracy.py` 的 service manifest / image_lineage=verified / mount_parity=passed / acceptance gate。因此不能声明正式精度 gate 通过/失败。
- 19 个 timeout 是 3600s 上限造成的，不是服务崩溃；timeout 样本被 lm-eval 排除出 strict 分母。
- flexible-extract 仍不可靠（从 thinking 正文抓第一个字母），只作参考。

## 证据

运行根：`/public-flash/jinghao/xing4.1-preview/08-eval/`

| 文件 | SHA-256 |
|---|---|
| results_2026-11-22T16-48-20.088422.json | 022ddc4ba18288ee3822bbee52472665dd0472641a14170c40a2c0566bfad9de |
| samples_gpqa_diamond_generative_cot_2026-11-22T16-48-20.088422.jsonl | 81d43a9abea98cee2630a757119d048efe2b6f81e7d8ab28c0ce579313926828 |
| llm_config_gpqa_c32_60k.json | 3edbc7eaa822bccf249a112fca9d66bf62cb33a24d8a2449e71e0fb9b6511736 |
| service-acc60.log | 9f67cde0307806cd31f26199679c3772444be7ffcccd4efc572445f20f3a538a |
