# 服务配置对齐实验（cfg-align-01）

- 时间：2026-11-23 19:54–21:35（Asia/Shanghai）
- Host mx-60，容器 `qwen3.8-flash-opt-20261123`（本任务私有，host network），端口 18080；源容器 qwen3.8-flash 未动
- 栈：vLLM 0.32.0 + vllm-plugin-FL（op-001 QSA prefill BLOCK_N=16 默认，op-002 packed 未启用）+ FlagGems/FlagTree/MACA 3.9.0.31
- 方法：只改启动参数（env/CLI），不改源码。每配置重启服务→核验 health/max_model_len/graph capture/显存/prefix off/日志无 ERROR→跑 bench；S1/S2/S3 交替顺序，S4 单独。仅统计 completed==num_prompts 且 failed==0 的轮次。

## 0. 结论摘要

1. **参考文档最终配置在本 vLLM 0.32 栈上没有拿到 ≥5% 的净收益，最终回退 E0（当前配置）**：E1（MBT8192+seqs64）S1 +8.3%、S3 +4.1%、S4 +3.5%（均未到 5% 阈值，或仅在非门槛场景），但 S1/S2/S4 TTFT 分别 +24.5%/+15.6%/+6.2%；E2（+async）S3 output −20.8%、TTFT +762.5%（不可接受，拒绝）。
2. **机制发现（重要）**：MBT 8192 会把 QSA prefill select_config 落到 bp>2048 分支（num_warps=1），而 op-001 只改了 BLOCK_N=16、没有改 warps → 实际运行 BN16/warps1（microbench 20.3 ms vs warps2 6.35 ms）。这正是 E1 在 8192 输入/混合场景 TTFT 变差、S4 收益被吃掉的主因。**下一轮不应放弃 MBT8192，而应做“prefill 强制 num_warps=2”的 env 门控 A/B。**
3. **async scheduling 的收益有场景前提**：文档报告的是 c64/N128 场景；本轮 c8（S3）下 async 让 TTFT 从 1.82 s 涨到 15.69 s（+762%），输出吞吐 −20.8%。c8 下判定拒绝；若要评估 c64 需另立实验（本轮未测 E2 的 S4）。

## 1. 配置定义与实际生效

| cfg | 说明 | 实际启动参数要点 | health | max_model_len | graph capture | KV cache | ERROR |
|---|---|---|---|---|---|---|---|
| E0 | 控制组：当前配置重启重测 | MBT2048 / seqs32 / KV 10GiB / mamba=align / async=off / prefix off / QSA BN16 | 200 | 65536 | 7/7 | 797,290 tokens, max conc 12.17x | 0 |
| E1 | E1：MBT+并发 | MBT8192 / seqs64 / KV 10GiB / mamba=align / async=off | 200 | 65536 | 11/11 | 797,290 tokens, max conc 12.17x | 0 |
| E2 | E2：E1 + 异步调度 | MBT8192 / seqs64 / KV 10GiB / mamba=align / **async=on** | 200 | 65536 | 11/11 | 797,290 tokens, max conc 12.17x | 0 |

- 三者均 `--no-enable-prefix-caching`；日志确认 `enable_prefix_caching=False`，`--mamba-cache-mode align` 在关闭 prefix caching 时被运行时降级为 `none`（WARNING，与基线一致）。
- E3（gpu-mem-util 0.92，去掉 kv-cache-memory-bytes）与 E4（mamba-cache-mode none 显式）**未测**（时间预算）；max-model-len 69632 未纳入单变量实验。
- 启动脚本：`ab/cfg-align/run_cfg4.sh`（E0 全量）与 `run_cfg5.sh`/`run_cfg6.sh`（候选快测），sha256 见 `ab/cfg-align/` 下文件。

## 2. 每配置每场景有效轮中位数

| cfg | scene | 有效轮 | 无效轮 | output tok/s | total tok/s | req/s | TTFT mean (ms) | TPOT mean (ms) |
|---|---|---|---|---|---|---|---|---|
| E0 | S1 8192/8/c2/n4 | 3 | 0 | 3.11 | 3185.68 | 0.388 | 3488.99 | 233.31 |
| E0 | S2 4096/8/c8/n8 | 3 | 0 | 3.99 | 2045.44 | 0.498 | 11907.50 | 404.11 |
| E0 | S3 1024/1024/c8/n8 | 3 | 0 | 171.80 | 343.59 | 0.168 | 1818.71 | 44.77 |
| E0 | S4 1024/1024/c32/n32 | 2 | 0 | 280.63 | 561.27 | 0.274 | 13384.23 | 100.64 |
| E1 | S1 8192/8/c2/n4 | 2 | 0 | 3.37 | 3450.48 | 0.421 | 4343.43 | 142.12 |
| E1 | S2 4096/8/c8/n8 | 2 | 0 | 3.98 | 2044.06 | 0.498 | 13769.00 | 324.45 |
| E1 | S3 1024/1024/c8/n8 | 3 | 0 | 178.84 | 357.69 | 0.175 | 1447.17 | 43.32 |
| E1 | S4 1024/1024/c32/n32 | 2 | 0 | 290.54 | 581.08 | 0.284 | 14218.25 | 96.73 |
| E2 | S3 1024/1024/c8/n8 | 3 | 0 | 136.05 | 272.10 | 0.133 | 15685.54 | 43.63 |

（E1 的 S4 为收尾补测：1 warmup + 2 轮；E2 因时间只测 S3 3 轮。）

## 3. 相对 E0 变化（%）

| cfg | scene | d output% | d total% | d req% | d TTFT% | d TPOT% |
|---|---|---|---|---|---|---|
| E1 | S1 | +8.3 | +8.3 | +8.3 | +24.5 | −39.1 |
| E1 | S2 | −0.1 | −0.1 | −0.1 | +15.6 | −19.7 |
| E1 | S3 | +4.1 | +4.1 | +4.1 | −20.4 | −3.2 |
| E1 | S4 | +3.5 | +3.5 | +3.5 | +6.2 | −3.9 |
| E2 | S3 | −20.8 | −20.8 | −20.8 | +762.5 | −2.5 |

- 吞吐正=更好；TTFT/TPOT 正=更差（TPOT 负=更快）。
- 判定：E1 无任一门槛场景（S3/S4）≥5% 吞吐收益；E2 明确退化。→ 回退 E0。

## 4. 无效轮、失败与协议偏差

- **首次 E0 全部无效**：启动时漏了 `--served-model-name Qwen3.8-Flash-Next`，bench 按模型名请求全部 404（completed=0/failed>0、duration≈0.008 s、吞吐/TTFT=0）。该批数据已删除重测；重测后 E0 全部有效，且 numeric 与 `ab/numeric-bn16.json` 逐字符一致。
- **首次 E1 启动失败**：旧服务被 SIGKILL 后残留 `VLLM::Worker_TP` 进程占用显存（46.5 GiB/卡），新 worker 报 `MXKW ... ioctl create queue block timeout`、health 600 s 未起（图捕获前即失败）。清理残留 worker 后重测成功；stop 流程已改为 pkill -9 主进程 + VLLM::Worker + vllm。
- S4 由原计划 c64/n128 降级为 **c32/n32**（时间预算）；仅 E0（2 轮）与 E1（2 轮）有 S4。
- E1/E2 的 S1/S2 为 2 轮、S3 为 3 轮；E0 为 3 轮。轮间 TTFT 波动明显，单轮不足以下结论，比较一律用中位数。

## 5. 守护项

- **S3 TPOT**：E1 −3.2%、E2 −2.5%（均不是退化，≤2% 退化门限通过）。
- **ERROR/OOM**：E0/E1/E2 服务日志 `ERROR_count=0`，无 OOM，health=200。
- **graph capture**：E0 7/7；E1/E2 11/11（seqs64 使 planner capture size 列表变长）。
- **数值 sanity**（temperature=0、seed=1234、max_tokens=64、3 条固定 prompt）：E0/E1/E2 输出与 `ab/numeric-bn16.json` 逐字符一致（含 reasoning 前段）。

## 6. 机制发现

### 6.1 MBT8192 触发 QSA prefill num_warps=1 分支（E1 TTFT 变差的解释）

- QSA prefill 的 `_select_config` 按 batch prefill token 数（bp）选 kernel 配置：`bp>2048` 时落到 `num_warps=1` 分支。当前 `max-num-batched-tokens=2048` 时实际永不进入该分支；改成 8192 后，8192/4096/混合场景很容易触发 `bp>2048`。
- op-001 只把 BLOCK_N 改为 16，**没有同步改 num_warps**：因此 BN16 在 `bp>2048` 下实际以 `num_warps=1` 运行。microbench（本轮前置实验）该 shape 对比约 **20.3 ms（warps1） vs 6.35 ms（warps2）**，与 E1 在 S1/S2/S4 的 TTFT 退化方向一致；E1 的 TPOT 反而更好（−3.9%~−39%），说明 decode 侧受益于 seqs64，而 prefill 侧被 warps1 拖慢。
- **下一步（不在本轮范围）**：给 prefill 增加 env 门控强制 `num_warps=2`（或在 `bp>2048` 分支内按 BLOCK_N=16 选 warps2），与当前 E0 做 A/B；这可能把 E1 的 S1/S4 收益真正释放出来。

### 6.2 E2 async 在 c8 的 TTFT 灾难

- 现象：S3（1K in/1K out，c8）TTFT 1.82 s → 15.69 s（+762%），output 171.8 → 136.1 tok/s（−20.8%），TPOT 基本不变（−2.5%）。说明不是 decode 变慢，而是请求排队/首 token 前处理被拉长。
- 可能原因（待验证，不在本轮结论内）：async scheduling 在混合 prefill+decode 步与 PLE/ngram_context 元数据、FULL_DECODE_ONLY 图捕获、以及该栈的调度器打散了“先 prefill 后 decode”的批组织，使 1K 请求的 prefill 被推迟；文档的 async 收益来自 c64/N128 的高并发 decode 主导场景，且是 0.24 栈。
- 结论：c8 场景拒绝 async；如需验证文档收益，应在 c64/N128 场景单独做 E2 的 S4（本轮未测）。

## 7. 最终服务身份（保留 E0 配置）

保存于 `analysis/cfg-align/final-identity.txt`，本次最终核验：

- health=200；max_model_len=65536；graph capture=7/7；KV cache=797,290 tokens（12.17x @65536）；ERROR=0
- pid/start_ticks = 930222 / 838115392
- argv：`/opt/conda/bin/python -m vllm.entrypoints.cli.main serve /public-flash/models/Qwen3.8-Flash-Next --served-model-name Qwen3.8-Flash-Next --tensor-parallel-size 8 --max-model-len 65536 --max-num-seqs 32 --max-num-batched-tokens 2048 --kv-cache-memory-bytes 10737418240 --limit-mm-per-prompt {"image":16,"video":0} --mamba-cache-mode align --compilation-config {"cudagraph_mode":"FULL_DECODE_ONLY","custom_ops":["all"]} --reasoning-parser qwen3 --no-enable-prefix-caching --port 18080`
- 启动脚本 sha256 = ec3ca1e6a9343750eb3395f91a02b5082809267c2b4eb900641d803df693d5de
- 服务日志 sha256 = afb302764c40680247d05a6380067dcf696d055a7056d4eafd40f3678e959790（`logs/server-cfg-e0.log`）
- 回退/复现方式：`bash ab/cfg-align/start_only.sh e0`（先停旧服务、清理 worker、按上述 argv 重启并等 health=200）；E1/E2 复现同理 `start_only.sh e1|e2`。

## 8. 未完成与限制

- E3（gpu-memory-utilization 0.92，去掉 --kv-cache-memory-bytes）与 E4（mamba-cache-mode none 显式）：时间预算不足，**未测**。参考文档的 SSM cache FP32 也未纳入。
- 参考文档 max-model-len 69632、capture sizes [1..64] 未做单变量实验（当前 65536，capture 由 planner 生成；E1/E2 seqs64 为 11 个 size）。
- 参考文档 0.24 栈的绝对值（1K 输出 1491.53 tok/s）不可直接对标本 0.32+MACA3.9 栈；本实验只对齐“配置终态”并测量其在本栈的端到端收益。
- S4 只到 c32/n32，未验证 c64/N128（文档 async 收益的关键场景），故 E2 的拒绝仅对 c8/c32 有效。

## 9. 原始产物

- `ab/cfg-e0/`（S1/S2/S3/S4 原生 JSON、warmup、verify.txt、numeric.json、numeric-final.json、STATUS）
- `ab/cfg-e1/`（S1/S2/S3 + S4 补测 2 轮）
- `ab/cfg-e2/`（S3 3 轮）
- `ab/cfg-summary.md`（自动汇总）、`ab/cfg-align/`（脚本与 sha256）、`logs/server-cfg-e{0,1,2}.log`

## 10. 远端产物路径

- 远端根目录：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123
- 本报告远端版本：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/cfg-align/cfg-align.md
- 最终服务身份：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/cfg-align/final-identity.txt

## 补充（定稿）：E1 的 S4 收尾轮与最终判定

| 配置 | 场景 | 有效轮 | output tok/s | TTFT mean | TPOT mean | 相对 E0 |
|---|---|---|---|---|---|---|
| E1 | S4 1024/1024 c32/n32 | 2 | 290.54 | 14 218.25 ms | 96.73 ms | **+3.5% / +6.2% / −3.9%** |

**判定：E1 未达 5% 门槛（S3 +4.1%、S4 +3.5%）且 S1/S2/S4 的 TTFT 变差 → 未保留；E2（async）明确退化 → 拒绝。
服务已回退 E0 配置。**

### 无效轮与失败（已作废并重测）
1. 首次 E0 全部无效：启动脚本漏 `--served-model-name`，bench 404（completed=0、duration≈8 ms）→ 重测后 3 轮有效。
2. 首次 E1 启动失败：旧服务 SIGKILL 后残留 `VLLM::Worker_TP` 占 46.5 GiB/卡，日志 `MXKW ioctl create queue block timeout`，
   health 600 s 未起；清理 worker 后重测成功（stop 流程已改为同时清理 worker）。
3. S4 由 c64/n128 降级为 c32/n32；E2 只测 S3；E3/E4 未测。

### 最终服务身份（核验后保留在 18080）
`--max-model-len 65536 --max-num-seqs 32 --max-num-batched-tokens 2048 --kv-cache-memory-bytes 10737418240
--mamba-cache-mode align --compilation-config {"cudagraph_mode":"FULL_DECODE_ONLY","custom_ops":["all"]}
--reasoning-parser qwen3 --no-enable-prefix-caching --port 18080`（op-001 BN16 默认；packed 未启用）；
pid/start_ticks `930222/838115392`、health=200、graph 7/7、KV 797 290 tokens（12.17×@65536）、显存 47 666 MiB/卡、ERROR=0；
启动脚本 sha256 `ec3ca1e6…`、服务日志 sha256 `afb30276…`。复现/回退：`bash ab/cfg-align/start_only.sh e0`。

### 结论（用于下一轮规划）
- 配置项在 c8/c32 档位**不足以**单独兑现文档收益；真正的瓶颈仍是 **prefill kernel 参数随 batch 档位变化**（MBT8192 → warps=1）
  与 **decode 的固定开销/通信**。
- 下一轮优先：① prefill 强制 `num_warps=2`（env 门控）+ MBT 8192 重测（关联实验，按 D3 记录）；
  ② 采样尾部融合（718 µs/step 固定成本）；③ MoE out alias + 去预清零；④ native paged attention 可行性探针。
