# opt-002：FlagGems 只接管 GEMM（结构型算子黑名单）8 页 C=4 端到端 A/B —— 否决

状态：**已否决（rejected）**。日期：2026-11-24。
决策：不采纳；继续使用 [opt-001](20261124-opt-001-flaggems-scope.md) 的 whitelist 组合。

## 1. 要验证什么

[profiling-03](20261124-profiling-03-host-breakdown.md) 发现优化后单步 host 里最大单项是 lm_head 的
`aten::linear`（0.573 ms/step，而 baseline 走 FlagGems GEMM 时约 0.083 ms/step）。
于是提出假设：**让 FlagGems 继续接管 GEMM（含 lm_head），只把结构型小算子拉回原生**
（`VLLM_FL_FLAGOS_BLACKLIST`）。预期回收约 0.4 ms/step（≈12% step time）。

## 2. 三臂设置（同卡、同容器、同 workload）

- 卡：PPU-166 物理卡 12（空闲），端口 8397，容器 `MinerU-opt-20261124`
- engine：graph FULL、`--no-enable-prefix-caching`、max-model-len 8192、gpu-mem 0.55（与适配一致）
- workload：真实文档表格页 8 页、page 并发 4、MinerU 两步抽取（mineru_vl_utils 2.0.9 http-client）
- 每次运行前 1 页 warmup 不计；每臂 5 次重复；记录 pages/min、每页延迟、输出 markdown sha256
- 臂定义：
  - **baseline**：适配原样（FlagGems 全量 ATen 替换）
  - **gemm-keep**：`VLLM_FL_FLAGOS_BLACKLIST="index,copy_,to_copy,fill_,zeros,arange,new_ones,ones,zeros_like,cat,stack,unbind,expand,unsqueeze,transpose,flatten,clone,lift_fresh,mul,add,sub,true_divide,reciprocal,pow,cos,sin,sigmoid,gelu,cumsum,argmax,gather,embedding,topk,index_fill_,zero_,unfold,resolve_conj,resolve_neg"`（FlagGems 保留 GEMM）
  - **gemm-only**：opt-001 的 `VLLM_FL_FLAGOS_WHITELIST="mm,mm.out,addmm,addmm.out,bmm,bmm.out,linear"`

## 3. 结果

| 臂 | pages/min（5 次） | 中位 | 每页延迟中位 | 相对 baseline | markdown sha256 |
|---|---|---|---|---|---|
| baseline | 42.94 / 26.04 / 43.42 / 44.06 / 43.66 | 43.42 | 5.52 s | — | 5b1da458…f81e37 |
| **gemm-keep** | 22.79 / 33.37 / 33.62 / 33.45 / 23.30 | **33.37** | **7.17 s** | **0.769×（慢 23%，延迟 +29.9%）** | 5b1da458…f81e37 |
| gemm-only（opt-001） | 70.83 / 71.56 / 71.25 / 70.52 / 70.76 | **70.83** | **3.36 s** | **1.631×（延迟 −39.1%）** | 5b1da458…f81e37 |

15 次运行（3 臂 × 5）输出 markdown **逐字节一致**，因此差异不是输出长度/内容变化造成的。

要点：

1. **假设被证伪**：把结构型算子拉回原生确实降低了 host（单流实测 CPU 2.52 → 1.32 ms/step、
   lm_head `aten::linear` 0.496 → 0.103 ms/step），但 **device 侧代价更大**：同一采样里干净计时
   wall 5.63 → 6.56 ms/step，端到端因此慢 23%。也就是 FlagGems GEMM + 原生结构算子的“混合分区”
   本身破坏了执行效率（疑似额外的转换/同步或图捕获覆盖变化），不是纯 host 收益。
2. **gemm-keep 表现还不稳定**：5 次里出现 22.79 / 23.30 两个明显偏慢的样本，其余集中在 33.4 左右；
   baseline 只有一个 26.04 的宿主噪声离群。这种双峰不适合作为部署候选。
3. **同卡复现了 opt-001**：gemm-only 在卡 12 上 70.83 pages/min，与卡 3 上的 70.49 一致，
   说明 opt-001 的收益是稳定的，且卡间可比。
4. 因此 `aten::linear` 那 0.4–0.5 ms/step 的 host 折扣是“有代价的”：现有 FlagGems 分区下，
   GEMM 走 FlagGems 与结构算子走原生无法同时拿到，收益只存在于 gemm-only 这条路上。

## 4. 结论

- **否决 gemm-keep**，不写入任何部署脚本或平台配置。
- 维持 opt-001（whitelist）为唯一候选：8 页 C=4 中位 70.83 pages/min、每页 3.36 s、输出不变。
- 后续若要继续压 host，方向应转向减少每 step 的 eager 小算子/launch 次数（profiling-03 中
  launch API 0.72 ms/step + 张量管理 0.38 ms/step），而不是在 FlagGems 分区上做排列组合。

## 5. 证据（远端，唯一保存位置）

`/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/opt-20261124/`：

- `results/bench-baseline-r{1..5}.json`、`results/bench-gemm-keep-r{1..5}.json`、`results/bench-gemm-only-r{1..5}.json`
- `logs/svc-{baseline,gemm-keep,gemm-only}.log`（含启动 argv 与实际 env）
- `results/host-bl-b1.json`、`results/budget-b1.json`（host 侧对照）
- 脚本：`commands/51-run-variant.sh`（`GPU=12 ... <variant> 5`）、`commands/52-launch-vllm.py`（含 `gemm-keep` 变体）
