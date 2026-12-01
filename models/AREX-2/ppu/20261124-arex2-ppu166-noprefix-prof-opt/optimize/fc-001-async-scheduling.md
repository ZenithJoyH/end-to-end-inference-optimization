# fc-001：async scheduling（vLLM `--async-scheduling`）

- experiment-id：`fc-001-async-scheduling`
- 方向：framework（调度/主机开销）
- 状态：**failed（无净收益，不保留）**
- 日期：2026-11-24
- 场景：`d1k` / `d8k` / `p1024d1024c16` / `p8192d256c4` / `p32768d256c2`（非 prefix cache）

## 假设

decode 稳态实测每 step 约 37.6 ms（批 8），而纯权重流 roofline 约 28.3 ms（54.7 GB / 1.93 TB/s），
trace 中 GPU kernel 合计约 29.8 ms/step，差值疑似调度/主机侧串行气泡。`--async-scheduling` 允许 CPU
调度下一步与 GPU 执行上一步重叠，预期可缩短 TPOT。

## 实现与服务

- 单变量：唯一差异为启动参数 `--async-scheduling`，其余与 baseline argv 一致（含 `--no-enable-prefix-caching`、
  `FULL_AND_PIECEWISE`、`max-num-seqs 64`、`max-model-len 262144`）。
- 实例：容器 `arex-2-opt-20261124`，PPU5（`CUDA_VISIBLE_DEVICES=5`），端点 `127.0.0.1:18082`；
  日志实测 `async_scheduling: True`（non-default args）。
- 启动器：`00-control/start-model-async.sh`（SHA-256 `4b531e8b745cd9890d6d77c2f0a98952183521d1a595d79baee5887819606ea2`）。
- 协议：两侧使用同一 `00-control/ab-protocol.sh`（先按 cudagraph capture size 1/2/4/8/16/32/64 各 warm 一次，
  再按同一顺序测量；random 数据集、`--ignore-eos`、`random-prefix-len 0`）。

## 结果（同协议同轮次，单位 ms）

| scenario | 指标 | baseline (18080) | async-scheduling (18082) | Δ |
|---|---|---:|---:|---:|
| d1k（c1, 1024/128） | mean TPOT | 27.80 | 27.69 | -0.4% |
| d8k（c8, 1024/128） | mean TPOT | 37.62 | 37.69 | +0.2% |
| p1024d1024c16 | mean TPOT | 42.47 | 40.60 | -4.4% |
| p1024d1024c16 | mean TTFT | 8605.8 | 10844.8 | +26%（含逐 shape 编译首触发，噪声） |
| p8192d256c4 | mean TPOT | 55.69 | 55.76 | +0.1% |
| p8192d256c4 | mean TTFT | 13982.4 | 14527.9 | +3.9% |
| p32768d256c2 | mean TPOT | 65.80 | 65.90 | +0.2% |
| p32768d256c2 | mean TTFT | 33368.2 | 31414.4 | -5.9% |

> 注：早期两次非配对测量曾出现 p32768 TPOT 76.0 → 65.9 的差值，同协议重测后消失，说明该差值来自
> 逐 shape 编译/autotune 首触发与宿主共享负载的时间漂移，不是 async 的收益。TTFT 差异同样受逐 shape
> 编译支配（如 d8k baseline TTFT 64 s 为首次 128-output 形状编译），不能作为收益证据。

## 结论

- 稳态 TPOT 差异 ≤0.5%（除一个 -4.4% 的噪声点），TTFT 差异方向不一致；**无稳定净收益**。
- 归因：decode 已被 `FULL_AND_PIECEWISE` 的 cudagraph 覆盖，单步主机侧工作很小（trace 中真实 CPU 工作
  约 4-5 ms/step 且已被 GPU 28-30 ms 覆盖），async scheduling 没有可重叠的显著串行气泡。
- 决定：**reverted（不加入候选组合）**，服务已停止；baseline 服务不受影响。