# op-004 prefill indexer backend 选择

- 状态：rejected_no_win（未改产品代码）
- 分类：operator/replace
- 目标场景：p1024-d1024-c64-n64
- 目标阶段：prefill / mixed
- 依赖：profile-001 / op-002 安装态

## 优化方向与瓶颈依据

profile-001 中 prefill indexer logits（maca_tile mqa_logits）在 mixed 占 15.35%，p50 约 7.7 ms/call。当前 Plugin 的 sparse_indexer.py 已显式传 backend="maca_c"。检查 DeepGEMM 发现同一入口还支持 tilelang / triton backend，先做同 shape 的 offline backend 对比。

## 测试方法

在 mx-117 容器单卡（GPU6）上用 DeepGEMM 合成输入，shape 对齐 profile：

- q: [4096, 64, 128] FP8
- kv: [4525, 128] FP8
- kv_scales: [4525] FP32
- weights: [4096, 64] FP32
- cu_seq_len_k_start/end: [4096] INT32
- 输出 logits: [4096, 4525]

每个 backend 预热 5 次、计时 20 次取均值。证据在 analysis/idx_bench2.py、analysis/idx_bench2.out。

## 结果

| backend | latency µs | 相对 maca_c |
|---|---:|---:|
| maca_c（当前） | 6234.9 | 1.00 |
| tilelang | 7296.2 | 1.17 |
| triton | 8615.3 | 1.38 |

tilelang 和 triton 都更慢；tilelang 输出 sum 为 -Inf（合成输入的 clean_logits=False 结果，未进一步采信）。当前 maca_c 已是三者最快。

## 决定、风险与回退

- 决定：rejected_no_win，不改 sparse_indexer.py 的 backend。
- 没有产品改动，无需回退。
- 下一步若要继续 indexer 方向，需要更底层地调 MACA C++ tile/schedule，或改 topk 融合；本轮不扩大尝试。

## 外部证据

/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-noprefix-opt-20261120-01/analysis/
