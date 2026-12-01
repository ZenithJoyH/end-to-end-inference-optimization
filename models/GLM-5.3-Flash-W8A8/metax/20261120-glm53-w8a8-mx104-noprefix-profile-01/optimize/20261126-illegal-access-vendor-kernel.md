# 30K 非法访存再定位：真凶是厂商 `fp8_sim_paged_mqa_logits_kernel`，不是 FGV（2026-11-26，mx-125）

## 方法：把异步执行变成同步，修正错误归因
之前所有 `trapping: kernelName: ...` 都是在**异步提交**下读到的，MACA 报的是"出问题时在跑的那颗 kernel"，未必是真凶。本次加了两个手段：
1. 给 FGV `paged_mqa.py` 的 kernel 注入调试探针（`FGV_PAGED_MQA_DBG=1`，用 `tl.atomic_max` 记录 max_lb / max_phys_block / max_ctx_len / max_end_pos，并按限值判断是否越界）；
2. 启动服务时加 **`CUDA_LAUNCH_BLOCKING=1`**，让每颗 kernel 同步执行，trap 归因到真正出错的 kernel。

## 关键结果

| 观察 | 结果 |
|---|---|
| FGV 调试探针输出行数 | **0**（即 FGV `_paged_mqa_logits_kernel` 根本没被调用） |
| 回退日志 `fell back to DeepGEMM` | **1**（补丁走了 fallback） |
| 实际 trap 的 kernel | **`fp8_sim_paged_mqa_logits_kernel`**（厂商 DeepGEMM 模拟 FP8 路径） |
| trap 类型 | `Xnack Error/ATU Fault(0x8)` + `Memory Violation(0x4)`，带 `precise positioning` 与 Node ID 3/4 |

日志原文：
```
[11:37:14.159][MXC][E]xnack(0x8): kernel causes atu address translation error
[11:37:14.162][MCR][E]trap:precise positioning.
[11:37:14.162][MCR][E]trapping: kernelName: fp8_sim_paged_mqa_logits_kernel ,commandIndex: 32047 , trapType: Xnack Error/ATU Fault(0x8)
[11:37:14.164][MCR][E]trapping: kernelName: fp8_sim_paged_mqa_logits_kernel ,commandIndex: 32171 , trapType: Memory Violation(0x4)
```

## 结论（修正）
1. **真凶是厂商 DeepGEMM 的 `fp8_sim_paged_mqa_logits_kernel`**，不是 FlagGems-vllm 的 `_paged_mqa_logits_kernel`；之前对 FGV 的指责是异步归因导致的误判；
2. 我们的 MetaX `paged_mqa_logits` 兼容补丁在本配置下**没有生效**（`_layout_supported` 返回 False，走了 fallback），所以**问题出在厂商 kernel 本身**，与我们的 FGV 替换无关；
3. 顺带说明：`_paged_mqa_logits_kernel` 的出现是异步执行时的"在跑即报"，不能作为根因证据；
4. clamp 修复对 FGV 路径仍是合理加固（且性能无损），但对本崩溃**无作用**，因为该路径没被使用。

## 对平台侧的可提交结论
- 模型：GLM-5.3-Flash-W8A8，TP8，`max-model-len=32768`，block 64，FULL_AND_PIECEWISE，sync-output-copy；
- 负载：C8 × output 30000（`ignore_eos`），长上下文 decode；
- 现象：约 10 分钟后 `fp8_sim_paged_mqa_logits_kernel` 触发 `Xnack/ATU Fault` 与 `Memory Violation`，随后各 rank `CUDA error: illegal memory access`，引擎 fatal；
- kernel 来自厂商 DeepGEMM 的 paged MQA logits（DSA 稀疏 indexer decode），需厂商排查 `context_len` / `block_table` / `max_model_len=32768` 组合下的越界；
- 建议平台侧用 `CUDA_LAUNCH_BLOCKING=1` + `MACA_EXT_MONITOR_HANG_TIMEOUT` 复现，可直接拿到 precise positioning 的 Node ID。

## 当前状态
- FGV `paged_mqa.py` 已恢复为"含 clamp、无调试探针"（`.bak-clamp` = 原始，`.bak-dbg` = clamp 版）；
- 服务已停，8 卡 858 MiB 空闲；
- 资产：`19-gpqa/serve-dbg.log`（含 precise positioning 日志）、`19-gpqa/test_dbg.py`（探针自检）、`19-gpqa/dbgpatch.py` / `policy.py`（探针注入脚本）。

## 下一步建议
1. 把上述信息整理成最小复现给沐曦（关键：`fp8_sim_paged_mqa_logits_kernel` + `max_model_len=32768` + 长 decode）；
2. 短期要拿精度分数：把 `--max-model-len` 降到 16384 并把 `max_tokens` 降到 14000 左右，避开该 kernel 的越界区间（需验证）；
3. 也可尝试让 FGV 路径真正生效（找出 `_layout_supported` 失败原因，如 `q_scale` 非 None），用 FGV kernel 绕开厂商 kernel。