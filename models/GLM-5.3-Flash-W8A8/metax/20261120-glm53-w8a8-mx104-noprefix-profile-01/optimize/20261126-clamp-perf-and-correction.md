# clamp 修复的性能影响 + 一个必须纠正的结论（2026-11-26，mx-125）

## 一、clamp 的性能影响：可忽略（噪声级）
微基准（`19-gpqa/bench_paged_mqa.py`，B=16，iters=50，同一 kernel 的 clamped / unclamped 两版对比）：

| 配置 | clamped | unclamped | 差异 |
|---|---|---|---|
| H=32, ctx=8192 | 2.9816 ms | 2.9438 ms | +1.3% |
| H=32, ctx=30000 | 8.9641 ms | 8.9204 ms | +0.5% |
| H=64, ctx=8192 | 3.2130 ms | 3.1261 ms | +2.8% |
| H=64, ctx=30000 | 9.4618 ms | 9.4971 ms | **-0.4%** |

结论：差异在 **±3% 内、方向不一致**，属于测量噪声。原因也很直接——clamp 只增加了每个 program 的 **O(1) 标量整数运算**（`ctx_len`/`end_pos` 的 min/max），与 tile 内 64×128 的访存和 `tl.dot` 相比可忽略；且该 kernel 只占 decode 的一小部分。

## 二、必须纠正：clamp 并没有解决 30K 非法访存
用 clamp + C8 + sync-copy 重跑 30K 全量 GPQA 时，在 **10:25:04（18/198）** 再次出现：
```
[10:25:04.212][MCR][E]trapping: kernelName: _paged_mqa_logits_kernel,
        commandIndex: 3922041, trapType: Xnack Error/ATU Fault(0x8)
[rank7] CUDA error: an illegal memory access was encountered
```
即：**同一个 kernel 的 ATU fault 仍然发生**。此前"修复后 10 分钟 trap=0"的结论**属于观察窗口太短**，不成立。

所以：
- clamp 是**合理且免费**的防御性加固（保留），但**不是根因修复**；
- `_paged_mqa_logits_kernel` 的越界访存还有其他触发条件，尚未定位。

## 三、下一步定位方向（按性价比）
1. **拿到 device-side assert 的行号**：`TRITON_DEBUG=1` / `CUDA_LAUNCH_BLOCKING=1` 重跑，或对 kernel 加 `tl.device_assert` 逐段二分（store 前检查 `pos_ids < stride_out_row`、`phys_block < num_phys_blocks`、`lb < max_blocks_per_seq`）；
2. **单独复现该 kernel 的越界**：用真实运行时参数（含 `max_model_len=32768`、tile=2048、真实 block_table 内容）在 16 并发长上下文下反复调用，做参数快照，一旦 fault 抓到现场参数；
3. **对比 tile 选择**：`tile` 在 `max_model_len>8192` 时取 2048，可临时强制 1024/512 验证是否与 tile 相关（若相关，那是块大小导致的越界/编译问题）；
4. 若短期要跑通精度：把 `--max-model-len` 降到 16384（tile=1024）再跑 30K 输出不可行；或把 max_tokens 降到 16000、max-model-len 保持 32768 观察是否仍触发（可判断阈值）。

## 四、当前资产与状态
- clamp 补丁保留（`.bak-clamp` 备份，性能无损）；
- 评测：30K/C8 第三次尝试在 18/198 因 ATU fault 崩溃，无全量分数；
- 服务已清理，8 卡 858 MiB 空闲；
- 日志：`19-gpqa/serve-final.log`、`19-gpqa/gpqa-run-final.log`。