# 20261124-arex2-ppu166-noprefix-prof-opt / optimize

- 模型：AREX-2（27B dense 多模态，48 GDN + 16 全注意力，无 MTP）
- Host / 容器：PPU-166 / `arex-2-opt-20261124`（源适配容器 `arex-2` 复刻，镜像与挂载门禁通过）
- 服务：vLLM 0.32.0 + vllm-plugin-FL + FlagGems，graph `FULL_AND_PIECEWISE`，bf16，prefix cache off，**无量化**
- 设备：第一轮 TP1（PPU4）；第二轮 TP1 参照（PPU4）、TP2（PPU4+PPU5，ICN2 对）
- 优化目标：延迟优先（TPOT 主、TTFT 守护），记录吞吐

## 第一轮：诊断 + 两个候选被否

实验文档：[fc-001 async 调度](fc-001-async-scheduling.md) · [op-001 shape/vendor MM](op-001-shape-vendor-mm.md) · [fc-004 首请求 autotune](fc-004-first-touch-autotune-fix.md)。

1. 两阶段都贴近硬件 roofline（见 `../baseline/README.md`）：prefill GEMM ≈ 135-141 TFLOPS = 实测峰值；
   decode 单请求 27.7 ms/step = 1.97 TB/s ≈ HBM 峰值。
2. 唯一有量级意义的缺口：**decode 批化后每 step 变慢**（批 8：37.6 ms vs 单请求 27.7 ms）。
   逐 shape 微基准把它指向窄输出投影（N=5120/6144，M≤16）上 FlagGems `mm_small_m_*` 家族并行度不足，
   vendor BLAS 在同 shape 快 1.9-2.3x。
3. 两个候选实测结论（详见文档）：
   - `fc-001-async-scheduling`（TP1 开 async）：TPOT Δ≤0.5%，**无收益**；
   - `op-001-shape-vendor-mm`（按 shape 走 vendor BLAS）：64 层真实权重流 full-fidelity 离线 A/B
     28.23 vs 28.16 ms/step，**无收益**；逐 shape 的 1.9-2.3x 被证明是 L2 测量偏置。

## 第二轮：TP2 + async（用户指定配置，无量化）

| experiment | 方向 | 变量 | 状态 | 文档 |
|---|---|---|---|---|
| fc-002 | framework/拓扑 | TP1 → TP2（异步均关） | **retained（主线切换 TP2）** | [fc-002-tp2.md](fc-002-tp2.md) |
| fc-003 | framework/调度 | TP2 上 `--async-scheduling` | **retained（按要求开启，实测中性）** | [fc-003-tp2-async-scheduling.md](fc-003-tp2-async-scheduling.md) |

### 最终交付配置（TP2 + async scheduling）

```text
/usr/local/bin/python3 -m vllm.entrypoints.openai.api_server \
  --model /mnt/cpfs/baai-ea/flagos/models/AREX-2 --served-model-name AREX-2 \
  --host 127.0.0.1 --port 18084 --tensor-parallel-size 2 \
  --max-model-len 262144 --max-num-seqs 64 --gpu-memory-utilization 0.90 \
  --limit-mm-per-prompt '{"image":1,"video":0}' --no-enable-prefix-caching --async-scheduling \
  --compilation-config '{"cudagraph_mode":"FULL_AND_PIECEWISE","cudagraph_capture_sizes":[1,2,4,8,16,32,64]}'
```

启动器：`00-control/start-model-tp2-async.sh`（容器内执行，卡 PPU4+PPU5；
SHA-256 `a2dcd489ad71ec11a1af3c2c80490eaf665dcb29da562e065ea09dec19a87e16`）。

**已交付到适配工作根**（用户指定，2026-11-25）：`/mnt/cpfs/baai-ea/flagos/jinghao/arex-2/start-model-opt-tp2-async.sh`
（精简版，SHA-256 `1f57a417885fc490864f27e40263c80b37b452ad75840a4574e04e3134fc78ce`）与同目录说明
`start-model-opt-tp2-async.md`；原适配脚本 `start-model.sh`（SHA-256 `e65248b2…26a6`，TP1）未改动。
用该脚本复测（2026-11-25 09:38 启动）：d8k TTFT 1770 ms / TPOT 24.04 ms / 212 tok/s，与下表一致。

**触发请求 demo**：同目录 `demo-request.sh`（SHA-256 `c7aa98a3fd945bfc464cd48d2e10f15472bd6691180662f1b0b662f414e023af`），
一行运行 `bash /mnt/cpfs/baai-ea/flagos/jinghao/arex-2/demo-request.sh`，覆盖
`/v1/completions`（文本非流式）、`/v1/chat/completions`（流式）与图文 data-URL 三个示例；
2026-11-25 在交付实例上三条全部跑通（图文请求 prompt 524 tokens，能正确描述 arex-logo.png）。

交付实例（2026-11-24 测量完成后由该脚本重启）：PID 329468，启动 2026-11-25 09:33，端点 `127.0.0.1:18084`，
`GPU KV cache size: 1,848,192 tokens`（262,144 上下文 7.05x）。停止：
`docker exec arex-2-opt-20261124 bash 00-control/clean-vllm.sh`。

### 同协议对比（同机同容器、先后串行；TP1 参照在同一天 22:16–22:26 重测）

| scenario | 指标 | TP1 | TP2（async off） | TP2+async（交付） | TP2+async/TP1 |
|---|---|---:|---:|---:|---:|
| d1k | median TTFT ms | 492.5 | 305.4 | 307.0 | **1.60x** |
| d1k | mean TPOT ms | 27.88 | 16.52 | 16.52 | **1.69x** |
| d8k | mean TTFT ms | 3528.4 | 1770.3 | 1784.4 | **1.98x** |
| d8k | mean TPOT ms | 37.60 | 24.03 | 24.07 | **1.56x** |
| d8k | output tok/s | 123.3 | 212.2 | 211.4 | **1.71x** |
| p1024d1024c16 | mean TTFT ms | 10172.8 | 11441.3 | 10163.1 | 1.00x |
| p1024d1024c16 | mean TPOT ms | 40.56 | 25.35 | 25.99 | **1.56x** |
| p1024d1024c16 | output tok/s | 317.0 | 438.2 | 445.7 | **1.41x** |
| p8192d256c4 | mean TPOT ms | 55.68 | 33.38 | 33.92 | **1.64x** |
| p8192d256c4 | output tok/s | 36.4 | 33.4* | 47.8 | 1.31x |
| p32768d256c2 | mean TTFT ms | 32351.6 | 25708.0 | 20522.0 | **1.58x** |
| p32768d256c2 | mean TPOT ms | 65.77 | 40.30 | 40.35 | **1.63x** |
| p32768d256c2 | output tok/s | 10.4 | 14.2 | 16.6 | **1.60x** |
| 纯 prefill 8k（单请求） | median TTFT ms | 3589 | — | 1979 | **1.81x** |
| 纯 prefill 32k（单请求） | TTFT ms | 19342 | — | 8835 | **2.19x** |

`* p8192 async off 的 TTFT 首触发编译空洞污染了该轮吞吐，TPOT 不受影响。

### 结论

1. **TP2 是这一轮真正的收益来源**：decode TPOT 1.56–1.69x、输出吞吐 1.3–1.7x、长上下文 prefill 1.6–2.2x；
   且未量化、未改权重，greedy 输出与源适配 TP1 服务逐字一致。
2. **async scheduling 在 TP2 上仍为中性**（TPOT |Δ|≤2.5%，噪声内）；按用户要求保留开启，无回归。
3. 已知非线性：`p1024d1024c16` 的 TTFT 没有改善（混合批次 + 串行两步 prefill 的通信/调度代价），
   但该场景吞吐仍提升 1.41x；TP2 的 prefill 收益在“单步大 batch”时最大。
4. TP2 的边界：占用 2 张 ICN2 对卡（PPU4+PPU5），需成对空闲；KV cache 6.96–7.05x（262k 上下文），
   单卡权重 27 GB → 显存余量更充裕。


## 多模态图片数量上限（2026-11-25 额外实测，非本轮优化主线）

图片张数限制分三层，模型架构本身没有"最多 N 张"的硬编码：

1. 服务层（唯一显式上限）：`--limit-mm-per-prompt '{"image":N,"video":0}'`，超过返回 400
   `At most N image(s) may be provided in one prompt`；原适配 N=1，多图启动器 N=4。
2. 单图 token 上限：`vision_config.num_position_embeddings = 2304`（patch 16 / spatial_merge 2），
   即单图 ≈2304 视觉 token ≈1536×1536 输入（实测单图 1536² → 2314 token 含文本）。
3. 总预算：整条 prompt ≤ `max-model-len = 262144`；显存与视觉编码器缓存决定实际可达上限
   （启动日志 encoder cache 预算 16384 token 不是硬性拒绝条件）。

实测（PPU-166 / TP2 / 本容器）：

| limit | 输入 | 结果 | prompt tokens |
|---|---|---|---:|
| 16 | 16 × 256×256 | ok | 1,122 |
| 64 | 32 × 256×256 | ok | 2,170 |
| 64 | 64 × 256×256 | ok | 4,282 |
| 16 | 16 × 1536×1536 | ok | 36,954 |
| 64 | 24 × 1536×1536 | ok | 55,402 |
| 64 | 32 × 1536×1536 | ok | 73,850 |
| 16 | 32 张 | 400 At most 16 image(s) | — |

推算：按 262,144 上下文，满尺寸图理论上限约 113 张、最小图约 3,900 张；实际由显存/缓存与参数决定。
业务上应按 token 预算约束（张数 × 单图 token ≤ 可用上下文）而不是按张数。
单图超过 1536×1536（如 2048²/3072²）超出 `num_position_embeddings` 插值范围，探测中出现过服务崩溃，未纳入支持范围。


## 2026-11-26：评估包 P0（首请求 >300s autotune 崩溃）复现与根因

评估包 `arex-ppu-eval-bundle-20261126` 问题 1（AREX-2 :8040 首请求 300s 调优 → EngineDeadError）在
PPU-166 同镜像环境复现并定位：

- 用全新 `FLAGGEMS_CACHE_DIR` 测“单个新形状首次调用”：4096×5120×34816 = **90.58 s**，
  4096×17408×5120 = **32.45 s**（合计 123 s）；同形状缓存命中 = **0.04 s**。
- 一条 4K 预填约引入 8 个新 GEMM 形状 → 250–700 s，超过 `VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS`（默认 300 s）
  → `RPC call to sample_tokens timed out` → EngineDeadError。
- 机制：FlagGems LibTuner 每个新 shape key 实测 ~92–114 个候选 config（生产 DB：单表 13,338 行 / 145 key）。
- `USE_FLAGTUNE=0` 只把耗时降到 123→53.9 s，**不足以**消除超时（评估包建议的开关不是根治）。
- 根治：预调优 DB（`FLAGGEMS_CACHE_DIR`/`FLAGGEMS_DB_URL`）、离线 `pretune` CLI、启动预热；
  兜底调大 RPC 超时；可选装 `xgboost` 让 FlagTune cost-model 生效。
- 附带：本构建已注册 `--reasoning-parser qwen3` 与 `--tool-call-parser qwen3_coder`，可直接补齐。

详细记录（远端）：`/mnt/cpfs/baai-ea/flagos/jinghao/arex-2/opt-20261124/02-issues-first-touch-autotune-20261126.md`

## 复现入口

- 远端根：`/mnt/cpfs/baai-ea/flagos/jinghao/arex-2/opt-20261124`
- 启动器：`00-control/start-model-tp2-async.sh`（交付）、`start-model-tp-noasync.sh`（对照）、
  `start-model-tp1-ref.sh`（TP1 参照）、`start-model-prof.sh`（带 profiler 端点，第一轮）
- 测量：`00-control/ab-protocol.sh`（全场景）、`00-control/clean-vllm.sh`（停服清理）
- 证据：`01-baseline/`、`02-profile/`、`03-opt/{tp1-ref,tp2-noasync,tp2-async,base,cand-async}/`、`04-logs/`

## 未完成 / 下一步

- 多模态（图像/视频）路径在 TP2 下的正确性与性能未验证；
- 更高并发（c32/c64 长上下文）与真实流量到达模式下的 async 效果未覆盖；
- 若继续提升：需要量化（用户已排除）或更多卡（TP4/8）；当前 bf16+TP2 已把两个阶段的 roofline 同步提高约 1.6-2x。

## 2026-12-01 本地记录审计

原三阶段身份中的基线为 **PPU-166 / TP1 / PPU4**；`optimize/state.yml` 曾把 TP2 及后续 PPU-167 部署历程写进 `identity.topology`，本次按 baseline/acceptance 与原实验正文恢复基线身份。原字段全文与逐阶段适用范围保存在该文件的 `record_identity_review`。

fc-002/003 的 PPU-166 TP2 结果、fc-004 的 PPU-166 复现与 PPU-167 TP2 验证、交付候选及其原决定均保留。它们是历史部署/验证记录，**不作为本 TP1 anchor 下同拓扑软件验收，也不证明当前运行态**。原 acceptance 仍为 `not_run`；未补造 TP2 或 PPU-167 baseline/gate。下一次实际运行先确认目标，再创建对应 Host/拓扑/anchor 的新案例。

本次只核对本地记录；原记录备份与校验见[记录审计报告](../../../../../docs/project-record-audit-20261201.md)。
