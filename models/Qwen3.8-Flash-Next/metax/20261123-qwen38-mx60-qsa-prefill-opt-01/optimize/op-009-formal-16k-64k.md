# op-009：formal 收官测量（16K + 64K reduced）与 c48 越界崩溃记录

experiment-id: 20261126-op009-formal-16k64k；日期 2026-11-26。远端：analysis/op-009/。

## 1. 16K 场景（16384 in / 1024 out，c32/n64，r1+r2 中位）

| 指标 | 值 |
|---|---|
| out tok/s | **200.81**（逐轮 206.73 / 194.88；warmup 184.19 含 JIT） |
| total tok/s | 3413.69 |
| TTFT mean/med/p99 | **19 427.0 / 8 098.8 / 60 215.2 ms** |
| TPOT mean/med/p99 | **139.85 / 150.57 / 153.83 ms** |
| E2EL mean | 162.5 s |
| 完成/失败 | 64/64、0/0；preempt 0、ERROR 0 |
| 显存峰值 | 51 972 MiB/卡（79.3%）；c32 实测 KV 峰值 76.3% |

- **16K 安全并发上限 = c32**（KV 需求 557 056 = 69.9%）；文档 c64 在物理上不可能（输入即 131.5% KV）→ 记为 **c32/n64 reduced-measurement**。

## 2. c48/n96 越界探针 → 崩溃（重要，需另立项定位）

- KV 需求 835 584 = 容量的 **104.8%**；跑到 KV 84.0%（run=37/wait=11）时 10:07:02 NCCL watchdog 报 **CUDA illegal memory access**，
  10:07:03 VllmWorker-6 死亡 → EngineCore fatal → API server 退出；35/96 完成、61 failed、health=000。
- **不是显存 OOM**（日志 out-of-memory 文本 0 行；rounds.tsv 的 dOOM=19 为 RuntimeError 级联）。
- 处置：按生产默认逐字相同 env/argv 恢复，pid 3052305、health=200、graph 11/11、KV 797 290、ERROR=0；恢复后 1K 验证 8/8 通过。
- **建议单开 op 复现定位**：native paged-prefill/compact-KV 在高 block 压力/KV 驱逐边界下是否有越界（当前证据只有 NCCL/CUDA 链）。

## 3. 64K reduced 复核（64512/1024，c8/n8）

- **out 69.07 tok/s、TTFT mean 34.89 s、TPOT mean 81.82 ms**，8/8 完成、0 失败、KV 65.8%；
- 对 op-005 的 61.31 / 35.8 s / 95.7 ms：out +12.7%、TTFT −2.5%、TPOT −14.5% → 同量级，复核通过（轮间方差 ±10%）。

## 4. 四场景汇总（formal 口径；16K/64K 为 reduced，已注明）

| 场景 | 并发/请求 | out tok/s | TPOT mean (ms) | TTFT mean (ms) | 备注 |
|---|---|---|---|---|---|
| 1K 1024/1024 | c64/n128 | 394.65 | 156.9 | 5406 | op-005 |
| 4K 4096/1024 | c64/n128 | 333.36 | 181.3 | 10 434 | op-005 |
| 16K 16384/1024 | **c32/n64** | 200.81 | 139.85 | 19 427 | 本轮；KV 限制降并发 |
| 64K 64512/1024 | **c8/n8** | 69.07 | 81.82 | 34 894 | 本轮复核；KV 限制降并发 |

文档参照（vLLM 0.24 栈，不可直接比）：1K 1491.53 / 4K 1144.36 / 16K 579.09 / 64K 153.18 out tok/s。

## 5. 状态

服务已恢复生产默认（pid 3052305、health=200、graph 11/11、prefix off、native on）；未改源码/配置、未动其他容器。
