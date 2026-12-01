# profiling-02：优化后版本的热点复测（PPU-166 / 非 prefix cache）

状态：diagnostic。日期：2026-11-24。对象：opt-001 候选（`VLLM_FL_FLAGOS_WHITELIST`）
与适配原样配置，在**同一张空闲卡（物理卡 11）**、同一 engine 配置（graph FULL、prefix cache 关）、
同一 workload（真实文档表格页两步抽取，输出 998 token）下各采集一次。

采集：`opt-20261124/commands/31-decode-profile.py --mode graph --gpu 11`，
产物 `results/decode-graph-opt.json`（候选）与 `results/decode-graph-base-c11.json`（对照）。

## 1. 总体

| 指标 | 适配原样 | 优化后 | 变化 |
|---|---|---|---|
| content 阶段 wall | 5.412 s | **3.300 s** | −39% |
| 每 token wall | 5.42 ms | **3.31 ms** | −39% |
| host CPU / token | 3.85 ms | **1.77 ms** | −54% |
| device kernel 合计 / token | ≈1.64 ms | ≈1.61 ms | 基本持平 |

即：吞吐/延迟收益全部来自 host 侧每 step 开销下降；device 总时间没变。

## 2. 优化后版本的热点（content 阶段，998 token）

| 排名 | kernel / 类别 | 每 token 调用 | ms/token | 占 device 比例 | shape |
|---|---|---|---|---|---|
| 1 | 原生 hggc GEMM，3 个 `gemvt_op` 变体 | 96 | **0.575** | ~36% | qkv [1,896]×[1152,896]、o [1,896]×[896,896]、gate_up [1,896]×[9728,896]、down [1,4864]×[896,4864] |
| 2 | 文本 decode FlashAttention（fwd 0.287 + combine 0.146） | 24 | **0.433** | ~27% | q [1,14,64]；k/v [236318,16,2,64]，kv≈1.6–2 K |
| 3 | lm_head triton `linear_kernel` | 1.13 | **0.284** | ~18% | [1,896]×[151936,896] bf16 |
| 4 | 融合 epilogue：rms_norm 0.099 + silu_and_mul 0.048 + cat/split 0.053 | 96 | **0.200** | ~12% | [1,896] / [1,9728]→[1,4864] |
| 5 | KV cache 写入 `_reshape_and_cache_flash_kernel_thead` | 24 | 0.031 | ~2% | 每层 1 次 |
| — | vision SDPA（每张图一次） | 32 次/图 | 91 ms/图 | 一次性 | [1,5476,16,80]，head_dim 80 |

与 baseline 的差异：

- **GEMM 路径换了**：baseline 走 FlagGems `gemv_kernel_ppu`（547.2 ms），优化后走原生 hggc
  `gemvt_op`（574.2 ms，device +5%）；因为 host 降得更多，端到端仍快 39%。
  说明 `VLLM_FL_FLAGOS_WHITELIST` 在实际服务路径里对 decode GEMM **没有生效**
  （profile 中 FlagGems GEMM kernel 数量为 0），实际效果等价于“GEMM 走原生 + FlagGems 其余全关”。
  机制待查（`only_enable(include=...)` 单独使用是有效的，已用 1 分钟探针验证），
  但**不影响本候选的端到端结论**；若要真正保留 FlagGems GEMM，下一步应改用
  `VLLM_FL_FLAGOS_BLACKLIST`（黑名单结构型算子）再 A/B。
- **vision SDPA 反而快了**：135.5 → 90.6 ms（−33%）。baseline 的 SDPA 被 FlagGems 的
  `_scaled_dot_product_flash_attention` 接管，优化后回落到 torch 原生 flash kernel
  （`Flash_fwd_kernel_traits<96,128,...>`），head_dim 80 这个 shape 上原生 tiling 更合适。
  这也说明 FlagGems 的 ATen 级替换在该 workload 上不是“越多越好”。

## 3. 新的瓶颈判断

- device 侧已很紧凑：GEMM ≈0.575、attention ≈0.433、lm_head ≈0.284 三者合计约 1.29 ms/token，
  lm_head 已达约 1.4 TB/s，GEMV 每次约 6 µs（cudagraph 内），attention 受 kv 读取带宽限制。
- **host 仍是第一位**：1.77 ms/token（batch 4 时 0.80 ms/step），仍高于 device。
  下一步收益更可能来自减少 vLLM 每 step 的 host 开销或提高有效 batch（更多并发/更长的
  连续 batching），而不是再抠这几个 kernel 的 tile。
- 若要继续在算子侧拿 5% 级别的收益，顺序是：① 用黑名单方式把 FlagGems GEMM 加回来并 A/B
  （预期 device −5%，端到端 <1%）；② lm_head/attention 需要改布局或 batch，不属于本 workload 的
  低成本改动。

## 4. 证据

远端 `/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/opt-20261124/`：
`results/decode-graph-opt.json`、`results/decode-graph-base-c11.json`、
`logs/decode-graph-opt.log`、`logs/decode-graph-base-c11.log`。
部署脚本：`/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/start-model-opt.sh`
（简化版，sha256 ab70235b398d121430fe2e1e5a06de62717644e886f3c658961381c251e4ac44；已做容器内 smoke：
health 200（60 s）/ enable_prefix_caching=False / graph capture 完成 / 端口正常回收）。
