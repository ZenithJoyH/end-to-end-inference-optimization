# op-101 sparse MLA prefill H32/H64 tile 变体 microbench

- 状态：rejected_no_win（现有实现无可用 H32 预填充路径）
- 分类：operator/improve
- 场景：4K1K C64，prefill rows=4096，topk=2048，D=576，DV=512
- Host：mx-119 / xing4.1-preview

## 背景

4K1K trace 中 sparse_attn_global_fwd 占 16.8%（12.37 s），p50 8.33 ms/call。当前 prefill 使用 MetaX SDK BF16 sparse prefill，物理 H64（TP4 每 rank 32 个有效 head，另外 32 个 zero pad），kernel template 为 Flash_fwd_kernel_traits<576,64,16,8,...>。HQ32 Triton 路径目前只用于 uniform decode。

## microbench 方案

同进程单卡、BF16、rows=4096、keys=4525、topk=2048：

- A 基线：SDK `flash_mla.flash_mla_sparse_fwd`，q [4096,64,576]，out [4096,64,512]，当前生产路径
- B H32：SDK 同入口，q [4096,32,576]，out [4096,32,512]，验证 SDK 是否支持物理 H32 并测收益
- C FGV HQ32：`flaggems_vllm.flash_mla_sparse_fwd`，q [4096,32,576]，supplied out/max/lse，现有 HQ32 Triton 实现
- 正确性：B/C 与 A 的前 32 个 head 输出对比，max_abs/mean_abs
- 计时：3 次 warmup + 10 次 CUDA event，单次调用 µs

## 结果

| 候选 | 延迟 | 相对 A | 备注 |
|---|---:|---:|---|
| A SDK H64（当前） | **11,367.8 µs** | 1.00 | 正常输出 |
| B SDK H32 | 失败 | — | `ValueError: cudaGetLastError() check failed!`，SDK 只接受物理 H64 |
| C FGV HQ32 Triton | 216,971.2 µs | **19.1×** | 输出正确，但过慢，不可用于 prefill |

正确性对比 B 无法执行；C 输出 shape [4096,32,512] 正常，但性能差两个数量级。

## 结论

- 现有可用的 H32 预填充路径不存在：SDK 直接拒绝 H32；FGV HQ32 Triton 在 4096 rows 上约 217 ms，是 SDK H64 的 19 倍。
- 因此 op-101 的“直接换 H32/H64 tile 变体”**没有可保留的实现**；继续做只可能是新写一个 H32 Triton 预填充 kernel，目标必须 < 11 ms，投入大且当前无证据能达成。
- 保留当前 SDK H64。下一步应把资源放到 indexer（29.4%）和 EP 通信/MoE（约 21%），而不是 sparse MLA padding。
- 如果仍要探索 sparse MLA，可先做两个低成本方向：
  1. 检查 `indices_all_valid_per_q` 能否在 prefill 合法置 true，减少无效索引处理；
  2. 把 H64 的 32 个 zero-pad head 的 workspace zero/copy 开销单独计量（当前 mixed 中 copy/zero 约 1.6 s），但 compute padding 无法消掉。

## 外部证据

/public-flash/jinghao/xing4.1-preview/09-profiling-mx119/xing41-mx119-tp4-dp2-4k1k-prof-20261123-01/analysis/

- mb_sparse_prefill.py、mb_sparse_prefill.out
- trace 与 dp0.txt（profile-001）