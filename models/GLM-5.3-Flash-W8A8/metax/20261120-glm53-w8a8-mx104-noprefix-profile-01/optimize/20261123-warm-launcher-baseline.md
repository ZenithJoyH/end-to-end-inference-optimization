# 方案 B：launcher 预热请求 + 稳定基线（2026-11-23，mx-125）

## 做法
新增 `13-verify/serve-warm.sh`：启动服务 → 轮询 /health → 发 4 组预热请求（I512/O8、I2048/O8、I512/O32、I128/O16）→ 写 `warm.done` 标记 → 保持服务。
实测 `warm.done` 于 15:02 生成，说明预热请求确实执行完毕。

## 结果：预热后的稳态基线

| 轮次 | benchmark 墙钟 | Mean TPOT |
|---|---|---|
| seed42（预热后第 1 轮） | 15.86 s | 1018.6 ms |
| seed43（第 2 轮） | 15.12 s | 1901.0 ms |
| seed44 | 2.40 s | 99.6 ms |
| seed45 | 2.78 s | 98.5 ms |
| seed46 | 2.94 s | 100.0 ms |
| seed47 | 2.35 s | 99.4 ms |
| seed48 | 2.87 s | 100.6 ms |
| seed49 | 2.44 s | 99.4 ms |
| seed50 | 2.85 s | 99.8 ms |

稳态（seed44-50，7 轮）：**墙钟中位 2.78 s，范围 2.35-2.94 s；TPOT 98.5-100.6 ms（±1%）**。

## 关键发现：一轮预热不够
尽管启动时已发 4 组预热请求（含 I512/O8 与 I2048/O8），**前两轮正式测量仍各花 15 s**，第 3 轮起才稳定。说明冷启动开销的来源不止 mHC，还包括：
- 其他 kernel 在特定 batch/图组合上的首次编译（Triton/inductor）；
- 首次真实请求触发的调度/图相关初始化（非预热 shape 能覆盖）。

→ 工程含义：**测量必须显式丢弃前 2-3 轮**（项目 SOP 的 warmup_rounds 正是为此），不能把 1 轮预热当作稳态入口。

## 方案 A（惰性钩子）状态
- `_maybe_warm_mhc` 已接在 `_fgv_pre` 首次非 capture 调用；`vllm_fl/models/glm5next_mhc_warmup.py` 已支持 `inference_mode(False)` 与 bucket 枚举；
- 但日志中**从未出现** `mHC autotune warmup done/failed`，说明钩子未执行到（或被 capture 判断挡掉后未再见非 capture 调用）；
- 由于方案 B 已能提供稳定基线，A 可降优先级；若要做，下一步在 `_maybe_warm_mhc` 入口加无条件日志并用一次请求判定。

## 建议
1. 正式测量统一：预热 ≥3 轮后再取数（已在 `13-verify/rounds.sh` 外单独控制）；
2. 若要真正消掉前两轮的 15 s，需要一次系统性的 "shape 覆盖式预热"（把 compile_sizes/capture_sizes 的组合都跑一遍），属框架层工作；
3. 继续优化按 py-spy 结论：MoE W8A8（28%）与输出回传同步（21.7%）。

## 证据
- 启动/预热脚本：`13-verify/serve-warm.sh`，标记文件 `13-verify/warm.done`
- 日志：`13-verify/serve-warm.log`（含 4 组预热 bench 的 Benchmark duration 行与 mamba warmup 记录）
- 轮次原始输出：`13-verify/rounds-B1.txt` 及追加轮次的终端记录