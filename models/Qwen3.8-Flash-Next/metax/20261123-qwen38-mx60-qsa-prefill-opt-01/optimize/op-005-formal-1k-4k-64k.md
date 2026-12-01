# op-005：formal 口径 1K/4K + 64K 稳定性探针 — 完成

experiment-id: 20261125-op005-formal-1k4k64k；归属 measurement / formal 前置（无代码改动、无服务配置改动）；
日期 2026-11-25；Host mx-60；容器 `qwen3.8-flash-opt-20261123`；服务 18080；
远端完整记录 `/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-005/`。

## 0. 结论

- **1K（1024/1024，c64，n128；正式 r1/r2 中位）**：output **394.65 tok/s**、total 789.30 tok/s、
  TTFT mean/median/p99 **5405.9 / 4505.6 / 10942.5 ms**、TPOT mean/median/p99 156.87 / 157.40 / 159.53 ms；
  2/2 轮 128/128 completed、0 failed。
- **4K（4096/1024，c64，n128；正式 r1/r2 中位）**：output **333.36 tok/s**、total 1666.79 tok/s、
  TTFT mean/median/p99 **10434.2 / 4306.7 / 31079.5 ms**、TPOT mean/median/p99 181.33 / 186.17 / 189.39 ms；
  2/2 轮 128/128 completed、0 failed。
- **64K 稳定性：B1/B2 完全通过；B3 通过但为 reduced-measurement**——65536 输入在 max-model-len=65536 下
  无输出预算（服务端把 max_tokens 夹到 0，8/8 请求 400），按 64512 in + 1024 out = 65536 上下文实测 c8 稳定：
  output 61.31 tok/s、TTFT 35.8 s，0 失败 / 0 Preemption / 0 OOM / 0 ERROR。服务最终 health=200、graph 11/11、
  pid 2515998，测量期间**未重启服务**。

## 1. 口径（与参考文档对齐的部分）

| 项 | 取值 |
|---|---|
| 输入长度 | 1024 / 4096（本轮）；16384、65536 见 §6 |
| 输出长度 | 固定 1024（B1/B2 探针为 64） |
| 客户端并发 / 总请求 | 64 / 128 |
| 采样 | temperature 1.0、top_p 0.95、top_k 20、ignore_eos=True、seed=1234 |
| 轮次 | 每场景 warmup 1 轮 + 正式 2 轮（文档口径正式 1 轮，本轮加测 1 轮作稳定性） |
| 数据集 | `--dataset-name random`（vLLM 内置随机 token 数据集） |
| 工具 | `vllm bench serve --backend openai --endpoint /v1/completions`（容器内 vLLM，端口 18080） |
| 统计 | 只统计 completed==num_prompts 且 failed==0 的轮次；正式值取 r1/r2 中位数，warmup 单列不计入 |

参考文档（vLLM **0.24.0** + MACA 3.8.1.3 栈）的 1K/4K 数值只作**量级参照**：本栈是 vLLM 0.29 op-version +
MACA 3.9.0.31 + QSA native paged prefill 路径，模型执行路径/配置与文档不同，**两栈不可直接对比**。

## 2. Phase 0：窗口与身份（测量前）

- host：`bm-jdyun-wx-zone1-d-mc550-64g-2-60`，uptime 98 d 18:44，空闲 load ≈ 8.1，vmstat 95–97% idle。
- 设备：8×MetaX C550；空闲显存 48,899/65,536 MiB/卡；`mx-smi` 进程表**只有本服务的 8 个 `VLLM::Worker_TP`**；
  其余 6 个容器均 Up 但无 GPU 进程、无显存占用（无外部干扰）。
- 服务身份：容器内 pid **2515998**（host pid 2727767，同进程；服务由前序 op-004f 于 15:42 启动）、health=200、
  graph capture **11/11**、KV cache **797,290 tokens / 65536 上下文最大并发 12.17x**、preemption=0 / ERROR=0 / OOM=0。
- argv：`--served-model-name Qwen3.8-Flash-Next --tensor-parallel-size 8 --max-model-len 65536
  --max-num-seqs 64 --max-num-batched-tokens 8192 --kv-cache-memory-bytes 10737418240 --mamba-cache-mode align
  --compilation-config {"cudagraph_mode":"FULL_DECODE_ONLY","custom_ops":["all"]} --reasoning-parser qwen3
  --no-enable-prefix-caching --port 18080`。
- env（生产默认，CHECK/TIMING=0，与本轮测量前一致）：
  `VLLM_FL_QSA_PREFILL_NATIVE=1`、`NATIVE_FUSED_PREP=1`、`NATIVE_MIN_ROWS=1280`、`NATIVE_COMPACT_KV=1`、
  `NATIVE_COMPACT_CAP=4096`、`NATIVE_BITMAP=bt`、`NATIVE_SPARSE_COPY=1`、`NATIVE_COPY_FUSED=1`、
  `NATIVE_FUSE_GATE=1`、`NATIVE_CHECK=0`、`NATIVE_TIMING=0`、`NATIVE_WARMUP=1`。
- **冷启动 JIT 证据**：服务空闲后首个真实请求触发 Triton JIT 编译（日志大量
  `Triton kernel JIT compilation during inference ... latency spike`），单请求 256/8 TTFT 达 14.4 s；
  预热轮后同 shape TTFT 4.7 s。→ 每个场景的 warmup 轮是必要的，正式轮已排除该污染
  （1K w0 output 348.3 vs r1/r2 395.3/394.0）。

## 3. Phase A：1K / 4K（c64、n128）

### 3.1 逐轮原始数据

**1K（1024 in / 1024 out）**

| 轮 | dur s | completed/failed | out tok/s | total tok/s | TTFT mean ms | TTFT med ms | TTFT p99 ms | TPOT mean ms | TPOT med ms | TPOT p99 ms | E2EL mean ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| w0（不计） | 376.32 | 128/0 | 348.30 | 696.59 | 9440.8 | 7555.5 | 27769.1 | 174.53 | 172.41 | 188.81 | 187980.1 |
| r1 | 331.60 | 128/0 | 395.27 | 790.53 | 5204.4 | 4637.7 | 10462.7 | 156.81 | 156.91 | 160.38 | 165622.2 |
| r2 | 332.64 | 128/0 | 394.04 | 788.08 | 5607.3 | 4373.5 | 11422.3 | 156.92 | 157.90 | 158.68 | 166136.2 |

**4K（4096 in / 1024 out）**

| 轮 | dur s | completed/failed | out tok/s | total tok/s | TTFT mean ms | TTFT med ms | TTFT p99 ms | TPOT mean ms | TPOT med ms | TPOT p99 ms | E2EL mean ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| w0（不计） | 455.54 | 128/0 | 287.73 | 1438.63 | 18077.8 | 7167.1 | 74607.3 | 204.34 | 196.46 | 239.55 | 227121.5 |
| r1 | 393.04 | 128/0 | 333.49 | 1667.43 | 10339.7 | 3791.7 | 30933.9 | 181.35 | 186.82 | 188.67 | 195860.9 |
| r2 | 393.34 | 128/0 | 333.23 | 1666.15 | 10528.8 | 4821.6 | 31225.2 | 181.32 | 185.52 | 190.12 | 196016.8 |

### 3.2 正式汇总（r1/r2 中位）与文档参照并列

| 场景 | 指标 | 本栈（measured median） | 文档参照（vLLM 0.24 栈） | 本栈/文档 |
|---|---|---|---|---|
| 1K 1024/1024 c64 n128 | output tok/s | **394.65** | 1491.53 | 26.5% |
| 1K | total tok/s | 789.30 | — | — |
| 1K | TTFT mean / med / p99 (ms) | **5405.9 / 4505.6 / 10942.5** | 2000 / — / — | 270% |
| 1K | TPOT mean / med / p99 (ms) | 156.87 / 157.40 / 159.53 | — | — |
| 4K 4096/1024 c64 n128 | output tok/s | **333.36** | 1144.36 | 29.1% |
| 4K | total tok/s | 1666.79 | — | — |
| 4K | TTFT mean / med / p99 (ms) | **10434.2 / 4306.7 / 31079.5** | 5450 / — / — | 191% |
| 4K | TPOT mean / med / p99 (ms) | 181.33 / 186.17 / 189.39 | — | — |

> **对照说明（必须保留）**：文档值来自 vLLM 0.24.0 + MACA 3.8.1.3 栈，本栈是 vLLM 0.29 op-version +
> MACA 3.9.0.31 + QSA native paged prefill/compact-KV 路径，且文档的模型实现、attention 与调度细节不同。
> 上表比值只表示“相对本栈历史与文档的量级位置”，**不能当作同条件加速比或回归判据**。
> 同一批数据在栈内可直接比较：4K 的 total 吞吐是 1K 的 2.11×（prefill token 占比高），
> 但 output 吞吐低 15.5%，TTFT 高 1.93×——4K 场景 prefill 与 decode 干扰明显。

### 3.3 与前序 S3/S4（小并发）的关系

| 场景 | 并发/请求 | output tok/s | TPOT mean ms | 来源 |
|---|---|---|---|---|
| S3 1024/1024 | c8 / n8 | 166.05 | 43.39 | op-004e 稳定复测 |
| S4 1024/1024 | c32 / n32 | 313.91 | 96.99 | op-004e 稳定复测 |
| 本轮 1K | c64 / n128 | **394.65** | **156.87** | 本轮 r1/r2 中位 |

- 并发 8→32：output 吞吐 +89.0%，TPOT ×2.24；32→64：output +25.7%，TPOT ×1.62。
- 说明 1K/decode-bound 场景在本栈上 **c64 仍有吞吐收益，但已显著饱和**：并发翻倍只换来 1/4 吞吐，
  单请求 TPOT 从 97 ms 恶化到 157 ms。若 formal 的目标是低延迟，c32 更均衡；若只看吞吐，c64 是当前最优已测点。
- 4K 的 output 吞吐（333.4）高于 S4 c32 的 1K 值，但低于 1K c64，符合“prefill 占预算、decode 被挤”的预期。

## 4. Phase B：64K 稳定性探针（逐级加码）

每个 B 步骤前后都抓 `mx-smi` 快照，并统计服务日志 Preemption / ERROR / OOM 增量。

### 4.1 B0/B1：单请求 ~60K

| 项 | 结果 |
|---|---|
| bench 轮（60000 in / 64 out，c1 n1） | completed 1/1、failed 0；dur 21.3 s（含冷 JIT）；TTFT 19719 ms、TPOT 25.1 ms |
| 暖机后裸探针（60000 token-id prompt / max_tokens=64） | HTTP **200**；latency 10.74 s；finish_reason=**length**；输出 64 tokens / 247 chars；printable=1.0、非空、可读 |
| Preemption / OOM / ERROR 增量 | 0 / 0 / 0 |
| 显存峰值 | 53,987/65,536 MiB |

判定：**通过**。60K 输入单请求可服务，输出合理（finish_reason=length 与 ignore_eos+max_tokens=64 一致）。

### 4.2 B2：8×32K 并发（≈256K KV tokens）

| 项 | 结果 |
|---|---|
| 32000 in / 64 out，c8 n8 | completed **8/8**、failed 0；dur 51.1 s；TTFT mean 24744.8 ms（p99 47606）；TPOT mean 410.8 ms |
| Preemption / OOM / ERROR 增量 | 0 / 0 / 0 |
| 显存峰值 | 54,661/65,536 MiB（83.4%） |

判定：**通过**。8×32K 的 KV 需求 ≈256K < 797K，调度无抢占；TTFT/TPOT 的高值是 c8 下 prefill 与 decode
共享带宽的预期表现（此探针只验证稳定性，不作吞吐结论）。

### 4.3 B3：64K 场景缩减版（reduced-measurement）

**先按任务原样尝试 65536 in + 1024 out（c8 n8）——失败，原因明确且是配置性上限**：

- 裸探针：HTTP **400**，`max_tokens must be at least 1, got 0`，0.02 s 返回
  （服务把 max_tokens 夹到 `max_model_len - prompt_len = 65536-65536 = 0`）。
- bench 轮：**0 successful / 8 failed（400 Bad Request），dur 1.62 s**，写入 `ab/64k/b3-64k-exact-c8`（INVALID 保留）。
- 结论：在 `--max-model-len 65536` 下，“65536 输入 + 1024 输出”逻辑上不存在可行解，
  **不是 KV 并发不足**；文档口径的 64K 场景在当前 max-model-len 下必须降级输入长度。

**降级配置（实际执行）**：`64512 in + 1024 out = 65536 上下文`，c8 n8（8×66560 ≈ 524K KV tokens = 65.8% of 797,290）。
warmup 1 + 正式 2 轮（任务允许正式 1 轮；单轮 <170 s，故加测 1 轮）。

| 轮 | dur s | completed/failed | out tok/s | total tok/s | TTFT mean ms | TTFT med ms | TTFT p99 ms | TPOT mean ms | TPOT med ms | TPOT p99 ms | E2EL mean ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| w0（不计） | 119.62 | 8/0 | 68.48 | 4382.84 | 37642.8 | 36183.0 | 71639.9 | 79.23 | 80.73 | 103.75 | 118698.2 |
| r1 | 135.64 | 8/0 | 60.40 | 3865.30 | 37088.9 | 36947.7 | 61487.5 | 96.32 | 96.46 | 120.03 | 135628.7 |
| r2 | 131.65 | 8/0 | 62.23 | 3982.42 | 34432.5 | 34305.5 | 58853.4 | 95.02 | 95.14 | 118.79 | 131637.4 |

正式 median（r1/r2）：**output 61.31 tok/s**、total 3923.86 tok/s、TTFT mean/med/p99
**35760.7 / 35626.6 / 60170.5 ms**、TPOT mean/med/p99 95.67 / 95.80 / 119.41 ms。

- Preemption / OOM / ERROR 增量：每轮 0 / 0 / 0；KV 上限 797,290 tokens，8×66,560=532,480（66.8% 预留）。
- 显存峰值 54,663/65,536 MiB（83.4%，空闲 48,899）；功率峰值约 279 W/450 W。
- 调度观察：prefill 期间日志出现 `Running 4, Waiting 4` 与 prompt throughput ≈12.9k tok/s，
  这是 MBT=8192 的分块 prefill 排队，**不是 preemption**（无任何 Preemption 行）。
- **65536 输入下的最大并发**：日志给定 KV 上限 12.17×（797,290/65,536）；含 1024 输出时
  797,290/(65,536+1,024)=**11.98→11**。本轮实测并验证的是 **c8**；c9–c11 未实测，
  按 KV 容量可行但 prefill 排队会进一步拉长 TTFT，formal 建议沿用 **c8**。

判定：**通过（reduced-measurement）**。0 失败、无抢占/OOM，服务保持健康；
降级原因仅“65536+1024 超出 max-model-len”，非容量/稳定性失败。

## 5. 稳定性与服务最终状态

- 全部 13 个 bench 轮：health 前后均 200；失败轮仅 `b3-64k-exact-c8`（故意的超长配置尝试，
  8×400 已计入日志 `Bad Request` 共 9 次 = 1 次探针 + 8 次 bench）。
- 服务日志累计：**Preemption=0、ERROR=0、OOM=0**（全部阶段）。
- 服务**未重启**（0 次），最终：容器内 pid 2515998、health=200、graph 11/11、KV 797,290 tokens / 12.17x、
  CHECK=0 / TIMING=0、env 与 Phase 0 完全一致。
- 归档后服务继续以生产默认配置运行。

## 6. 限制与未做项

1. **16K 场景未测**（不在本任务范围；本轮输入只有 1K/4K/64K）。
2. 文档口径 64K@c64 在本栈**不可执行**：KV 上限 12.17×，且 65536+1024 > max-model-len；
   本轮以 64512+1024、c8 做 reduced-measurement，并保留 65536 的失败原始证据。
3. 采样为 temperature 1.0/top_p 0.95/top_k 20/ignore_eos，输出长度固定 1024，不代表真实业务分布。
4. 未做 profiler 与精度/数值回归（本轮只测量；数值门禁见 op-004f）。
5. `analysis/op-005/` 下的 as-run `phaseB.sh` 中探针行误用了相对路径，实际探针以容器内绝对路径重跑
   （结果 `ab/64k/probe-*.json`）；归档脚本已修正该路径。

## 7. 归档清单（远端 `analysis/op-005/`）

| 路径 | 内容 |
|---|---|
| `formal-1k-4k-64k.md` | 本文件 |
| `ab/1k/{1k-w0,1k-r1,1k-r2}.json` | 1K 原生 bench JSON |
| `ab/4k/{4k-w0,4k-r1,4k-r2}.json` | 4K 原生 bench JSON |
| `ab/64k/{b1-60k-single,b2-32k-c8,b3-64k-c8-w0,b3-64k-c8-r1,b3-64k-c8-r2,b3-64k-exact-c8}.json` | 64K 探针原生 JSON |
| `ab/64k/probe-*.json` | 单请求裸探针证据（60000 通过 / 65536 拒绝） |
| `ab/smoke/` | 脚本联调 smoke（非正式） |
| `commands/` | bench_round.sh、phaseA.sh、phaseB.sh、probe_client.py、summ_round.py、report.py、final_state.sh |
| `rounds.tsv` / `rounds-detail.jsonl` / `summary.tsv` / `report.txt` | 逐轮汇总（含耗时、health、日志增量） |
| `logs/` | 每个 bench 轮的原生 bench 日志、phaseA/B driver 日志 |
| `smi/` | 每轮前后 + 最终 mx-smi 快照 |
| `phase0-window.txt` / `phase0-identity.txt` / `final-state.txt` | 窗口、身份、最终状态 |
| `sha256.txt` | 上述文件校验和 |

> 注：本栈为 vLLM 0.29-op / MACA 3.9.0.31，参考文档为 vLLM 0.24 / MACA 3.8.1.3；文档数值只作量级参照。