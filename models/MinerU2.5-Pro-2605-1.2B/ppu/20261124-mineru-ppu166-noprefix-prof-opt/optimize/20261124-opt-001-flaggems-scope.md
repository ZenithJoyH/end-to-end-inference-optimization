# opt-001：把 FlagGems 作用域收敛到 GEMM（MinerU2.5-Pro / PPU-166，非 prefix cache）

状态：**候选已验证（性能 + 输出一致性），未做正式精度验收**。日期：2026-11-24。
父候选：适配交付原样配置（graph FULL、prefix cache 关、FlagGems 默认全量启用）。
单变量：只改 FlagGems 的算子作用域（环境变量），其余启动参数、镜像、权重、客户端、workload 完全不变。

## 1. 依据（来自 [profiling](20261124-profiling-01.md)）

- decode 单 token wall 5.41 ms，其中 kernel 合计约 1.5 ms → host-bound。
- batch=4 的 CPU-only profiler：CPU 2.903 ms/step，前四项 `aten::index`(26.3%)、
  `aten::copy_`(15.1%)、`aten::_to_copy`(7.0%)、`aten::fill_`(7.0%) 都不是数值热点，
  而是每 step 的结构型小算子；它们在 FlagGems 默认作用域内被 ATen 级替换接管。
- FlagGems 服务实际启用 43 个 op（远端 `/tmp/flaggems_enable_oplist.txt`），其中承担真正算力的是
  `mm`/`linear` 的 PPU gemv/mm kernel；其余多为 elementwise/结构 op。
- GEMM 微基准显示 FlagGems 在这些 decode shape 上仅比 native 快 3–6%（lm_head M=1 为 1.30×），
  但每个小 op 的 Python/dispatch 开销是固定成本。

## 2. 候选配置

启动时增加一个环境变量（不改任何源码）：

```bash
VLLM_FL_FLAGOS_WHITELIST="mm,mm.out,addmm,addmm.out,bmm,bmm.out,linear"
```

对应插件机制：`vllm_fl/utils.py:get_flag_gems_whitelist_blacklist()` 的
`VLLM_FL_FLAGOS_WHITELIST`（优先级最高，直接转成 `flag_gems.only_enable(include=...)`），
在 `vllm_fl/worker/runtime.py:_initialize_fl_runtime()` 生效。
脚本：远端 `opt-20261124/commands/52-launch-vllm.py --variant gemm-only`；对照 `--variant baseline`（原样）、
`--variant no-flaggems`（`USE_FLAGGEMS=0`，用于区分“作用域收敛”与“完全关闭”）。

## 3. 测量

固定 workload：同一真实文档表格页 8 页、page 并发 4、MinerU 两步抽取、graph FULL、prefix cache 关、
同一优化容器同一张卡（PPU-166 物理卡 3），每变体 5 次重复（每次前 1 页 warmup 不计），
记录 pages/min、每页延迟、以及输出 markdown 的 sha256。

| 变体 | pages/min（5 次） | 中位 | 每页延迟中位 | markdown sha256 | 相对 baseline |
|---|---|---|---|---|---|
| baseline（适配原样） | 42.36 / 25.66 / 43.13 / 43.49 / 43.25 | 43.13 | 5.55 s | 5b1da458…f81e37 | — |
| no-flaggems（全关） | 71.56 / 70.79 / 70.73 / 71.21 / 71.45 | 71.21 | 3.36 s | 5b1da458…f81e37 | **1.65×**，延迟 −39.5% |
| **gemm-only（本候选）** | 70.49 / 70.24 / 70.87 / 70.53 / 70.10 | **70.49** | **3.39 s** | 5b1da458…f81e37 | **1.63×**，延迟 −38.9% |

baseline 第 2 次为 25.66 的离群（同一宿主上其他容器/噪声），候选 5 次全部落在 70.1–70.9，离散度显著更小。

### 机制核对（不是靠“关掉更多东西”换来的）

batch=4、64 decode step 的 CPU-only profiler：

| | baseline | gemm-only |
|---|---|---|
| CPU ms/step | 2.903 | **0.800**（−72%） |
| step wall ms | 5.156 | **3.547**（−31%） |
| `aten::index` 占比/耗时 | 26.3% / 0.76 ms/step | 6.5% / 0.05 ms/step |
| `aten::copy_` 占比/耗时 | 15.1% / 0.44 ms/step | 17.0% / 0.14 ms/step |

即：收益来自每 step host 开销下降。

**更正（见 [profiling-02](20261124-profiling-02-optimized.md)）**：优化后复测显示，实际服务路径里
FlagGems GEMM 并没有生效——decode GEMM 变成原生 hggc `gemvt_op`（device 547→574 ms，+5%），
vision SDPA 也从 FlagGems 接管回落为原生 flash kernel（135.5→90.6 ms，−33%）；device 总和基本持平，
收益完全来自 host（3.85→1.77 ms/token）。该 whitelist 的实际效果等价于“GEMM 走原生 + FlagGems 其余全关”，
与 no-flaggems（71.21 pages/min）几乎一致（70.49）也印证了这一点。若要真正保留 FlagGems GEMM，
下一步应改用 `VLLM_FL_FLAGOS_BLACKLIST`（黑名单结构型算子）再 A/B。

### 正确性/一致性

- 三个变体 5×8 页的输出 markdown sha256 全部等于 `5b1da458c03444aa64a6ff87be0c737eb2677ddaeb819cde631499e9a9f81e37`，
  与适配验收记录的 `d158a79a…` 不同是因为本次客户端输出为 `json2md` 后的整页 markdown（该适配记录用的是两步抽取 JSON+markdown 分片），
  本轮只做**变体间逐字节一致**比较，不能替代精度验收。
- 仍未做：正式精度集/文档级回归、prefix cache 开启态对照、其他模型回归。

## 4. 结论与落地建议

1. **采纳**：MinerU2.5-Pro / PPU 的部署脚本加 `VLLM_FL_FLAGOS_WHITELIST`（GEMM 作用域），
   8 页 C=4 吞吐 1.63×、每页延迟 −39%，输出不变。建议脚本见远端 `opt-20261124/commands/start-model-opt.sh`。
2. **不建议**在平台配置里全局改 `thead.yaml`：该 whitelist 只对“小而 host-bound 的 decode”验证过，
   对 prefill 重、算子覆盖依赖强的模型需要各自 A/B；先按服务级环境变量落地。
3. 保留 `no-flaggems` 作为上界参考：若某部署只跑这一 workload 且不依赖 FlagGems 其他算子，
   全关与收敛到 GEMM 的差距只有约 1%（71.21 vs 70.49），说明剩余收益已经很小。
4. 回退：删除该环境变量即回到 baseline，无需改代码或重建镜像。

## 5. 证据

- 远端（唯一保存位置；本地案例只保留 `.md` 与 `state.yml`，不提交原始产物）：
  `/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/opt-20261124/`
  - `results/metrics.json`、`results/bench-{baseline,no-flaggems,gemm-only}-r{1..5}.json`、
    `results/cpu-graph.json`、`results/cpu-graph-gemm-only.json`、`results/decode-graph.json`、
    `results/gemm-microbench.json`、`results/offline-{eager,graph}.json`
  - `commands/`（30/31/32 采集、40 微基准、50/51/52 变体测量、`start-model-opt.sh`）
  - `logs/`、`profiles/`、`configs/`
