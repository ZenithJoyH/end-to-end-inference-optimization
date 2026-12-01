# GPQA Diamond 64K token 预算 / thinking / C32（incomplete）

- 状态：incomplete（190/198 完成，4 个长上下文请求挂起，未生成最终 results/samples）
- 模型：xing4.1-preview
- 服务：Xing4.1-Preview-opt，TP4×DP2×EP8，FULL_DECODE_ONLY，prefix cache 开启
- 评测镜像：harbor.baai.ac.cn/flageval/flageval-llmeval:v1

## 参数

- task：gpqa_diamond_generative_cot，完整 198 题，limit=0，C32
- temperature=1.0，top_p=0.95，repetition_penalty=1.05
- max_gen_toks=64000；服务 max_model_len=65536
- thinking 显式开启：服务启动参数 `--default-chat-template-kwargs '{"enable_thinking": true}'`，日志实际解析为 `default_chat_template_kwargs: {'enable_thinking': True}`
- seed=42，offline=true，数据集 Idavidrein/gpqa / gpqa_diamond / train

## 结果（不完整）

progress_score.log 最后阶段：

| completed | strict | flexible |
|---:|---:|---:|
| 180/198 | 157/180 = 87.22% | 73/180 = 40.56% |
| **190/198** | **163/190 = 85.79%** | **77/190 = 40.53%** |

之后 cache 达到 194/198，但最后 4 个请求长期停留在生成状态：

- vLLM 日志显示 Running: 4 reqs，generation throughput 从 ~10 tok/s 降到 0.0 tok/s，持续数分钟
- 多个请求 completion_tokens 已到 62,000+，接近 64,000 上限
- 最终没有生成 results_*.json / samples_*.jsonl，因此不能给出完整 198 题的 strict/flexible 分数

## 结论边界

- 只能声明 190/198 的部分 strict=85.79%；**不能声明 64K 轮完整分数**，也不能与 30K 轮的 67.68% 直接做严格同集比较。
- 已完成的 190 题 strict 从 30K 轮的约 67.7% 提升到约 85.8%，方向明确说明 thinking 与更长 token 预算对 GPQA 影响很大；但剩余 8 题可能改变最终值。
- 30K 轮约 39 题无最终结论/格式，64K 轮前 190 题中无结论比例明显下降，但仍存在超长 thinking 生成到接近 64K 的个例。

## 清理

- 评测容器 `gpqa-c32-64k` 已删除；服务已停止；八卡均回到 859 MiB，无 VLLM worker 残留。
- 由于容器被删除，194 条容器内 SQLite 响应缓存未保留；只保留 progress_score.log 与服务日志。

## 证据

运行根：`/public-flash/jinghao/xing4.1-preview/08-eval/`

- config：`llm_config_gpqa_c32_64k.json`
- 服务日志：`service-acc64.log`
- progress：`outputs/Xing4.1-Preview-opt-gpqa-c32-64k/gpqa-c32-64k-thinking-20261122-01/gpqa_diamond_generative_cot/progress_score.log`
- 服务启动日志中 `default_chat_template_kwargs={'enable_thinking': True}`