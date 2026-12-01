# AREX-2 / PPU-166：非 prefix cache 的 profiling 与 TP2 优化

- 日期：2026-11-24（第二轮：TP2 + async）
- 平台 / Host：T-Head PPU / PPU-166，PPU-ZW810E 96 GiB
- 模型：AREX-2（BAAI，Qwen3.5 dense 多模态 27B：64 层 = 48 GDN 线性注意力 + 16 全注意力，
  视觉塔 27 层，无 MTP 权重；权重 `/mnt/cpfs/baai-ea/flagos/models/AREX-2`）
- 服务：vLLM 0.32.0 + vllm-plugin-FL（`f0e89ad3`）+ FlagGems（`641c0571`），graph `FULL_AND_PIECEWISE`，
  bf16，`max-model-len 262144`，`max-num-seqs 64`，**prefix cache off**，**无量化**
- 主记录：[baseline](../../../models/AREX-2/ppu/20261124-arex2-ppu166-noprefix-prof-opt/baseline/README.md) ·
  [optimize](../../../models/AREX-2/ppu/20261124-arex2-ppu166-noprefix-prof-opt/optimize/README.md)

## 目标

在用户已适配的 AREX-2 服务（非 prefix cache）上做一轮 profiling，定位热点算子及其 shape，
并基于当前适配服务做可验证的优化；第二轮按用户授权改用 **TP2**、**不做量化**、**打开异步调度**。

## 结论

1. **profiling（第一轮，TP1）**：服务已贴近该卡 bf16 硬件 roofline —— 同卡实测 BF16 GEMM 峰值
   **135.7 TFLOPS**、HBM 拷贝 **1.93 TB/s**；prefill GEMM 占 kernel 时间 86.6% 且折算 135-141 TFLOPS ≈ 峰值；
   decode 单请求 27.7 ms/step = **1.97 TB/s ≈ 带宽峰值**。逐 shape 的“更快 kernel”在这台机器上无法兑现
   （`op-001` 被 64 层真实权重流离线 A/B 否证：28.23 vs 28.16 ms/step）。
2. **第二轮 TP2 是真正收益**（PPU4+PPU5，ICN2 对）：
   - decode **TPOT 1.56–1.69x**（d1k 27.88→16.52 ms；d8k 37.60→24.07 ms；p32768 65.77→40.35 ms）；
   - prefill **1.58–2.19x**（单步 8k prefill 3528→1784 ms；纯 8k 单请求 3589→1979 ms；纯 32k 19342→8835 ms）；
   - 输出吞吐 **1.31–1.71x**；
   - **未量化**，greedy 输出与源适配 TP1 服务**逐字一致**。
3. **async scheduling 在 TP1 与 TP2 上都性能中性**（TPOT |Δ|≤2.5%）；按用户要求保留开启（无回归、无数值变化）。
4. 已知非线性：`p1024d1024c16` 的 TTFT 未改善（混合批次 + 串行两步 prefill），但吞吐仍 1.41x。

## 交付配置

```text
--tensor-parallel-size 2 --async-scheduling --no-enable-prefix-caching \
--max-model-len 262144 --max-num-seqs 64 --gpu-memory-utilization 0.90 \
--compilation-config '{"cudagraph_mode":"FULL_AND_PIECEWISE","cudagraph_capture_sizes":[1,2,4,8,16,32,64]}'
```

启动器：`/mnt/cpfs/baai-ea/flagos/jinghao/arex-2/opt-20261124/00-control/start-model-tp2-async.sh`
（容器 `arex-2-opt-20261124`，卡 PPU4+PPU5，端点 `127.0.0.1:18084`，KV cache 1,825,701 tokens = 7.0x）。

## 适用边界

- 结论限于 PPU-166、PPU4+PPU5（ICN2 对）、该镜像/revision、bf16 无量化、graph `FULL_AND_PIECEWISE`、
  prefix cache off 与所测 shape/并发（1k–32k 输入、128–1024 输出、c1–c16）。
- 未覆盖：多模态（图像/视频）路径在 TP2 下的正确性与性能、c32/c64 长上下文、真实流量到达模式下的 async 效果、
  TP4/TP8 扩展。
- TP2 需要成对空闲 ICN 卡；若只有单卡可用，回退 `start-model-tp1-ref.sh`（TP1）。


## 2026-11-26：评估包 P0 修复 + 环境迁移到 PPU-167

针对 `arex-ppu-eval-bundle-20261126` 问题 1（AREX-2 首请求 >300s autotune → EngineDeadError）：

- **复现**：空调优库首个 4K 请求 116.7 s（PPU-166）；把同一 RPC deadline 缩到 60 s 后复现完全相同的死亡签名
  `RPC call to sample_tokens timed out` → `EngineDeadError`。根因是 FlagGems LibTuner 每个新 shape 实测
  约 92–114 个候选配置（调优库单表 145 key / 13,338 行），4K 预填累计数百秒越过 300 s 超时。
- **修复**（已落到 `/mnt/cpfs/baai-ea/flagos/jinghao/arex-2/`）：启动脚本 `start-model-opt-tp2-async.sh`
  增加共享预调优库 `FLAGGEMS_CACHE_DIR`、`VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS=3600`、
  `--reasoning-parser qwen3`、`--enable-auto-tool-choice --tool-call-parser qwen3_coder`；
  新增 `warmup-arex2.sh`（长度阶梯 + 并发档预热/建库）。
- **验证（PPU-167，fresh engine）**：空调优库 125.4 s（不崩溃）→ Host 预热后**首个 4K 请求 22.7 s、autotune 新增 0 行**
  → 第二发 **1.13 s**；新长度 5000 tokens 首发 22.0 s、第二发 1.35 s。解析器实测：CoT 进入
  `message.reasoning`（content 干净），tool call 返回 `finish_reason=tool_calls`。
- **重要发现**：调优库是 **per-host** 的（166 的库在 167 不命中），交付方式是在目标 Host 跑一次 warmup 建库。

详细记录：`optimize/fc-004-first-touch-autotune-fix.md`；环境迁移证据（镜像 ID / 挂载一致性）见 optimize/state.yml。

## 实验索引

| id | 内容 | 结论 |
|---|---|---|
| `fc-001` | TP1 + async scheduling | 无收益，回退 |
| `op-001` | 按 shape 混用 vendor BLAS / FlagGems | 离线高保真 A/B 否证，回退 |
| `fc-002` | TP1 → TP2 | **retained**：decode 1.56–1.69x，prefill 1.58–2.19x |
| `fc-003` | TP2 + async scheduling | retained（按要求开启；实测中性、数值一致） |
| `fc-004` | 首请求 autotune 崩溃修复 + 环境迁移 PPU-167 | retained：4K 首发 22.7 s → 稳态 1.13 s，autotune 0 行，不崩溃 |