# HY4-preview / PPU-03 · Plugin 迁移与精度回归

**目标**　在 TP16 的 HY4-preview W8A8 服务上迁移 vLLM Plugin 与算子库，核验稀疏注意力、Indexer 和 INT8 执行路径。

**结论**　env030 修复 BF16 Indexer 在动态 metadata 下的分段边界，env031 接入固定版本的 FlagGems-vllm。最终保留 2048 batched-token 预算，GPQA C64 完成全部 198 题，strict-match 为 183/198（92.42%），超过预定的 87% 门槛。[Indexer 修复](../../../models/Hy4-preview/ppu/20261018-hy4-preview-ppu03-migration/optimize/env-030.md) · [算子库接入](../../../models/Hy4-preview/ppu/20261018-hy4-preview-ppu03-migration/optimize/env-031.md) · [正式精度结果](../../../models/Hy4-preview/ppu/20261018-hy4-preview-ppu03-migration/optimize/acc-006.md)

**适用边界**　精度结果绑定本次模型、软件组合和 graph 服务。8192 预算的初测未见净吞吐收益，已恢复 2048；本案例未完成四场景性能验收。[验收状态](../../../models/Hy4-preview/ppu/20261018-hy4-preview-ppu03-migration/acceptance/state.yml)

**证据入口**　[模型实验总览](../../../models/Hy4-preview/ppu/20261018-hy4-preview-ppu03-migration/optimize/README.md) · [结构化账本](../../../models/Hy4-preview/ppu/20261018-hy4-preview-ppu03-migration/optimize/state.yml) · [本地过程材料、旧版差异与恢复包](../../../.cache/model-record-archives/20261112-qwen38-hy4-case-materials/20261018-hy4-preview-ppu03-migration.md)
