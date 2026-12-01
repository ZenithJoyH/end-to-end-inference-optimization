# act+quant 集成问题已定位并修复（2026-11-23，mx-125）

## 根因（已确认）
新增的 act+quant 融合 Triton kernel 在首次执行时才 JIT 编译；该首次执行发生在 vLLM 的 graph capture 阶段，各 rank 编译耗时不同步，先完成编译的 rank 进入 MCCL 集合通信等待，最终触发 ProcessGroupNCCL checkTimeout / DistBackendError，表现为引擎初始化失败。

证据链：
- 单元测试（小 shape）：融合路径与原路径 bitwise 相同，契约正确；
- 真实 shape 单 kernel 压测（16384x2048/4096 等）：全部通过；
- 集成后 init 失败但日志无 Python traceback（不是逻辑异常），只有 NCCL 超时，指向某 rank 卡住；
- 加 MACA_EXT_MONITOR_HANG_TIMEOUT=40 未见 MX_COMMAND_GRAPH/snapshot 告警，且报告里的 MACA_EXT_GRAPH_LAUNCH_MODE=0 workaround 无效，说明与双机 DP8 图回放挂起不是同一问题；
- 修复方式反过来验证了根因：把 kernel 编译提前到 import 期（_warmup_at_import，用 n=2048/4096 小张量各跑一次），服务即可正常 ready。

## 修复实现
1. act_quant_i8.py 末尾新增 _warmup_at_import()：模块导入时在 CUDA 设备上以 (1, 2*2048)、(1, 2*4096) 各跑一次融合 kernel（编译+缓存），异常静默；
2. fused_moe.py 顶部改为 module-level import from .act_quant_i8 import fused_silu_mul_quant_i8，保证 warmup 在 vLLM 导入期（capture 之前）完成；
3. 融合分支仍受 FGV_FUSE_ACT_QUANT=1/0 控制，可回退。

## 端到端结果（I512/O8/C8/N8，预热 3 轮后取 6 轮）

| 指标 | silu 融合（改前） | + act-quant 融合 |
|---|---|---|
| 墙钟 | 1.96-2.48 s | 1.96-2.48 s |
| Mean TPOT | 87.3-89.7 ms | 87.3-89.5 ms |

没有可测量收益（差异在噪声内）。说明该 workload 下这条路径要么未被命中（例如 do_fuse_silu 已为真或量化走 block/per-tensor 分支），要么其主机开销已被前面的 silu 融合/图模式吃掉。

## 当前处理（保守、可交付）
- 保持回滚 fused_moe.py 集成（.bak-actq），生产路径不受影响；
- 保留 act_quant_i8.py（含 import-time warmup）与单测/压测脚本，作为已验证资产；后续需要时打开 FGV_FUSE_ACT_QUANT=1 并先确认命中率；
- 服务已停，8 卡 858 MiB 空闲。

## 经验（可复用）
在 MetaX + vLLM graph capture 场景新增任何 Triton kernel，必须把首次编译放到 capture 之前（import 期或显式 warmup），否则会出现无 traceback 的 init 挂起 + NCCL 超时。这条同样适用于之前 mHC autotune 预热问题。

## 证据
- warmup 修复脚本：18-quant/warmup_patch.py
- 单测：18-quant/unit_test.py；大 shape：18-quant/big_test.py
- 修复后启动日志：12-mapping/serve-A-default.log（ready=200）；回滚备份：fused_moe.py.bak-actq