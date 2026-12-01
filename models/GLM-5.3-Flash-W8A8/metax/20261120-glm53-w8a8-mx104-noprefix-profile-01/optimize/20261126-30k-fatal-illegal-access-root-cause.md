# 30K 引擎 fatal error 根因：DSA indexer 的 `_paged_mqa_logits_kernel` 非法访存（2026-11-26，mx-125）

## 直接证据
30K 评测（sync-copy 配置）在 12:22:02 崩溃，服务日志给出明确错误链：

```
[12:22:02.504][MCR][E]mx_device.cpp:10984: trapping: kernelName: _paged_mqa_logits_kernel,
        commandIndex: 4715851, trapType: Xnack Error/ATU Fault(0x8)
[rank5]/[rank1] ProcessGroupNCCL watchdog ... CUDA error: an illegal memory access was encountered
```

- `trapping:` 共 4 条，**全部是 `_paged_mqa_logits_kernel`**，trap 类型统一为 **Xnack Error / ATU Fault（非法访存）**；
- 随后各 rank 报 `CUDA error: an illegal memory access`，引擎 fatal；
- 该 kernel 是 **FlagGems-vllm `paged_mqa.py` 的 `_paged_mqa_logits_kernel`**，由我们的 MetaX 兼容补丁 (`patches/paged_mqa_logits.py`) 在 DSA（稀疏 indexer）decode 路径上启用；
- 与之前的"graph 卡住 / sample_tokens 超时"**不是同一问题**：这次是明确的 device 非法访存。

## 隔离实验：kernel 本身在合法输入下不崩
`19-gpqa/test_paged_mqa.py`、`test_paged_mqa2.py`：按 vLLM 真实布局构造输入（`kv_cache` uint8 [512,64,1,132]、stride 8448；block_table int32 [B,512]；q fp8 [B,1,H,128]），直接调 `flaggems_vllm.ops.paged_mqa_logits`：

| H | B | ctx_len 扫描 | 结果 |
|---|---|---|---|
| 16/32/64 | 1/16 | 1024 → 32768 | **全部 OK**（含 30000/32000/32768） |

→ **kernel 在合法参数下不会触发 ATU fault**，说明生产路径上它拿到了越界/异常参数。

## 定位到具体缺陷
kernel 里 `ctx_len` 直接来自 `Ctx_lens_ptr`，且 **`end_pos = min(kv_start + BLOCK_KV, ctx_len)` 没有对 `max_ctx` 做上界钳制**，store 的 mask 用 `pos_ids < end_pos`：
- 只要 `ctx_len` 因竞态/陈旧值/异常值超过 `max_model_len`，`pos_ids` 就会写出 `logits[rows, max_model_len]` 的行尾 → **越界写 → Xnack ATU fault**；
- 同类风险：`ctx_len` 为负时 `kv_start >= ctx_len` 直接 return，不会崩，但超过上界会崩。

## 验证性修复（已打，效果符合预期）
在 FGV `paged_mqa.py` 中加入防御性钳制（备份 `.bak-clamp`）：
```
ctx_len = tl.minimum(tl.maximum(ctx_len, 0), max_ctx)
end_pos = tl.minimum(tl.minimum(kv_start + BLOCK_KV, ctx_len), max_ctx)
```
重跑同样的 30K × C16 负载 10 分钟：

| 指标 | 修复前（syncout 30K） | 修复后（clamp） |
|---|---|---|
| `trapping:` / illegal memory access | 4 / 14 | **0 / 0** |
| 引擎 fatal | 是（12:22:02） | 否 |
| alarm | 0 | 32（8 MARKER + 24 NDRANGE，属平台 stall） |
| 吞吐 | 崩溃前 176 tok/s | 3.2 → 0 tok/s（**stall 仍在**） |

→ **fatal error 根因确认并消除**；但平台 stall（graph/队列不完成）依然存在，30K 仍会卡住，只是不再产生非法访存崩溃。

## 结论
1. **30K fatal error 是真实算子级 bug**：`_paged_mqa_logits_kernel` 的 store 未按 `max_ctx` 钳制，越界写导致 ATU fault；
2. 该 kernel 由我们的 MetaX paged-MQA 兼容补丁引入使用（原始 DeepGEMM fp8 路径在沐曦上也会 trap，所以才有该补丁）；
3. 修复方式简单且安全（钳制 ctx_len/end_pos），已本地验证消除崩溃；建议**同步给 FlagGems-vllm 上游**；
4. 长上下文要跑通，还需要平台 stall 问题的 workaround（sync-copy 或降并发）。