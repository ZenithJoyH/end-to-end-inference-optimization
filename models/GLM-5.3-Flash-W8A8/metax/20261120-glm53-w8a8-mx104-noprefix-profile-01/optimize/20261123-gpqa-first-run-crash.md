# GPQA 198 题精度评测：环境就绪、首跑被服务侧 NCCL 超时中断（2026-11-23，mx-125）

## 评测配置（按用户要求使用模型默认采样参数）
- 模型默认采样（来自 `generation_config.json`）：**temperature=1.0、top_p=0.95**（无 top_k）；
- 题库：GPQA Diamond 198 题（复用 `/public-flash/jinghao/glm5.2/test/Accuracy_test/gpqa_dataset`，拷到 `19-gpqa/gpqa_dataset`）；
- 运行器：`fast_gpqa.py`（原为 glm5.2 案例脚本，改 MODEL_NAME=glm53-w8a8、API=http://127.0.0.1:18080/v1、BATCH_SIZE=32、NUM_QUESTIONS=198）；
- `MAX_NEW_TOKENS` 原设 30000，但服务 `max-model-len=8192`，首次报错 `max_tokens=30000 cannot be greater than max_model_len=8192`，改为 **6144**（受 8K 上下文限制，长 CoT 可能被截断，属本次评测边界）。

## 依赖变更（需记录）
评测需要 `evalscope`：`pip install evalscope` 顺带升级了 `transformers 5.21.0`、`modelscope 1.40.3`，与 `vllm-plugin-fl` 的 pin 冲突；已回退为 **transformers 5.16.1 / modelscope 1.35.3**，evalscope 1.15.0 保留。

## 首跑结果：中断，无分数
- 评测启动后正常发出请求（HTTP 200），约 10 分钟后客户端报 `APIConnectionError`；
- 服务端日志显示 **`c10::DistBackendError` / ProcessGroupNCCL 超时**，多个 rank terminate，随后 APIServer 正常 shutdown；
- 即：**长上下文 + C32 的评测负载下，服务发生 MCCL 集合通信超时并崩溃**，评测没能完成 198 题。

## 判断
这与本次三个 patch 的数值正确性无关（此前 sanity/贪心输出一致），但暴露了一个**稳定性问题**：长生成（最长 6K tokens）× C32 并发下出现 MCCL 超时。症状与用户提供的《双机 DP8 图回放挂起》同族（集合通信等待超时），但本机为单机 TP8、发生在长 decode 负载而非图回放提交失败。

## 可选下一步
1. **降并发重试**（C8、max_tokens 4096）先拿到一个可用分数，判断三处替换是否影响精度（最快，约 30-60 分钟）；
2. 或把服务 `max-model-len` 提到 32K、`max_tokens` 回到 30K，再跑 C32（更贴近历史 86% 门槛口径，但要先验证显存与稳定性）；
3. 稳定性问题单独立项：长生成 + 高并发下 MCCL 超时，建议先加大 NCCL 超时/降并发确认是否单纯超时，再参考现场报告用 `MACA_EXT_MONITOR_HANG_TIMEOUT` 取 hangDump。

## 证据
- 评测脚本与数据：`/public-flash/jinghao/glm5.3-flash/19-gpqa/`
- 评测日志：`19-gpqa/gpqa-run.log`（末尾为 APIConnectionError）
- 服务日志：`12-mapping/serve-A-default.log`（末尾为 DistBackendError + shutdown）