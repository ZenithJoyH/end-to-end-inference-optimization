# 本地专题分析索引

[文档总导航](../docs/README.md) · [模型记录](../models/README.md) · [案例索引](../docs/cases/README.md)

本目录汇集既有专题材料，保留原路径及当时的结论边界。它们包括局部研究、准备稿和原始命令说明；服务当前状态、已保留组合、正式精度与性能以所属案例的 `state.yml` 和阶段总览为准。本文仅补导航，不改实验状态。

## Qwen3.8-Flash-Next / MetaX

模型主记录：[mx-60 QSA Prefill 案例](../models/Qwen3.8-Flash-Next/metax/20261123-qwen38-mx60-qsa-prefill-opt-01/README.md)。

| 专题 | 入口 |
|---|---|
| op-004f ULP-aware 数值判定 | [数值检查与生产配置复测](op-004f/gate-ulp-aware.md) |
| op-009B GPQA 准备 | [历史准备说明](op-009/gpqa-prep/README.md) |
| op-011 长上下文非法访存定位 | [根因分析与修复记录](op-011/illegal-access-root-cause.md) |

历史 GPQA 准备命令只用于追溯原实验；新精度评测按[本地精度技能](../skills/inference-accuracy-evaluation/SKILL.md)和 [FlagEval 入口](../evaluation/accuracy/README.md)执行。

## 留存与后续写回

可复用机制进入案例摘要或算子知识库；后续实验过程、脚本、日志与大型结果按[模型产物契约](../docs/model-artifact-contract.md)处理。迁移既有文件前须先核对使用者、外部副本、SHA 和引用，不因本次补索引删除原件。
