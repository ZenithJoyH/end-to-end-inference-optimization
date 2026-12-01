# op-003 prefill chunk 8192 尝试

- 状态：failed（未保留）
- 分类：framework
- 目标场景：p1024-d1024-c64-n64
- 目标阶段：prefill / mixed
- 依赖：op-002 安装态

## 优化方向与瓶颈依据

profile-001 中 mixed 的 16 次 4096-token chunked prefill 占 79.1% kernel time；尝试把 `--max-num-batched-tokens` 从 4096 提到 8192，减少 prefill iteration 数，观察 TTFT 与吞吐是否改善。

## 优化内容

只改启动参数：

----
--max-num-batched-tokens 8192
----

其余与 op-002 候选一致：TP4/DP2/EP8、FULL_DECODE_ONLY、非 prefix cache。

## 性能效果

benchmark 未完成：64 请求中 47 成功、17 失败；输出吞吐 0.29 token/s，median TTFT 22.5 s，median TPOT 3962 ms；随后引擎 shutdown/EngineDead。结果不可用。

诊断目录：
/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-noprefix-opt-20261120-01/profile-results-chunk8192/

## 决定、风险与回退

- 决定：**failed，不保留**；启动参数恢复 4096。
- 可能原因：8192 chunk 超出该模型/后端的工作区或 graph 约束；未做深入根因定位，不在本轮扩大尝试。
- 回退：无需回退，服务已停止，启动脚本未改。

## 外部证据

- bench-chunk8192.out、service-chunk8192.log
- 诊断：profile-results-chunk8192/**/diagnostic.json

## 资源泄漏与清理（2026-11-21 11:30）

chunk8192 失败后，运行脚本只按 "vllm serve <model>" 匹配停止进程，未覆盖实际 worker 名 VLLM::Worker_DP0_TP0_EP0 等，导致 6 个 worker + 1 个 resource_tracker 作为容器 PID1（2501846）的子进程残留，持续占用 GPU0–5 约 64 GB/卡，约 10 小时 45 分。

已按精确 PID 强制终止并复核：3064593/3064594/3064802/3064804/3065052/3065314/3063640。终止后八卡均回到 859/65536 MiB，mx-smi 无进程。后续服务停止脚本需同时匹配 VLLM::Worker_DP 和 VLLM_DP_Coordinator，并检查 mx-smi 进程表，不能只看 API server。
