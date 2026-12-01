# 性能优化案例索引

[文档总导航](../README.md) · [模型记录](../../models/README.md) · [案例模板](TEMPLATE.md)

按平台查找案例，同一组内按案例日期倒序排列。点击案例查看结论、适用条件和实验主记录。

## 索引

[沐曦 MetaX](#沐曦-metax) · [平头哥 PPU](#平头哥-ppu) · [历史导入](#历史导入)

### 沐曦 MetaX

| 案例日期 | 模型与问题 |
|---|---|
| 2026-11-17 | [MiniMax-H3 / mx-104 · 完整Gems/FGV接入版优化](20261117-h3-mx104-non-gemm-gems/README.md) · opt004保留有效接入，C2三测median68.950s/CV2.009%，原适配参照53.057s；完整接入父版70.134s但CV6.079%稳态未过，尚未超越原路径，正式媒体质量未验。opt003范围不符仅历史。 |
| 2026-11-05 | [Qwen3-VL · opt16 采样路径的同机热态 1K 对照](../../models/Qwen3-VL-30B-A3B-Instruct/metax/20261105-qwen3vl-opt16-hot1k-mx59-001/README.md) |
| 2026-11-05 | [Qwen3-VL opt17 C64 accuracy，mx-59](../../models/Qwen3-VL-30B-A3B-Instruct/metax/20261105-qwen3vl-c64-accuracy-mx59-001/README.md) |
| 2026-11-05 | [C588 Host PCIe 单 die 与双 die 带宽归因](20261105-metax-pcie-c588-bottleneck/README.md) |
| 2026-11-05 | [C588 与 C550 · 主机 PCIe、内存带宽与 CPU 执行效率](20261105-metax-cpu-platform-gap/README.md) |
| 2026-11-05 | [MiniMax-M3 C588 通信配置实测](20261105-m3-c588-comm-e2e-092/README.md) |
| 2026-11-05 | [DeepSeek-V4-Flash · TP8 跨八张物理卡与 NUMA 绑定](20261105-c588-tp8-eight-cards/README.md) |
| 2026-11-05 | [DeepSeek-V4-Flash：用户指定启动脚本的 NUMA 绑定](20261105-c588-numa-launch/README.md) |
| 2026-11-05 | [BGE-M3 / mx-59 启动脚本整理](20261105-bge-m3-mx59-serve-cleanup/README.md) |
| 2026-11-05 | [BGE-M3 / mx-59：1K发布镜像对比](20261105-bge-m3-mx59-base-1k/README.md) |
| 2026-11-04 | [Qwen3-VL · opt16 端到端性能差距诊断](../../models/Qwen3-VL-30B-A3B-Instruct/metax/20261104-qwen3vl-opt16-performance-gap/README.md) |
| 2026-11-04 | [Qwen3-VL / mx-59 top-k/top-p PR](../../models/Qwen3-VL-30B-A3B-Instruct/metax/20261104-qwen3vl-mx59-topk-topp-pr/README.md) |
| 2026-11-04 | [Qwen3.6-35B-A3B / mx-59 / PR1067验证](../../models/Qwen3.6-35B-A3B/metax/20261104-qwen36-mx59-pr1067-verification-001/README.md) |
| 2026-11-04 | [Qwen3.6-35B / mx-59 主线 MoE 配置](../../models/Qwen3.6-35B-A3B/metax/20261104-qwen36-mx59-main-config-001/README.md) |
| 2026-11-04 | [Qwen3.6-35B：C588双die与C550双卡的收益差异](20261104-qwen35-metax-c588-c550-gap/README.md) |
| 2026-11-04 | [MiniMax-M3：C588-6 单机与 C550 101/102 双机的历史性能对比](20261104-minimax-m3-metax-cross-topology/README.md) |
| 2026-11-04 | [MiniMax-M3：通信显存与KV容量机制诊断](20261104-minimax-m3-metax-comm-kv-diagnosis/README.md) |
| 2026-11-04 | [多模型 · C588 与 C550 拓扑和瓶颈对照](20261104-metax-models-c588-c550-overview/README.md) |
| 2026-11-04 | [DeepSeek-V4-Flash / mx-104 Plugin规范审查](20261104-dsv4-metax104-plugin-review/README.md) |
| 2026-10-26 | [Qwen3-VL / MetaX：发布镜像splits与完整精度核验](20261026-qwen3vl-metax-release-splits/README.md) |
| 2026-10-24 | [Qwen3-VL · 固定 Attention splits 的 GPQA 对照](../../models/Qwen3-VL-30B-A3B-Instruct/metax/20261024-qwen3vl-metax-fixed-splits/README.md) |
| 2026-10-23 | [Qwen3-VL / MetaX：mx-59 验证环境迁移至 mx-104](20261023-qwen3vl-metax-mx104-migration/README.md) |
| 2026-10-22 | [DeepSeek V4 Flash W8A8：mx-103精度与端到端优化](20261022-thinking-gpqa-metax103/README.md) |
| 2026-10-22 | [Qwen3-VL / MetaX：PR977 最新上游验证](20261022-qwen3vl-metax-pr977/README.md) |
| 2026-10-22 | [Qwen3-VL / MetaX opt10 全量端到端记录](20261022-qwen3vl-metax-opt10-results/README.md) |
| 2026-10-22 | [Qwen3.6-35B / mx-104 整理与迁移完整回归](20261022-qwen36-35b-mx104-stack-regression/README.md) |
| 2026-10-22 | [Qwen3.6-35B / mx-104 Plugin 采样导入生命周期修复](20261022-qwen36-35b-mx104-sampler-fix/README.md) |
| 2026-10-22 | [Qwen3.6-35B / mx-104 verify 容器代码整理](20261022-qwen36-35b-mx104-code-audit/README.md) |
| 2026-10-22 | [Qwen3.6-27B · Plugin release/0.2 迁移与精度回归](20261022-qwen36-27b-mx104-plugin-regression/README.md) |
| 2026-10-22 | [Qwen3.6-27B / mx-104 verify 容器代码整理](20261022-qwen36-27b-mx104-code-audit/README.md) |
| 2026-10-21 | [Qwen3-VL MetaX opt9 P1K 稳态](20261021-qwen3vl-metax-p1k-opt9/README.md) |
| 2026-10-20 | [DeepSeek-V4-Flash · mx-59 容器与依赖核验](20261020-deepseekv4-flash-metax59-container/README.md) |
| 2026-10-15 | [Qwen3-VL / MetaX / P64K opt3](20261015-qwen3vl-metax-p64k-opt3/README.md) |
| 2026-10-15 | [Qwen3.6-27B / MetaX / 当前20FG端到端优化](20261015-qwen36-27b-metax-fg20-e2e/README.md) |
| 2026-10-13 | [Qwen3-VL / MetaX / FlagGems端到端优化](20261013-qwen3vl-metax-flaggems-e2e-opt1/README.md) |
| 2026-10-13 | [Qwen3.6-35B-A3B / mx-59：base 与 begin 性能 gap 诊断](20261013-qwen36-35b-metax-performance-gap/README.md) |
| 2026-10-13 | [Qwen3.6-35B-A3B / mx-59 当前容器端到端优化](20261013-qwen36-35b-metax-e2e-current/README.md) |
| 2026-10-12 | [Qwen3-VL / MetaX 采样算子归属迁移](20261012-qwen3vl-metax-sampling-migration/README.md) |
| 2026-10-12 | [20261012 Qwen3.6-27B / MetaX Flash Attention](20261012-qwen36-27b-metax-flash-attention/README.md) · [实验记录](../../models/Qwen3.6-27B/metax/optimize/README.md) |

### 平头哥 PPU

| 案例日期 | 模型与问题 |
|---|---|
| 2026-11-24 | [AREX-2 / PPU-166 · 非 prefix cache profiling 与优化](20261124-arex2-ppu166-noprefix-prof-opt/README.md) |
| 2026-11-24 | [Senova-4B-v4 / PPU-166 · 非 prefix cache profiling 与 FlagGems 后端替换](20261124-senova4b-ppu166-noprefix-prof-opt/README.md) · decode 访存主导（GEMM 49.7%、GDN decode 19.3%、attention 15.5%、lm_head 7.5%）；USE_FLAGGEMS=0 使吞吐 +3.3%、TTFT -20.0%，重放 GPQA 0.4242/MMLU 0.6800 均过门槛；M=64 GEMM split-K 特化证伪（vendor 已达读 roof 68%，Triton 仅 2 shape 微胜，E2E 无收益）；GDN decode 归因（2.895 ms/step profiled，隔离 1.59 TB/s 达读 roof 95%，调参无收益）；交付版改用 FlagGems 窄黑名单（GEMM 家族+20 项点/拷贝类）替代全量关闭：吞吐 +2.3%、TPOT -3.3%。 |
| 2026-11-24 | [BGE-reranker-v2-m3 / PPU-166 · 非 prefix cache profiling 与 GEMM 后端替换](20261124-bge-reranker-ppu166-noprefix-prof-opt/README.md) · 稳态 GEMM 占 78%；vendor GEMM 使主场景 p50 -11.6%、长文档 -69~-88%，数值不变。 |
| 2026-10-27 | [Hy4 · 长上下文吞吐、KV 抢占与 watermark](20261027-hy4-ppu03-e2e/README.md) |
| 2026-10-23 | [Hy4 多模态启动适配](../../models/Hy4/ppu/20261023-hy4-testing-ppu03-startup/README.md) · [精度定位](../../models/Hy4/ppu/20261023-hy4-testing-ppu03-startup/optimize/vl-correctness-002.md) |
| 2026-10-22 | [MiniMax Flash 原容器64并发精度重测](20261022-minimax-m31-old-container-c64-accuracy/README.md) |
| 2026-10-21 | [MiniMax Flash 新 topk-sigmoid 容器精度](20261021-minimax-m31-topk-sigmoid-tp8-accuracy/README.md) |
| 2026-10-21 | [MiniMax-M3.1 算子接入与适配整理](20261021-minimax-m31-topk-sigmoid-integration/README.md) |
| 2026-10-21 | [MiniMax Flash1019 移除 top-k patch 精度复测](20261021-minimax-m31-no-topk-patch-tp8-accuracy/README.md) |
| 2026-10-21 | [MiniMax Flash1019 编译器dot-K16精度复测](20261021-minimax-m31-dot-k16-tp8-accuracy/README.md) |
| 2026-10-21 | [HY4-preview · 索引批处理与稳态 profiling](20261021-hy4-preview-ppu03-e2e/README.md) |
| 2026-10-20 | [MiniMax-M3.1 Flash 最新栈 / PPU-07 前8卡全量精度](20261020-minimax-m31-latest-stack-tp8-0-7-accuracy/README.md) |
| 2026-10-20 | [MiniMax-M3.1 Flash / PPU-07 最新栈迁移](20261020-minimax-m31-latest-stack-migration/README.md) |
| 2026-10-20 | [HY4-preview / PPU-03 初步性能探索](20261020-hy4-preview-ppu03-initial-perf/README.md) |
| 2026-10-20 | [HY4-preview / PPU-03：8192预算初测](20261020-hy4-preview-ppu03-batched8192/README.md) |
| 2026-10-19 | [MiniMax-M3.1 Flash1019 / PPU-07 三项精度](20261019-minimax-m31-flash-ppu-tp8-accuracy/README.md) |
| 2026-10-18 | [PPU-03 / hy4-preview 三仓库版本更新](20261018-hy4-preview-ppu03-repo-update/README.md) |
| 2026-10-18 | [HY4 / PPU-03：024plugin-opt 与两个 gems-opt 的兼容迁移](20261018-hy4-preview-ppu03-migration/README.md) |
| 2026-10-17 | [MiniMax-M3 / PPU-13 指定 Plugin 分支验证](20261017-minimax-m3-ppu13-plugin-support/README.md) · [实验记录](../../models/MiniMax-M3/ppu/20261017-minimax-m3-ppu13-plugin-support/optimize/README.md) |
| 2026-10-15 | [Qwen3.8-Flash-Next 优化容器复刻至 PPU-07](20261015-qwen38-flash-next-ppu07-container/README.md) |
| 2026-10-10 | [MiniMax-M3.1 Flash W8A8（09-29 preview） / PPU-07 / TP8 优化](20261010-minimax-m31-w8a8-ppu-tp8-e2e/README.md) · [实验记录](../../models/MiniMax-M3.1-Flash-W8A8/ppu/optimize/README.md) |
| 2026-10-08 | [MiniMax-M3.1 Flash W8A8 · 总吞吐优化](20261008-minimax-m31-w8a8-ppu-e2e/README.md) · [实验记录](../../models/MiniMax-M3.1-Flash-W8A8/ppu/optimize/README.md) |
| 2026-09-21 | [MiniMax-M3 · PPU 端到端优化](20260921-minimax-m3-ppu-e2e/README.md) |
| 2026-09-19 | [Qwen3.8-Flash-Next · Mixed 吞吐、调度间隙与 MoE](20260919-qwen38-flash-next-ppu-e2e/README.md) · [实验记录](../../models/Qwen3.8-Flash-Next/ppu/optimize/README.md) |
| 2026-09-14 | [Hy4-preview W8A8 · PPU 端到端优化](20260914-hy4-preview-ppu-e2e/README.md) |
| 2026-09-11 | [GLM-5.3-Flash-BF16 · Sparse MLA、MoE 与 graph 派发](20260911-glm53-flash-ppu-e2e/README.md) · [Plugin PR](../../models/GLM-5.3-Flash-BF16/ppu/optimize/20261102-plugin-sparse-mla-pr-63.md) |
| 2026-09-04 | [xing4 / PPU-01：隔离吞吐优化](20260904-xing4-ppu-isolated-e2e/README.md) |

### 历史导入

以下三项为用户提供的历史案例，性能数字沿用原始记录，项目内尚未复测。

| 案例日期 | 模型与问题 |
|---|---|
| 2026-09-03 | [Qwen3.6-35B-A3B · 海光 BW 上的 MoE、DeltaRule 与通信](20260903-imported-qwen3-6-moe/README.md) |
| 2026-09-03 | [GLM-5.2 W8A8 · 稀疏注意力、MoE 与 KV 抢占](20260903-imported-glm-5-2-w8a8/README.md) |
| 2026-09-03 | [DeepSeek-V4-Flash W8A8 · Indexer、Sparse MLA 与缓存复制](20260903-imported-deepseek-v4-flash-w8a8/README.md) |

## 维护方式

历史记录中的 heartbeat/automation 标识、`codex/*` 分支和 `~/.codex` 产物路径是当时执行器的证据，不代表当前环境；当前任务的进度与恢复流程见[执行说明](../agent-execution.md#任务进度与恢复)。案例 ID 沿用 `YYYYMMDD-<model>-<platform>-<short-objective>`。新案例用[摘要模板](TEMPLATE.md)记录目标、结论、适用边界和证据链接。每个案例只占一行，结果变化时更新原案例；逐轮实验写入模型的 `optimize/`。历史直接指向模型主记录的条目沿用原入口。
