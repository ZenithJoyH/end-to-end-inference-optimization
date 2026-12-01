# acceptance —— 未执行

本轮范围是“profiling + 优化候选验证”，未做正式验收：

- 未跑正式精度集/文档级回归；正确性只验证到**变体间输出 markdown 逐字节一致**（同一页、贪心解码，
  baseline / no-flaggems / gemm-only 三变体共 15 次运行 sha256 全部相同）。
- 未做 prefix cache 开启态对照。
- 未做其他模型/平台回归，因此不建议直接把 whitelist 写进平台 `thead.yaml`。

待办：opt-001 的正式精度与稳定性回归；prefix cache 开启态下的同等 A/B；若要平台化，需补多模型回归。
