# op-105 host copy/quant blacklist 扩展

- 状态：candidate_retained_pending_repeat（A/B/A 中 candidate 稳定领先，待重复确认）
- 分类：framework/op-selection
- 场景：4K1K，C64，N128，TP4×DP2×EP8，no-prefix-cache
- Host：mx-119 / xing4.1-preview

## 改动

只改环境变量，不动代码：

- baseline：`VLLM_FL_FLAGOS_BLACKLIST=masked_fill,masked_fill_,linear,mm,bmm,mm_out,bmm_out,add,clamp,abs,neg`
- candidate：baseline + `round,true_divide,stack,to_copy`

含义：把这四个 op 从 FlagGems 切到 native，观察 host copy/quant 链（trace 中合计约 7 s / 73.8 s）是否改善。

## A/B/A（C128 / D1024，runs=3 / warmup=2）

| 角色 | throughput tok/s | TTFT ms | TPOT ms | ITL ms | failed |
|---|---:|---:|---:|---:|---:|
| baseline | 437.41 | 15,824.5 | 126.78 | 67.95 | 0 |
| candidate | **445.63** | **13,477.7** | 127.36 | 68.08 | 0 |
| revert | 438.55 | 16,822.2 | 130.58 | 68.27 | 0 |

baseline 与 revert 很接近（437.41 vs 438.55，差 0.26%），说明该时段环境稳定。candidate 相对两者均值（437.98）：

- throughput **+1.75%**
- TTFT 16,323 → 13,478 ms，**-17.4%**
- TPOT 128.68 → 127.36 ms，-1.0%
- ITL 68.11 → 68.08 ms，基本不变

TTFT 改善明显大于 throughput 改善，符合“prefill 阶段 copy/quant 链变快、decode 不变”的预期。

## 判断与风险

- candidate 的 +1.75% 超出 baseline/revert 的 0.26% 间距，且 TTFT -17% 方向一致，**暂保留为候选**。
- 尚未做第二次 candidate 重复，也未拆分四个 op 的贡献；在正式默认启用前需要：
  1. 再跑一次 candidate 确认 +1.75% / TTFT 可重复；
  2. 二分 blacklist（round / true_divide / stack / to_copy）找出真正贡献项，避免把无收益项固化。
- 风险：native round/div 的数值路径与 FlagGems 不同，需确认 top-k/quant 结果无偏移（本场景 0 failed，但未做精度回归）。

## 证据

/public-flash/jinghao/xing4.1-preview/09-profiling-mx119/xing41-mx119-tp4-dp2-4k1k-prof-20261123-01/

- `service-105-baseline.log`、`bench-105-baseline.out`、`profile-results-105-baseline/`
- `service-105-candidate.log`、`bench-105-candidate.out`、`profile-results-105-candidate/`
- `service-105-revert.log`、`bench-105-revert.out`、`profile-results-105-revert/`