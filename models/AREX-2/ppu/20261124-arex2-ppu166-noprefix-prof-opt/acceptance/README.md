# acceptance（本轮未进入正式验收）

本轮交付范围：非 prefix cache 下的一轮 profiling（热点算子 + shape + roofline）与两个候选实验
（`fc-001-async-scheduling`、`op-001-shape-vendor-mm`），两者均未保留：

- `fc-001`：同协议 A/B 稳态 TPOT Δ≤0.5%，无净收益；
- `op-001`：full-fidelity 离线 A/B（64 层真实权重流）28.23 vs 28.16 ms/step，无收益，且 e2e 未完成。

因此没有候选可以进入 baseline/candidate/revert 的正式性能矩阵与精度门禁，`acceptance` 阶段保持 `not_run`。
若后续采纳新的候选（例如量化或多卡方案），按 `docs/experiment-contract.md` 冻结场景后再进入正式验收。

已有可直接复用的证据：`../baseline/state.yml` 的 metrics/profiling 与远端 `02-profile/`（trace、summary、roofline、离线 harness）。
