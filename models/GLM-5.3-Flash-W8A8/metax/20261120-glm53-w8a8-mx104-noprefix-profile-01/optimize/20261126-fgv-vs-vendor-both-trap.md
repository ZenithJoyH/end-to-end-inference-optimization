# 30K 非法访存定位：FGV 与厂商 kernel 都会 trap（2026-11-26，mx-125）

## 干净单实例复现（原始补丁、无探针）
运行目录 19-gpqa/run-20261126-145204/（独立日志），配置 32K / C8 / output 30000 / sync-copy：

| 项 | 结果 |
|---|---|
| 崩溃时刻 | 15:34:01（启动后约 18 分钟） |
| trap | 6 条，全部 _paged_mqa_logits_kernel（FGV 路径） |
| trap 类型 | Xnack Error/ATU Fault(0x8) + precise positioning |
| 连带 | illegal memory access 12 次，EngineCore fatal 10 处，8 条 Cancel Alarm |
| 结果 | 引擎死亡，8/8 请求未完成 |

→ FGV _paged_mqa_logits_kernel 在真实运行参数下确实发生越界访存（合成输入 1024 到 32768、page=32/64、H=16/32/64、B=1/16 全部通过，说明触发条件依赖运行时状态而非单纯形状）。

## 对照：改过 kernel 后的另一条路径
给 kernel 加 DBG 参数并开启探针后重跑（19-gpqa/dbgrun-20261126-154638/）：
- FGV_PAGED_MQA_DBG 输出 0 行，FGV 路径未命中；
- trap 变成 fp8_sim_paged_mqa_logits_kernel（厂商 DeepGEMM）2 条 + illegal 3 次。

说明：同一模型同一负载下，FGV 路径与厂商路径都会在长上下文 decode 时触发 Xnack/ATU fault，仅切换实现无法规避。

## 已排除的假设
1. 不是 _layout_supported 拒绝：入口诊断显示 supported=True（q=(64,1,32,128) fp8、kv=(111389,32,1,132)、bt=(64,260)），FGV 路径本来就生效；
2. 不是 clamp 缺失：clamp 已在位（ctx_len/end_pos 按 max_ctx 钳制），仍会 trap；
3. 不是合成形状问题：单独 kernel 在 page=32、H=32、rows=64、ctx 8192 到 32000、BTW=1024 下全部正常；
4. 不是 FlagGems 反复编译：崩溃窗口内 Triton 缓存零增长，栈里无编译器帧。

## 结论
- 长上下文（约 16K token 以上）decode 时，MQA logits 类 kernel 在沐曦上出现 ATU 地址翻译错误，FGV 与厂商两条实现都能触发；
- 因此这属于平台/驱动层面问题（很可能与 fp8 页式 cache 的大 page 数、tile=2048 的大块访存有关），需要厂商用 CUDA_LAUNCH_BLOCKING=1 加 MACA_EXT_MONITOR_HANG_TIMEOUT 复现排查；
- 我们能提供的定位信息：两个 kernel 名、trap 类型、precise positioning 的 debug info 十六进制与 Node ID、发生时刻、上下文长度量级、以及合成输入不触发这一关键对照。

## 现场文件
- 19-gpqa/run-20261126-145204/serve.log（FGV trap 现场）
- 19-gpqa/dbgrun-20261126-154638/serve.log（厂商 kernel trap 现场）
- 19-gpqa/serve-fbrun.log（FGV 生效且 15 分钟无 trap、仅 stall 的对照）
- 19-gpqa/test_page32b.py（合成输入回归，全部通过）

## 环境已恢复
- paged_mqa_logits.py 恢复原状（无诊断代码，compile ok）；
- FGV paged_mqa.py 保持 clamp、无探针；
- 服务已停，8 卡 858 MiB 空闲。