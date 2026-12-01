# op-104 prefill chunk 6144（max-num-batched-tokens）

- 状态：rejected_no_win（6144 稳定但更慢）
- 分类：framework
- 场景：4K1K，C64，N128，TP4×DP2×EP8，no-prefix-cache
- Host：mx-119 / xing4.1-preview

## 动机

profile-001 中 64 个 4096-token prefill chunk 产生 2672 次 AllGather、1344 次 ReduceScatter；把 chunk 提到 6144/8192 可减少 prefill iteration 数与通信调用数。

## 探针（C8 / N8 / P4096 / D64）

- 服务以 `--max-num-batched-tokens 6144` 正常启动，8/8 成功，0 failed
- warmup 12.37 tok/s、measured 19.33 tok/s，未出现 EngineDead
- 说明 6144 本身不会触发 op-003 里 8192 的崩溃

## 4K1K A/B（C128 / D1024，runs=3 / warmup=2）

| 角色 | MBT | throughput tok/s | TTFT ms | TPOT ms | ITL ms | failed |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 4096 | **427.97** | **17,279.5** | **128.39** | **67.93** | 0 |
| candidate | 6144 | 399.64 | 19,560.0 | 139.07 | 77.08 | 0 |

变化：throughput **-6.6%**，TTFT **+13.2%**，TPOT **+8.3%**，ITL **+13.5%**。

## 结论

- 6144 稳定、无失败，但**全面更慢**；减少 chunk 数带来的通信/launch 收益没有抵消更大 chunk 带来的 attention/MoE/调度损失。
- 8192 不再尝试：6144 已呈负收益，8192 风险更高（op-003 曾在 8192 出现 EngineDead）。
- 该方向关闭；通信调用数不是 4K1K 的关键路径矛盾。

## 证据

/public-flash/jinghao/xing4.1-preview/09-profiling-mx119/xing41-mx119-tp4-dp2-4k1k-prof-20261123-01/

- 探针：`probe6144.out`、`bench-probe-6144.out`、`profile-results-probe-6144/`
- baseline：`profile-results-104-baseline/`、`bench-104-baseline.out`
- candidate：`profile-results-104-candidate/`、`bench-104-candidate.out`