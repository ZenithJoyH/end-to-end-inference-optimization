# BGE-reranker-v2-m3 端到端优化记录

模型：BAAI/bge-reranker-v2-m3（XLM-RoBERTa-large cross-encoder，classify/pooling；
仅 `/rerank`、`/score`，无 chat/completions、无 decode）。权重路径（只读）：
`/mnt/cpfs/baai-ea/flagos/models/bge-reranker-v2-m3`。

适配记录（上游只读来源）：`/Users/baai/Documents/ChatGPT/新模型适配/models/BGE-reranker-v2-m3`。

| 平台 | 案例 | 状态 | 说明 |
|---|---|---|---|
| PPU | [20261124-bge-reranker-ppu166-noprefix-prof-opt](ppu/20261124-bge-reranker-ppu166-noprefix-prof-opt/README.md) | optimize 完成（performance_only） | PPU-166 / 容器 `bge-reranker-opt-20261124`；graph PIECEWISE、prefix cache off；延迟优先 |

## 本模型关键结论

- 无 decode 阶段：项目 chat 四场景（P/D/C/N）不适用；正式 chat 精度/性能 runner 不可用，
  结论为 `performance_only` 有界优化。
- 稳态热点：GEMM 78%、attention 14%、gelu 5%、add+layer_norm 2.4%（q64/d512、C64、14-seq step）。
- 已保留候选（最终）：**FlagGems ATen 的 include 白名单路径**（plugin 原生平台配置 `thead.yaml`
  的 `flagos_whitelist`，1812 项，无自定义环境变量/补丁，实际注册 1085 个 ATen 算子）→ R7d 稳态
  p50 **214.8 ms** / p99 279.0 / rps **238.0**（6/6 轮无 stall；同轮 native 247.1）；
  长文档场景 p50 改善 **69–88%**，数值与排序不变；未设变量时行为与 baseline 一致。
- 语义更正：该候选不是“只排除 GEMM”（op-006 证明纯原生 blacklist 上限 ~230 ms）。
- 对照（superseded）：全量 `USE_FLAGGEMS=0` 主场景 p50 -11.6%、rps +18.6%，收益更大但改动面更宽。