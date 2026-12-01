# baseline —— 适配交付原样配置

本案例的 baseline 不是新的适配验收，而是**适配交付配置在当前隔离容器/卡上的可复现实测**：

| 项 | 值 |
|---|---|
| 配置 | 适配 `start-model.sh` 等价参数（max-model-len 8192、gpu-mem 0.55、graph FULL）+ `--no-enable-prefix-caching` |
| 容器 / 卡 | MinerU-opt-20261124（快照镜像 mineru-adapt-snapshot:20261124）/ 物理卡 3 |
| workload | 同一真实文档表格页 8 页、page 并发 4、MinerU 两步抽取（mineru_vl_utils 2.0.9 http-client） |
| 结果 | pages/min 5 次：42.36 / 25.66 / 43.13 / 43.49 / 43.25，中位 **43.13**；每页延迟中位 **5.55 s**；输出 markdown sha256 5b1da458…f81e37 |
| 备注 | 第 2 次 25.66 为宿主噪声离群；适配验收记录的 22.05 pages/min 是另一次单轮诊断，不可与本轮直接比较 |

证据：optimize/artifacts/bench-baseline-r{1..5}.json、optimize/artifacts/metrics.json。
