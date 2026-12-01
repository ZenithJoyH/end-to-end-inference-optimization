# 三判别实验结论：这是沐曦平台的命令完成/流事件问题（2026-11-25，mx-125）

## 实验汇总（负载统一：C16 × output 30000、ignore_eos、图模式除注明外）

| # | 变量 | 结果 | 判读 |
|---|---|---|---|
| 1 | `--enforce-eager`（去掉图捕获/回放） | 22:42:05 出现 **16 条 `MX_COMMAND_NDRANGE_KERNEL` alarm**；22:45:48 被 **Cancel Alarm** 取消后恢复正常生成，`sample_tokens` 超时 = 0 | stall 与 CUDAGraph **无关** |
| 2 | 关闭三个适配 patch（`VLLM_FL_MHC_FUSED=0` / `VLLM_FL_SILU_FUSED=0` / `VLLM_FL_CAUSAL_TRITON=0`，走原生实现） | 09:50:24 出现 **16 条 NDRANGE_KERNEL alarm**，吞吐从 220 → 0 tok/s，`sample_tokens timed out` × 18 → **死锁** | 适配算子**不是触发者** |
| 3 | **原生 dense 模型 Qwen3-4B**（TP8、eager、与本模型/适配完全无关） | **16 条 NDRANGE_KERNEL alarm**（10:20:20 起），服务仍以 156 tok/s 生成、无超时 | stall 在**无关模型上同样复现** → 平台问题 |

## 关键结论
1. **不是我们的算子问题**：关掉 mHC FGV / silu FGV / causal-fill 三个替换后，stall + 死锁 100% 复现；
2. **不是模型本身的问题**：原生 Qwen3-4B（dense、BF16、标准 vLLM 路径）在同样负载下同样出现 16 条内核不完成告警；
3. **不是图捕获/回放问题**：eager 下 stall 仍出现；
4. **是平台层的"命令提交后长时间不完成"**：告警类型是通用 `MX_COMMAND_NDRANGE_KERNEL`（无法归因到具体算子），触发条件是**并发长生成**（C16×30K）；单请求 30K 不复现；
5. **致命化环节是 vLLM 的 async output copy**：图模式下 stall 会让 copy 事件永不触发 → worker 空闲等下一批、EngineCore 等不到 `sample_tokens` → EngineDead；eager 下命令会被 Cancel 从而恢复；加 `VLLM_FL_SYNC_OUTPUT_COPY=1` 后图模式下也能跑完 16/16。

## 可复现的最小现象（给平台排查用）
- 任意模型（含 Qwen3-4B）、TP8、C16、output 30000、`ignore_eos`；
- 启动时加 `MACA_EXT_MONITOR_HANG_TIMEOUT=40`；
- 约 10–20 分钟内出现：`[Alarm] ... (MX_COMMAND_NDRANGE_KERNEL snapshot_id:... ) submitted for more than 40s.`，随后可能 `[Cancel Alarm]`；
- 图模式下进一步演化为 `No available shared memory broadcast block found in 60 seconds` → `TimeoutError: RPC call to sample_tokens timed out` → EngineDead。

## 当前 workaround
- `VLLM_FL_SYNC_OUTPUT_COPY=1`（plugin `model_runner.py`，备份 `.bak-syncout`）：图模式下 C16×30K 可完成 16/16（516 s、118885 tokens、TPOT 66.8 ms），但 40 s stall 告警依旧存在；
- 该 workaround 只避免死锁，不修复平台 stall。

## 待办
1. 用 sync-copy 配置重跑 GPQA 198 题 / 30K，拿不受截断影响的真实分数；
2. 把上面"最小复现"整理成给沐曦的最小用例（含 hangDump 截断问题、snapshot_id 与 dump 对不上的问题）；
3. 关注 MACA/MCCL 版本升级（当前 torch 2.10.0+metax3.9.0.8；现场报告环境 MACA SDK 3.9.0.31 + MCCL 2.30.4）。

## 资产
- `19-gpqa/serve-eager.log`、`serve-nopatch.log`、`serve-qwen4b-eager.log`（各自含 16 条 alarm）
- 开关：`VLLM_FL_MHC_FUSED` / `VLLM_FL_SILU_FUSED` / `VLLM_FL_CAUSAL_TRITON` / `VLLM_FL_SYNC_OUTPUT_COPY`
- 服务已停，8 卡 858 MiB 空闲。