# 20261124-arex2-ppu166-noprefix-prof-opt / baseline

- 模型：AREX-2（BAAI，Qwen3.5 dense 多模态，27B；64 层 = 48 GDN 线性注意力 + 16 全注意力，视觉塔 27 层，无 MTP 权重）
- Host / 容器：PPU-166 / `arex-2-opt-20261124`（从源适配容器 `arex-2` 复刻；同镜像 `ppu-plugin32-base`、同 digest、同 `/mnt:/mnt` 挂载）
- 设备：PPU4（`CUDA_VISIBLE_DEVICES=4`），单卡 TP1，PPU-ZW810E 96 GiB
- 服务：vLLM 0.32.0 + vllm-plugin-FL（`f0e89ad3`）+ FlagGems（`641c0571`），graph `FULL_AND_PIECEWISE`，bf16，`max-model-len 262144`，`max-num-seqs 64`，**prefix cache off**（`--no-enable-prefix-caching`）
- 门禁：`image_lineage=verified`、`mount_parity=passed`（证据见 state.yml）
- 本 baseline 服务额外带 `--profiler-config.*`（仅为采集 trace 注册 `/start_profile`；性能测量时未启动 profiler）

## 服务身份

| 项 | 值 |
|---|---|
| 启动器 | `00-control/start-model-prof.sh`（SHA-256 `9a56e73f…c5d`，见 state.yml） |
| 端点 | `http://127.0.0.1:18080`（容器 network=host） |
| argv | 与适配 argv 完全一致 + `--no-enable-prefix-caching` + profiler 端点参数；见 state.yml `service.argv` |
| 冷启动 | 35 min（torch.compile 436 s + PIECEWISE 7 档捕获 + 逐 shape autotune）；warm cache 重启显著更快 |

## Workload 契约（非 prefix cache，random 数据集，`--ignore-eos`）

| scenario | input | output | concurrency | prompts | 用途 |
|---|---:|---:|---:|---:|---|
| d1k | 1024 | 128 | 1 | 8 | decode 单请求带宽下限 |
| d8k | 1024 | 128 | 8 | 16 | decode 稳态（批 8） |
| p1024d1024c16 | 1024 | 1024 | 16 | 32 | dev decode-heavy |
| p8192d256c4 | 8192 | 256 | 4 | 8 | prefill-heavy |
| p32768d256c2 | 32768 | 256 | 2 | 4 | 长上下文 prefill |
| ctx-scale | 1024…32768 | 64 | 1 | 1 | decode 上下文伸缩 |

## 基线结果（warm，每项 1 轮；A/B 协议见 `00-control/ab-protocol.sh`）

| scenario | mean TTFT ms | mean TPOT ms | 备注 |
|---|---:|---:|---|
| d1k | 1276 | 27.7 | ≈ 权重流带宽下限（54.7 GB / 27.7 ms = 1.97 TB/s） |
| d8k | 3525 | 37.6 | 批 8 稳态；GPU kernel 实测 ~29.8 ms/step |
| p1024d1024c16 | 10845 | 40.6 | |
| p8192d256c4 | 14528 | 55.8 | 8k 上下文 decode TPOT 上升（KV 读） |
| p32768d256c2 | 31414 | 65.9 | 32k 上下文 decode TPOT 上升 |
| ctx-scale (1k→32k) | — | 27.16/27.31/28.12/28.65/29.40 | conc1：TPOT 随上下文仅 +2.2 ms |

早期独立测量（不同时间、同服务）：p8192 TTFT 11.6–14.4 s、TPOT 60.4–64.9 ms；p32768 TTFT 33.8–36.3 s、TPOT 76.0 ms；
p1024d1024c16 TPOT 40.5–42.9 ms。波动来自逐 shape 编译/autotune 首触发与宿主共享负载，A/B 只使用同一协议同轮次比较。

## Profiling（诊断，非正式性能证据）

- 采集：`--profiler-config.profiler=torch` + `POST /start_profile`（vllm bench serve `--profile`），`record_shapes=true`，gzip；4 个窗口（8k prefill、32k prefill、1k/256 decode c8、c1）。
- 证据：`02-profile/traces/prof-*.trace.json.gz`、`02-profile/prof-*.summary.txt`、`02-profile/prof-*.profiler_out.txt`（远端绝对路径见 state.yml）。

### 热点结论（kernel 时间占比）

| 阶段/窗口 | 结论 |
|---|---|
| prefill 8k（8×8192 tok，8 step） | kernel 合计 28.9 s；**GEMM `mm_kernel_ppu` 25.0 s = 86.6%**（M=8192，K=5120，N=34816/17408/16384/10240/6144/5120）；flash attention 1.28 s = 4.4%；GDN FLA chunk 全家桶 ~1.9 s = 6.7%（h_blockdim64、recompute_w_u、chunk_fwd_o、inverse、conv1d、post_conv） |
| prefill 32k（4×32768 tok，16 step） | kernel 64.4 s；**GEMM 49.5 s = 76.9%**；**flash attention 10.03 s = 15.6%**（B=2，S 至 32768，24 Q / 4 KV head，D=256）；GDN chunk ~2.9 s = 4.5% |
| decode c8（1k→1280 ctx） | kernel 11.5 s；**GEMM 10.28 s = 89.6%**（`mm_kernel_ppu` 6.97 s + `mm_small_m_kernel_ppu` 2.56 s + `linear_kernel`(lm_head) 0.76 s）；GDN recurrent 0.28 s；flash decode 0.20 s；点式/norm ~0.5 s |
| decode 单步（批 8） | 约 29.8 ms GPU kernel / step，读 54.7 GB 权重 → 1.83 TB/s |

### Roofline（同卡实测上限，`02-profile/roofline-probe.txt`）

- BF16 峰值 GEMM：4096³ 131.8 TFLOPS、8192³ **135.7 TFLOPS**
- HBM 拷贝带宽：1 GiB/4 GiB/8 GiB = 1.93/1.91/1.95 TB/s；silu 4 GiB 1.93 TB/s

**判定**：prefill 的 GEMM 已达 135 TFLOPS ≈ 100% 实测峰值；decode 单请求 27.7 ms/step = 1.97 TB/s ≈ 100% 带宽。
按 trace 反推的批 8 decode 归因（修正精度较高的一版）：

| 组成 | 每 step | 依据 |
|---|---:|---|
| GEMM（权重流） | ~28.3 ms（1.72 TB/s，≈89% 拷贝带宽） | trace 中 GEMM kernel 总时长扣除 prefill 部分；与 64 层真实权重流离线 harness 一致（28.23 ms） |
| 非 GEMM（attention/GDN recurrent/norm/点式） | ~2.7 ms | decode 窗口 kernel 总时长 ~31 ms − GEMM |
| 主机侧 step 开销 | ~6 ms | 客户端 TPOT 37.6 ms − GPU ~31 ms（trace 的 CPU 时钟域与 GPU 时钟域不可直接混用，此为差值估计） |

因此 decode 的可优化空间不是 GEMM 派发（已在带宽上限），而是 (a) ~6 ms/step 的主机侧开销（async scheduling 已测无效），
(b) prefill 非 GEMM 的 13%（长上下文 attention 15.6%@32k、GDN FLA chunk 4.5-6.7%、点式 ~4%）。


## 第二轮：TP2 参照（同日重测，22:16–22:26）

第二轮把主线切到 TP2（`fc-002`），为保持可比性，用同一 `ab-protocol.sh` 在本容器内重新测了 TP1 参照
（`00-control/start-model-tp1-ref.sh`，PPU4，async off，其余同 baseline）：

| scenario | median TTFT ms | mean TTFT ms | mean TPOT ms | output tok/s |
|---|---:|---:|---:|---:|
| d1k | 492.5 | 1291.1 | 27.88 | 26.5 |
| d8k | 3532.2 | 3528.4 | 37.60 | 123.3 |
| p1024d1024c16 | 8894.9 | 10172.8 | 40.56 | 317.0 |
| p8192d256c4 | 12090.1 | 13929.6 | 55.68 | 36.4 |
| p32768d256c2 | 31453.9 | 32351.6 | 65.77 | 10.4 |

纯 prefill（单请求、c1、8 输出）：8192 输入 median TTFT 3589 ms；32768 输入 19342 ms。
TP2 与 TP2+async 的对比见 [optimize/README.md](../optimize/README.md)。

## 未完成 / 下一步

- 候选方向与结果见 `optimize/`：`fc-001-async-scheduling`、`op-001-shape-vendor-mm`。
- 未做：W8A8/FP8 量化（改权重，超出本任务授权）、TP2（ICN 成对卡被其他容器占用）、MTP 投机（checkpoint 无 MTP 权重）。