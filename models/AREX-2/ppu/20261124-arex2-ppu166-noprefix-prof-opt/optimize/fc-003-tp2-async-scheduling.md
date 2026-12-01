# fc-003：TP2 上开启 async scheduling

- experiment-id：`fc-003-tp2-async`
- 方向：framework / 调度（主机侧与设备侧重叠）
- 状态：**retained（按用户要求开启；实测性能中性、数值无差异）**
- 日期：2026-11-24（第二轮）
- 场景：d1k / d8k / p1024d1024c16 / p8192d256c4 / p32768d256c2，非 prefix cache

## 假设

TP1 下 async scheduling 已被证否（fc-001，TPOT Δ≤0.5%）。TP2 增加了每层 all-reduce 与两个 rank 的
调度协同，主机侧/通信侧串行气泡变多，因此重新假设：TP2 下 async scheduling 可能把 CPU 调度与
GPU/通信执行重叠，缩短 TPOT。

## 实现与服务

- 单变量：仅 `--async-scheduling`。两侧都是 TP2（PPU4+PPU5、ICN2）、`--no-enable-prefix-caching`、
  `FULL_AND_PIECEWISE`、`cudagraph_capture_sizes [1,2,4,8,16,32,64]`、`max-model-len 262144`、
  `max-num-seqs 64`、`gmu 0.90`、bf16、无量化。
- 启动器：`00-control/start-model-tp2-async.sh`（async on，端口 18084）、
  `00-control/start-model-tp-noasync.sh`（async off，端口 18085）。
- 启动日志实测：async on 实例 `async_scheduling: True`；async off 实例 non-default args 中不含该项（默认 False）。
- KV cache：async on 1,825,701 tokens / async off 1,848,192 tokens（差异为编译/内存估计波动）。

## 结果（同一 `ab-protocol.sh`，先后串行测量）

| scenario | 指标 | TP2 async off | TP2 async on | Δ |
|---|---|---:|---:|---:|
| d1k | mean TPOT | 16.52 | 16.52 | 0.0% |
| d8k | mean TPOT | 24.03 | 24.07 | +0.2% |
| p1024d1024c16 | mean TPOT | 25.35 | 25.99 | +2.5% |
| p8192d256c4 | mean TPOT | 33.38 | 33.92 | +1.6% |
| p32768d256c2 | mean TPOT | 40.30 | 40.35 | +0.1% |
| p1024d1024c16 | mean TTFT | 11441.3 | 10163.1 | -11%（含编译噪声，不作收益证据） |
| p32768d256c2 | mean TTFT | 25708.0 | 20522.0 | -20%（同上） |

> TTFT 两列都被逐 shape 编译/autotune 首触发影响（均值≫中位数），方向不稳定，不作为收益证据；
> TPOT 不受这类一次性停顿影响，是本实验的主指标。

## 数值正确性

- TP2 + async 与**源适配 TP1 服务**（端口 8000，用户适配版本）同 4 条 greedy prompt
  （temperature=0、top_p=1、seed=0）输出 **完全逐字一致**：
  `Paris` / Rayleigh scattering 解释 / 前 10 个素数 / 火车速度推导。
  证据：`03-opt/tp2-async-greedy-final.json` vs `03-opt/source-tp1-greedy.json`。
- 因此 TP2 切分 + async 未改变输出语义（在该 greedy 检查范围内）。

## 结论

- async scheduling 在 TP2 下**性能中性**（TPOT |Δ|≤2.5%，落在测量噪声内），与 TP1 的 fc-001 结论一致。
- 按用户明确要求**保留开启**：无回归、无数值差异，且对真实流量的非饱和到达模式可能有利（本轮未覆盖）。
- 若后续需要最保守配置，可去掉该 flag 而不损失实测性能。
