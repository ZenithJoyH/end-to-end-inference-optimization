# 20261124-bge-reranker-ppu166-noprefix-prof-opt / baseline

- 模型：BGE-reranker-v2-m3（XLM-RoBERTa-large cross-encoder，classify/pooling，仅 /rerank、/score，无 decode）
- Host / 容器：PPU-166 / `bge-reranker-opt-20261124`（从源适配容器 `bge-reranker` 复刻；镜像 `ppu-plugin32-base` 同 digest）
- 设备：PPU1（`CUDA_VISIBLE_DEVICES=1`），单卡 TP1
- 服务：vLLM 0.32.0 + vllm-plugin-FL，graph PIECEWISE，bf16，max-model-len 8192，**prefix cache off**（`--no-enable-prefix-caching`，引擎实际 `enable_prefix_caching=False`）
- 优化目标：**延迟优先**（P50/P99），同时记录吞吐
- 门禁：`image_lineage=verified`、`mount_parity=passed`（证据见 state.yml）

## 服务身份

| 项 | 值 |
|---|---|
| 启动器 | `00-control/start-model-plain.sh`（SHA 见 state.yml） |
| 端点 | `http://127.0.0.1:18090` |
| argv | 见 `baseline/state.yml` service.argv；与适配 argv 一致，仅端口/卡号与显式 `--no-enable-prefix-caching` 不同 |
| 实际 graph | PIECEWISE |
| 前缀缓存 | false（启动日志实测） |
| 冷启动 | 全新容器首次启动约 19 min（graph capture 950 s + per-shape JIT/autotune）；暖缓存重启约 80–100 s |

## Workload 契约

| 字段 | 主线 | 扩展 |
|---|---|---|
| endpoint | `POST /rerank` | 同 |
| query tokens | 64（实测 66） | 同 |
| document tokens | 512（实测 509–511） | 1024 / 2048 |
| docs/request | 1 | 1 |
| concurrency | 64 | 64 |
| requests/round | 128 | 64 |
| rounds | 5 | 1 |
| warmup | 512（覆盖 shape/JIT） | 16 |
| 指标 | p50_ms、p99_ms（主）、rps、input_token_throughput_tps | 同 |

客户端：`benchmarks/rerank_perf.py`（远端副本 `00-control/rerank_perf.py`，SHA 见 state.yml）。

## 无 profiler 基线结果（q64/d512，C64，N128，5 轮）

| 轮次 | rps | p50 ms | p99 ms | 说明 |
|---|---:|---:|---:|---|
| 1 | 85.0 | 237.2 | 1164.3 | 含一次约 1.16 s 的尾部长尾（warmup 后仍有一次性 stall） |
| 2 | 207.5 | 236.4 | 299.1 | 稳态 |
| 3 | 199.4 | 239.7 | 296.9 | 稳态 |
| 4 | 209.1 | 235.4 | 296.1 | 稳态 |
| 5 | 207.2 | 238.0 | 293.8 | 稳态 |
| 合计 | 160.2 | 237.2 | 1159.0 | 保留全部轮次；稳态仅取 2–5 轮 |

稳态（2–5 轮）：**rps ≈ 206，p50 ≈ 237 ms，p99 ≈ 296 ms**。
warmup 512 请求本身 100.5 rps、p50 302 ms、p99 2054 ms（含 shape/autotune 预热）。

## 扩展 shape 基线（C64，N64）

| 场景 | rps | p50 ms | p99 ms | 备注 |
|---|---:|---:|---:|---|
| d1024 | 19.9 | 2043 | 3125 | max_num_batched_tokens 默认 8192 下每步仅约 7 seq |
| d2048 | 5.2 | 9784 | 12095 | 每步约 3 seq，排队严重 |

## Profiling（诊断，非正式性能证据）

- 采集：API `POST /start_profile` / `POST /stop_profile`，torch profiler，`record_shapes=true`，gzip；窗口内 32 请求、C32、4 个 scheduler step（batch = 1/14/14/3 seq，578 tok/seq）。
- 证据：`02-profile/traces-api/steady-q64-d512-c64-n32_rank0.*.pt.trace.json.gz` 与 `*.profiler_out.txt`（远端绝对路径见 state.yml）。
- 稳态大 batch（14 seq，8096 token）单步：GPU kernel 合计 **54.3 ms**，wall 60.6 ms；其中
  - `mm_kernel_ppu` **42.4 ms（78%）**：每层 4 个 GEMM，shape 为 M=8096、K/N = 1024×3072（QKV）、1024×1024（out）、1024×4096（FFN1）、4096×1024（FFN2）；
  - attention（vendor FA `cutlass FlashAttnFwdSm80`）**7.8 ms（14%）**：B=14，S=578，H=16，D=64；
  - `triton_poi_fused_gelu_1` 2.7 ms（5%），`triton_per_fused_add_native_layer_norm_0` 1.3 ms（2.4%）。
- 结论：稳态为 GPU-bound，GEMM 是绝对热点；调度粒度（max_num_batched_tokens=8192，仅 14 seq/step）使 GEMM M 偏小、step 数偏多，是 d1024/d2048 退化的直接原因。

## 未完成 / 下一步

- 候选实验：调度粒度（max-num-batched-tokens）、GEMM 后端（flagos vs vendor）、算子级 GEMM/attention 调优。
- 后续结论（见 optimize/）：最终采用窄方案 op-005（ATen 层仅排除 8 个 GEMM 算子，默认关闭）：
  主场景 p50 218.3 ms（-7.9%）、rps 237.8（+15.8%）；d1024 -87.7%、d2048 -69.0%；
  未设变量时回归与 baseline 一致。
- 精度：本模型无 chat/completions，正式精度门禁不适用；候选需做 score 数值对比（CPU FP32 参考或 baseline 服务输出）与排序一致性检查。