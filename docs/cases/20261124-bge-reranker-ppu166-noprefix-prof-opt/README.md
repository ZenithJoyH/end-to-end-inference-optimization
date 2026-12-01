# BGE-reranker-v2-m3 / PPU-166：非 prefix cache 下的 profiling 与 GEMM 后端替换

- 日期：2026-11-24
- 平台 / Host：平头哥 PPU / PPU-166，单卡 TP1（PPU1）
- 模型：BGE-reranker-v2-m3（XLM-RoBERTa-large cross-encoder，`/rerank`、`/score`，无 decode）
- 服务：vLLM 0.32.0 + vllm-plugin-FL，graph PIECEWISE，bf16，max-model-len 8192，prefix cache off
- 主记录：[optimize](../../../models/BGE-reranker-v2-m3/ppu/20261124-bge-reranker-ppu166-noprefix-prof-opt/optimize/README.md) ·
  [baseline](../../../models/BGE-reranker-v2-m3/ppu/20261124-bge-reranker-ppu166-noprefix-prof-opt/baseline/README.md) ·
  [acceptance](../../../models/BGE-reranker-v2-m3/ppu/20261124-bge-reranker-ppu166-noprefix-prof-opt/acceptance/README.md)

## 结论

1. 稳态 GPU-bound。q64/d512、C64 下单个 14-seq step 的 54.3 ms kernel 时间中，
   **GEMM 78%**（M=8096；K/N=1024x3072、1024x1024、1024x4096、4096x1024 ×12 层）、
   attention 14%（B=14/S=578/H=16/D=64）、gelu 5%、add+layer_norm 2.4%。
2. FlagGems 提供的 GEMM 路径（`mm_kernel_ppu`）+ Python dispatch 有明显开销。2×2 消融证明
   收益来自 **FlagGems ATen 注册层**（只关 Plugin flagos dispatch 无收益）。最终按窄方案落地：
   在 ATen 层仅注册 include 白名单（plugin 原生平台配置 `thead.yaml` 的 `flagos_whitelist`，1812 项；
   **无自定义环境变量、无代码补丁**）：
   - 主场景 p50 237.2→**214.8 ms（-13.1% vs 同轮 native 247.1）**、p99 279.0 ms、rps **238.0**（6/6 轮稳定无 stall）；
   - q64/d1024 p50 2081→**255 ms（-87.7%）**，q64/d2048 p50 1850→**573 ms（-69.0%）**；
   - 29 对分数对 CPU FP32 参考 max_abs_error 0.005952（阈值 0.02），排序 12/12 一致；
   - 未设变量时回归与 baseline 一致（p50 236.4 / rps 206.1），默认零影响；
   - 语义更正（op-006）：该候选是 **include 白名单路径**（注册 1085 个 ATen 算子），不是“只排除 GEMM”；
     纯原生 blacklist 上限约 230 ms，算子级二分全部无收益；编译产物 178→28 个 kernel，缓存移植不迁移收益。
   - 对照（superseded）：全量 `USE_FLAGGEMS=0` 主场景 p50 209.8 / rps 243.8，收益更大但改动面更宽。
3. 调度粒度方向已到边界：`max_num_batched_tokens` 不能小于 max_model_len 8192；
   调大超出编译范围（compile_ranges_endpoints=[8192]）会触发逐形状重编译/autotune，
   延迟灾难性退化（p50 13 s 级）。

## 适用边界

- 仅限本 host/卡/容器、graph PIECEWISE、prefix cache off 与已测 shape；结论为
  `performance_only`（模型无 chat/completions，chat 四场景 formal 不适用）。
- 未覆盖 >512 batch、满 8192 上下文并发、fp16、多卡。
- 归因（op-003，2×2 消融）已完成：只关 **Plugin flagos dispatch 层**无收益（p50 243.7、rps 155.5），
  只关 **FlagGems ATen 层**即得到全部收益（p50 209.8、rps 243.8）→ 收益来自 FlagGems ATen 注册层。
  在 ATen 层内只排除 8 个 GEMM 算子可复现约 90% 收益（p50 216.9、数值/排序不变），
  剩余约 7 ms 来自其它 FlagGems 小算子。