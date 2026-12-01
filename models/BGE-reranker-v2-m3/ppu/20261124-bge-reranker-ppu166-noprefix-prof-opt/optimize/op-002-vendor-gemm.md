# op-002-vendor-gemm GEMM 后端替换实验（FlagGems -> PPU vendor）

- 状态：**superseded**（由 op-005 include 白名单路径取代；保留为最简单回退与对照）
- 分类：operator/replace
- 目标场景：rerank-q64-d512-c64-n128
- 目标阶段：mixed（本模型只有单趟 encode，无 decode）
- 依赖：baseline（graph PIECEWISE，prefix cache off）

## 优化方向与瓶颈依据

profiling（baseline 稳态 14-seq step）：GPU kernel 合计 54.3 ms，其中
`mm_kernel_ppu` **42.4 ms（78%）**，attention（vendor FA）7.8 ms（14%），gelu 2.7 ms，
layernorm 1.3 ms。GEMM 形状为 M=8096、K/N = 1024x3072（QKV）、1024x1024（out proj）、
1024x4096（FFN1）、4096x1024（FFN2）×12 层。该 GEMM 由 FlagGems ATen 替换提供
（`mm_kernel_ppu`）。假设改用 PPU vendor 原生 GEMM 可提升大 M 形状效率。

CPU 侧同窗口也显示 `aten::addmm` self CPU 80.6 ms/384 次（≈210 µs/次），为 FlagGems
Python dispatch 开销；vendor 路径可同时降低这部分。

## 优化内容与适用边界

- 服务进程环境变量 `USE_FLAGGEMS=0`（vllm-plugin-FL 的 `vllm_fl.utils.use_flaggems` 开关），
  其余启动参数与 baseline 完全一致：

```text
vllm serve /mnt/cpfs/baai-ea/flagos/models/bge-reranker-v2-m3 \
  --served-model-name BGE-reranker-v2-m3 --runner pooling --convert classify \
  --pooler-config '{"task":"classify"}' --dtype bfloat16 --max-model-len 8192 \
  --host 0.0.0.0 --port 18090 \
  --compilation-config '{"cudagraph_mode":"PIECEWISE"}' --no-enable-prefix-caching
# 环境：CUDA_VISIBLE_DEVICES=1 USE_FLAGGEMS=0
```

- 不修改 vLLM / Plugin / FlagGems 源码与共享安装；只改进程级环境变量，随时可回退。
- 适用边界：GEMM 及其它 ATen 算子回落到 platform vendor 实现；插件 dispatch 的
  attention 本就配置为 `vendor:thead`，不受影响；torch.compile 生成的 pointwise 融合
  （gelu / add+layer_norm）仍由 inductor 生成，不受影响。
- 服务身份证据：`03-opt/candidate-service-identity.txt`（argv、`USE_FLAGGEMS=0`、
  `enable_prefix_caching=False`、`OpManager initialized: 11 ops with 12 implementations`，
  baseline 为 12 ops / 25 implementations）。

## 正确性与路径命中

- 数值（对 CPU FP32 transformers 参考，29 对、冻结样本）：**max_abs_error 0.005952**
  （阈值 0.02），排序 **12/12** 一致；与适配阶段 graph PIECEWISE 回执值 0.005952 完全相同。
  证据：`03-opt/accuracy-nofg.json`。
- 路径命中：启动日志 `OpManager initialized: 11 ops with 12 implementations`
  （baseline 12 ops / 25），`USE_FLAGGEMS=0` 出现在 API 进程 /proc environ。
- 未做：服务 graph capture/replay 之外的更多 shape 数值抽检；>512 batch 未覆盖。

## 性能效果

主场景 q64/d512、C64、N128、warmup 512、5 轮全部保留（同配置、无 profiler）：

| 指标 | baseline（FlagGems，run1） | baseline（run2） | candidate（run1） | candidate（run2） | candidate（run3） | 变化（中位数） |
|---|---:|---:|---:|---:|---:|---:|
| p50 ms | 237.2 | 237.9 | 209.8 | 209.5 | 209.8 | **-11.6%** |
| p99 ms | 1159.0（含首轮 1.16 s stall） | 1197.8（含 1.2 s stall） | 274.6 | 276.9 | 274.6 | **-7.4%（稳态 296→275）** |
| rps | 160.2 | 157.8 | 243.8 | 243.7 | 243.0 | **+18.6%（稳态 205.8→243）** |
| 稳态 p50（各轮） | 232–243 | 230–243 | 205–211 | 207–215 | 206–211 | — |
| 是否出现 1 s 级 stall | 是（首轮/末轮） | 是 | 否 | 否 | 否 | — |

扩展 shape（warmup 96、3 轮 × 64 全部保留，steady）：

| 场景 | baseline p50 ms | candidate p50 ms | baseline rps | candidate rps | p50 变化 |
|---|---:|---:|---:|---:|---:|
| q64/d1024 C64 N64 | **2081.1** | **240.1** | 18.8 | 121.7 | **-88.5%** |
| q64/d2048 C64 N64 | **1850.4** | **568.3** | 11.3 | 54.2 | **-69.3%** |

（注：baseline 的 d1024/d2048 首测值 2043 / 9784 ms 含首次 shape 编译，已用 warmup 96 的
steady 值替代；candidate 两个扩展场景 3 轮内平稳，p99 分别为 426.6 / 1050.3 ms。）

## 决定、风险与回退

- 决定：**superseded-by-op-005**（本方案更快但改动面最宽；op-005 稳定 214.8 ms，作为最终候选；本方案
  三次独立服务实例复现 209.5–209.8 ms / 243 rps，波动 <0.2%）。
- 风险/未拆分：`USE_FLAGGEMS=0` 是全局开关，收益可能同时来自 GEMM 与其它 ATen 算子。
  op-003 的 2×2 消融已定位：收益来自 **FlagGems ATen 注册层**（只关 Plugin flagos dispatch 无收益），
  且在 ATen 层只排除 8 个 GEMM 算子可复现约 90% 收益（p50 216.9 vs 本候选 209.8）。
  保留为回退：只需单变量 `USE_FLAGGEMS=0`，p50 209.8 ms）。
  另有 FlagGems 路径在长文档下表现异常（d2048 p90 9.4 s，疑似 autotune/编译 stall）。
- 回退：启动时去掉 `USE_FLAGGEMS=0`（或设 1）并重启，p50 恢复 ≈237 ms；已实测回退可复现。

## 外部证据

- 主场景：`/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/opt-20261124/01-baseline/{baseline-plain,opt-nofg,vendor-ext,revert-fg,invalid-revert-plain-vendor-envleak}/<tag>-measure.json`
- 扩展场景：`.../01-baseline/{revert-fg,vendor-ext}/<tag>-d{1024,2048}-steady.json`
- 数值：`.../03-opt/accuracy-nofg.json`
- 服务身份：`.../03-opt/candidate-service-identity.txt`
- 说明：`invalid-revert-plain-vendor-envleak` 是一次“回退”命令因空 `USE_FLAGGEMS=` 环境变量
  被解释为关闭 FlagGems 而实际运行了 candidate 配置；该组数据只作为 candidate 的第 2 次重复
  使用，不作为 revert 证据。