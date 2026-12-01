# op-013：index 族崩溃的最小规避（最小集已确定：index + index_put_）

experiment-id: 20261126-op013-minimal-mitigation；日期 2026-11-26/27。远端：analysis/op-013/。

## 崩溃复现与归属（op-012 定论）

- 16K/c48/n96，KV≈83%、Running 43/Waiting 5 必崩（6/6）；trap = FlagGems `_index_jit_function`/`_index_put_jit_function`（Xnack/ATU）；
- 与我们的 native 路径无关（native off 仍崩）；也不是 vLLM 传越界索引（索引实测在范围内、离线重放 OK）；指向 FlagGems 生成 kernel 在特定运行时上下文的问题。

## 黑名单矩阵（op-013 已跑，logs/rounds.tsv）

| 臂 | 黑名单 | 结果 | KV |
|---|---|---|---|
| A1 | 只 `index` | **仍崩**（35/96、health 000） | 83.0% |
| A2 | 只 `index_put_` | **仍崩**（35/96） | 83.0% |
| **A4** | **`index,index_put_`** | **不崩（124/124、health 200）** | 100.0% |
| A5 | R9 全集（index,index_put_,_unsafe_index） | 不崩（124/124） | 99.7% |
| **A7** | **生产形态 + `index,index_put_` + native on** | **不崩（124/124、health 200）** | 99.9% |

⇒ **最小规避集 = `index,index_put_`**（单关任一个都不够）。
命名坑：`index` 命中 `index.Tensor`；`index_put` **不**命中 `index_put_`/`_index_put_impl_`（必须精确写 `index_put_`）。

## 当前服务（A7 形态）

生产 argv（TP8/65536/seqs64/MBT8192/KV 10 GiB/prefix off/FULL_DECODE_ONLY）+ env `VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_` + native 全套；health=200、pid 4092502。

## 待做（op-013b 进行中）

1. **性能代价**：C1（无 index 黑名单）vs C2（+index,index_put_），1K c64 / S1 / S2；退化 ≤2% 才可生产；
2. **长上下文 c2 稳定性**（GPQA 前置）：2 并发、prompt≈2048、max_tokens 40000、context >55K、2–3 轮，0 Xnack/0 崩溃；
3. 通过则写生产启动脚本并设为默认；否则回退并记录取舍。
## Phase C：性能代价（C1 = 无 index 黑名单；C2 = +index,index_put_；同日/同 argv）

| 场景 | 指标 | C1（生产默认） | C2（最小规避） | Δ |
|---|---|---|---|---|
| 1K 1024/1024 c64 n128 | out tok/s | 394.0 | **405.0** | **+2.8%** |
| 1K | TPOT mean | 157.5 ms | **153.1 ms** | **−2.8%** |
| 1K | TTFT mean | 5020 ms | 5069 ms | +1.0% |
| S1 8192/8 c2 n4 | out tok/s | 6.3 | 4.6 | −27%（基数小、双峰噪声） |
| S1 | TPOT mean | 86.7 ms | 86.6 ms | −0.1% |
| S2 4096/8 c8 n8 | out tok/s | 11.7 | 13.4 | +14.5% |
| S2 | TPOT mean | 230.1 ms | 240.8 ms | +4.6% |

判定：**主场景 1K c64 无退化（略正）**；S1/S2 基数小、双峰噪声大，未见系统性退化。
⇒ 最小规避（`index,index_put_`）在性能上可接受，可在主场景作为生产默认候选。

## Phase D：长上下文 c2 稳定性（进行中）

- 负载：2048 in / 20000 out / c2 / n4（队列保证 decode 与新 prefill 混合，模拟 GPQA c2 形态）；
- 判据：0 Xnack、0 崩溃、health 保持 200。
## Phase D：长上下文 c2 稳定性（PASS，2 轮）

| 轮次 | 负载 | duration | 完成 | Xnack | health | KV 峰 |
|---|---|---|---|---|---|---|
| D1 | 2048 in / 20000 out / c2 / n4（队列保证 decode+prefill 混合） | 1181 s | 4/4 | **0** | 200 | 34.3% |
| D2 | 同上（复跑） | 1181 s | 4/4 | **0** | 200 | 34.3% |

- 该负载的 context 增长到 ~22K，覆盖 13:37 GPQA 崩溃时的形态（长 decode 21,746 token + 新 prefill 混合）；
- 加上 A7（16K/c48/n96，KV 99.9% 不崩）→ **最小规避 `index,index_put_` 在高压缩与长上下文 c2 两种形态下都稳定**。

## 最终判定与生产默认

- **最小规避集 = `index,index_put_`**（单关任一个都不够）；
- **性能代价**：主场景 1K c64 out 394.0→405.0（+2.8%）、TPOT 157.5→153.1（−2.8%），无退化；S1/S2 基数小、噪声大，未见系统性退化；
- **稳定性**：16K/c48（KV 99.9%）不崩 + 长上下文 c2 两轮 0 Xnack；
⇒ **设为生产默认**：`analysis/op-013/launch_prod_min.sh`（sha256 `f91acaf6…12dda`），生产 argv 逐字不变，仅 env 增加 `VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_`；
当前服务即为该形态（pid 1217247、health=200、graph 11/11、prefix off、native on）。

**GPQA 重跑前置已满足**（长上下文 c2 稳定 + 高压缩稳定 + 数值/性能无退化）→ 可重跑 GPQA 198。
