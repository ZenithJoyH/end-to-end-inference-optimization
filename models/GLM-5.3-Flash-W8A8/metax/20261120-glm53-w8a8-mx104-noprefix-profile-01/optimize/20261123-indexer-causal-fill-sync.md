# indexer `_fill_causal_indices` 去同步（2026-11-23，mx-125）

## 现有实现与调用栈

`vllm/models/glm5next/common/sparse_indexer.py:109`：

```python
def _fill_causal_indices(rows, positions) -> None:
    causal_range = torch.arange(rows.shape[1], device=rows.device, dtype=torch.int32)
    positions = positions.to(torch.int32)
    rows[:] = causal_range[None, :]
    rows[causal_range[None, :] > positions[:, None]] = -1   # 布尔掩码赋值
```

调用栈（MetaX 实跑，py-spy 抓取）：

```
Glm5NextModel.forward
 └ Glm5NextDecoderLayer.forward -> Glm5NextMLAAttention.forward (attention.py:575)
   └ Indexer.forward (attention.py:373)
     └ SparseAttnIndexerKpool.forward_cuda (nvidia/sparse_indexer.py:804)
       └ _fill_short_decode_causal_indices (common/sparse_indexer.py:116)
         └ _fill_causal_indices (common/sparse_indexer.py:109)
           └ aten::nonzero -> flag_gems _nonzero_two_pass   <-- 设备同步
```

关键点：
- 布尔掩码赋值 `rows[mask] = -1` 在 PyTorch 里会先做 `nonzero`（数据依赖形状），因此**触发 device→host 同步**；11 个 sparse 层 × 每步都会经历一次；
- 该快捷路径的守卫是 `current_platform.is_cuda_alike()`；实测 MetaX 上 `PlatformFL.device_type='cuda'`、`is_cuda_alike()=True`，所以**确实会走到**。

## 改动（plugin 侧 patch，不改 vLLM 源码）

新增 `vllm_fl/dispatch/backends/vendor/metax/patches/causal_indices.py`：
- Triton kernel `_fill_causal_kernel`：每行一个 program，`val = idx <= pos ? idx : -1`，固定 grid，**无数据依赖形状、无同步**；
- 函数 `_fill_causal_indices_triton` 与 vLLM 原实现**逐位等价**（实测 `torch.equal` 为 True）；
- 通过 `apply_causal_indices_patch()` 替换 `common` / `nvidia` / `amd` 三个模块命名空间里的引用，并在模块导入时自调用；
- 注册进 `patches/__init__.py` 的 `_DEFERRED_PATCH_MODULES`。

## 算子级效果

| rows | 原实现 | Triton | 加速 | 等价 |
|---|---|---|---|---|
| (8, 2176) | 0.060 ms | 0.028 ms | 2.1x | 是 |
| (64, 2176) | 0.072 ms | 0.028 ms | 2.6x | 是 |
| (256, 2176) | 0.058 ms | 0.028 ms | 2.1x | 是 |
| (256, 8192) | 0.062 ms | 0.028 ms | 2.2x | 是 |

（原实现另有隐式同步成本，kernel 时间未完全体现。）

## 端到端（I512/O8/C8/N8，无 profiler，mHC 融合已在位）

| 指标 | mHC 融合（改前） | + causal-index patch |
|---|---|---|
| 墙钟（seed44-48 中位） | 2.55 s | **2.32 s** |
| 墙钟范围 | 2.50-3.06 s | 2.32-2.83 s |
| Mean TTFT | 1.73-2.24 s | **1.60-2.11 s** |
| Mean TPOT | 105.5-106.5 ms | **98.1-99.2 ms（约 -7%）** |

输出健康检查：两条 greedy 输出与改前逐字相同（204/206，BAD=False）。

## 踩坑记录

第一次装完 patch 后测试无变化——原因是 patch 模块只定义了 `apply_*()` 却没有在导入时调用（其它 patch 模块都是自调用）。日志里没有 `MetaX causal-index compat applied`，`common._fill_causal_indices` 仍是原函数。补上自调用后生效，才测到上面这组提升。**以后新增 patch 必须核对导入即生效 + 日志出现。**

## 证据
- 微基准：`15-indexer/bench.py`；探针：`15-indexer/probe.py`（确认 patch 生效与等价性）
- patch 安装：`15-indexer/install.py`；patch 文件：`.../metax/patches/causal_indices.py`
- 运行日志：`12-mapping/serve-A-default.log`（含 10 条 causal-index 应用记录，8 worker + 2 其他进程）
