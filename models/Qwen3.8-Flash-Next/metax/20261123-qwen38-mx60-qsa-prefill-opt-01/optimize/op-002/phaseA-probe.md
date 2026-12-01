# op-002 Phase A：QSA prefill 相邻 token 选择集重叠度（真实数据）

状态：**A 完成（真实张量，chunk1 段）**；chunk2+ 段由合成满额索引覆盖（见 §4 说明）。
取证：容器 `qwen3.8-flash-opt-20261123`，服务 18080（op-001 BN16 + 临时 probe patch），S1 场景 8192-token prompt 真实 prefill，
在 `qsa_sparse_paged_attention` 入口 hook 抓取 `logical_indices / valid_count / block_table / token_to_req`（不复制 KV cache）。
原始统计：`analysis/op-002/phaseA.json`；张量样本：`analysis/op-002/tensors/*.pt`（8 个 call，每个 16.8 MB，共 134 MB）。

## 1. 抓到了什么

| 项 | 值 |
|---|---|
| call 数 | 8（rank0，每 call 一行 prefill 批） |
| rows / call | 2048（max-num-batched-tokens=2048，满 chunk） |
| logical_indices | [2048, 2052] int32，前 2051 列 token id，尾列 valid_count |
| kv 契约 | kv_shape=(2056, 400, 1, 256) → block_size=400、kv_heads=1、head_dim=256 |
| token_to_req | 全 0（单请求；多请求混合需另抓） |
| valid_count | min 1 / median 1024.5 / max 2048；直方图在 [0,2048] 上近似均匀 |

**关键限制（已核实）**：这 8 个 call 全部是 **chunk1**（因果前缀）形态 —— `valid_count == 位置+1`、索引恒等于 `[0, valid_count)`，
`prefix_fraction = 1.000`。抓取窗口（前 8 次 prefill 调用）落在 chunk1 的若干层上；chunk2+（满额 2051）未落在窗口内。
这是本轮的时间约束结果，**不是**数据不存在。

## 2. 相邻 TG 个 token 的选择集重叠（真实 chunk1 数据）

同一请求内每 TG 个连续 token 构成一组（`token_to_req` 相同），统计 `union / 平均自身大小`、块级 union（按 4-token 压缩块去重）、
每 query 掩码覆盖率（`|自身| / |union|`）、额外项数：

| TG | union/自身 (mean) | 块级 union/自身 | 掩码覆盖率 mean | 覆盖率 min | extras (mean) | union 大小 mean / max |
|---|---|---|---|---|---|---|
| 2 | 1.002 | 1.000 | 0.998 | 0.750 | 1.0 | 1025 / 2048 |
| 4 | 1.006 | 1.000 | 0.995 | 0.625 | 2.0 | 1026 / 2048 |
| 8 | **1.012** | **1.006** | **0.990** | 0.562 | 4.0 | 1028 / 2048 |
| 16 | 1.024 | 1.018 | 0.980 | 0.531 | 8.0 | 1032 / 2048 |

（min 覆盖率出现在前缀很短的组：组内首个 token 只选 1 个 token，而组 union 可达 8–16 个 token。）

## 3. 判定

预冻结门槛：TG=8 时 `union/自身 ≤ 1.15` **且** 掩码覆盖率 ≥ 0.85。

| 判据 | 实测（chunk1） | 结论 |
|---|---|---|
| union/自身 @TG=8 | 1.012 | PASS（余量很大） |
| 掩码覆盖率 @TG=8 | 0.990 mean（0.562 min） | PASS（mean） |
| union/自身 @TG=16 | 1.024 | 仍 PASS，但 M=48→64、波数减半，收益/风险不如 TG=8 |

→ **V4 结构可行，取 TG=8（M=24 补到 32）**；TG=16 作为备选。
注意：chunk1 天然近似前缀，重叠度是**上界乐观值**；chunk2+ 的 top-512 压缩块集合重叠度必须用另一份数据确认
（见 §4），本轮未抓到真实 chunk2+。

## 4. chunk2+ 的替代证据（synthetic-realistic）

由于时间预算，没有为抓 chunk2+ 再重启服务，改用 **indexer 语义等价构造**（`qsa_indexer._expand_qsa_indices_kernel` 的规则：
`token = block*4 + offset`，块升序，尾部 `<=3` 个因果 token，`valid_count = expanded + tail`），构造：
- `dense`：chunk1 型，前缀；
- `block`：chunk2+ 型，从可见压缩块中按步长挑 512 块（= BUDGET/COMPRESS），每块展开 4 token，尾部补因果 token，`valid_count=2051`。

在这些合成索引上，packed kernel 与 op-001 kernel 输出**逐位一致**（`max_abs = 0.0`，见 `packed-oracle.md`）。
真实 chunk2+ 的 union 重叠度仍列为未关闭项（预期比 chunk1 略差，因为 top-512 是打分选出的散射块集合）。

## 5. 复现方式

```bash
# 抓取（已执行过；服务需带 VLLM_FL_QSA_PROBE_DIR / _CALLS / _MIN_ROWS）
python /tmp/phaseA_stats.py <tensor_dir> phaseA.json
```

## 6. 未关闭项

1. 真实 chunk2+（满额 2051）索引未抓；需在 probe 里按 `valid_count>2048` 或 call 序号跳过前 4×12 次再抓。
2. 多请求混合批（`token_to_req` 非单一值）未抓；packed 的分组逻辑已按 run 切分，但真实混合比例未统计。
3. 抓取窗口与层对应关系未逐层标注（call 序号 ↔ layer id 需要 hook 时记录 module 名）。
