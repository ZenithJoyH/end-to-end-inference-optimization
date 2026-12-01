# op-001 bmm_out 黑名单接入 Metax 原生 BMM

- 状态：inconclusive（kernel 级收益明确，E2E 被运行间漂移掩盖，未保留）
- 分类：operator/replace
- 目标场景：p1024-d1024-c64-n64
- 目标阶段：prefill / mixed / decode
- 依赖：profile-001；TP4/DP2/EP8 非 prefix-cache 服务

## 优化方向与瓶颈依据

profile-001 中 `bmm_kernel` 累计 641.4 ms（2.81%），mixed 577.1 ms、decode 43.3 ms，是 FlagGems 的 Triton bmm。当前黑名单只写 `bmm`，但实际服务启动后的 `/tmp/flaggems_enable_oplist.txt` 仍有：

```
[DEBUG] flag_gems.ops.bmm.bmm_out: GEMS BMM_OUT
```

FlagGems 注册名是 `bmm_out`，只写 `bmm` 不覆盖 out 变体。

同卡 microbenchmark（BF16，CUDA event，300 次/组）：

| shape | FlagGems bmm µs | 原生 bmm µs | 原生/FlagGems |
|---|---:|---:|---:|
| prefill `[32,4096,128] × [32,128,512]` | 409.35 | 178.97 | 2.29× |
| decode `[32,32,128] × [32,128,512]` | 56.01 | 10.88 | 5.15× |

`flag_gems.enable(unused=["bmm","bmm_out"])` 下复测 179.13 / 11.01 µs，oplist 不再有 `GEMS BMM_OUT`。

## 优化内容与适用边界

候选只改环境：

```
VLLM_FL_FLAGOS_BLACKLIST_APPEND=bmm_out
```

保留现有 `bmm`、`mm`、`mm_out`、`linear`。candidate 服务实际 oplist 的 BMM 计数为 0，命中验证通过。

## 正确性与路径命中

- 保持 `USE_FLAGGEMS=1`。
- candidate 启动后 oplist 无 `GEMS BMM_OUT`。
- bmm 输出未单独对比；本轮 E2E 结果不足以保留。

## 性能效果

同配置 P1024/D1024/C64/N64，`--no-profile --runs 3 --warmup-rounds 1`，两个 measured 轮取中位数：

| 角色 | 输出 token/s | median TTFT ms | median TPOT ms | median ITL ms |
|---|---:|---:|---:|---:|
| baseline | 438.35 | 45,726.5 | 101.14 | 94.43 |
| candidate +bmm_out | 511.15 | 25,061.0 | 100.53 | 93.91 |
| revert | 536.25 | 18,449.5 | 101.15 | 94.46 |

candidate 相对 baseline 吞吐 +16.6%、TTFT -45.2%，但 revert 比 candidate 更快（吞吐 +4.9%，TTFT 18.4 s）。baseline→revert 漂移 +22.3%，说明该时段存在明显运行间漂移，**不能把改善归因于 bmm_out**；E2E 增益小于当前噪声。

## 决定、风险与回退

- 决定：**inconclusive，不保留**；启动脚本不写入 `bmm_out`，candidate 服务已停止。
- 重开条件：先做 bmm 输出正确性对比，再用 A/B/A 交替或更多独立进程降低漂移。
- 风险：原生 BMM 数值未单独验证。

## 外部证据

- profile-001 同目录文档
- A/B 目录：`/public-flash/jinghao/xing4.1-preview/08-profiling/xing41-mx117-tp4-dp2-noprefix-opt-20261120-01/`
- microbenchmark：同目录 `analysis/bmm_micro.out`、`bmm_off_micro.out`
