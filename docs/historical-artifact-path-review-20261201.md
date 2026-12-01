# 历史产物路径核对（2026-12-01）

[文档总导航](README.md) · [前轮记录审计](project-record-audit-20261201.md)

用户要求核对 26 处本机不可访问的历史产物引用，补充可确认副本，明确无法确认项，保留原始路径与实验结论。本轮由当前 Agent 执行：先冻结六份来源文档和路径清单，核对本项目缓存/归档，再对记录中明确的目标做只读文件检查；不执行补丁、测试、模型请求、服务或容器启停。

## 结果

| 范围 | 引用处数 | 处理结果 |
|---|---:|---|
| H3 stage1/tile 补丁 | 1 | 从 mx-104 取回，SHA 与历史记录一致 |
| Qwen3.8 op-004e 分析报告 | 1 | 从 mx-60 取回，与同案例本地缓存逐字节一致 |
| BGE review-fix / three-repos 交付包 | 2 | 原包未找到；分别恢复 3 / 4 个 SHA 与历史记录一致的补丁及回执，属于组件恢复 |
| BGE plugin-slim 交付包与完整补丁 | 2 | 已检查范围内未找到可确认副本 |
| GLM point45 的补丁与源码快照 | 20 | 本地未找到同身份副本；旧 Host PPU-13 不在当前 inventory，远端未核验 |

合计 **26 处引用、25 个不同旧路径**：2 处完整副本核验通过，2 处仅组件恢复，22 处未找到可确认副本。GLM 的 `flaggems-vllm-vs-official-main.patch` 被引用两次，因此引用次数与不同路径数量不同。

原始路径全部保留在来源文档和下表。已核验项改链到本地回收副本；其余旧路径改为明确标记的原路径文本，避免继续呈现为可用下载链接。链接检查通过不表示 22 处未确认产物已经恢复。

## 查找与身份依据

- 本地范围：本项目缓存、既有归档成员清单和原始临时位置；没有扫描其他模型适配工作区或任意用户目录。同名的 Hy4 `register_ops.py` 属于另一案例，未用来替代 GLM 快照。
- 远端范围：`mx-59`、`mx-60`、`mx-104` 均先通过项目 `connectivity-check`，只读取已记录的具体证据路径。容器文件通过 `docker cp ... -` 读入内存，不启动/重启容器；BGE 补充检查只列出已知证据目录的第一层文件名。
- H3 以原文已记录 SHA 绑定补丁身份。Qwen 报告同时核对远端原件与既有本地同案例缓存，三份字节一致；没有重评报告中的数值判断。
- BGE 补丁和 `FINAL_VALIDATION.json` 的 SHA 分别与原文逐项匹配。原 tar.gz 的 SHA 继续保留，恢复的组件不冒充原包，也未重打包为所谓原交付包。
- GLM 的 `/tmp/glm-p45-*` 根已不存在，部分 `:131/:30/:256` 是原引用的行号后缀，也原样保留。未将当前源码或较晚版本当成当时的审查快照。

## 26 处引用逐项结果

| ID | 来源与原始路径 | 核对结果 / 可用副本 |
|---|---|---|
| <a id="hp01"></a>HP01 | [op-004-fgv-dense-smem.md](../models/MiniMax-H3/metax/20261117-h3-mx104-non-gemm-gems/optimize/op-004-fgv-dense-smem.md)<br>`/private/tmp/h3-side-fa-stage1-20261117/collected/patches/op004-final-stage1-tile64x16.patch` | **副本已核验**：[文件](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-104/host/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/patches/op004-final-stage1-tile64x16.patch>)；SHA `76e4556f40574d34…` |
| <a id="hp02"></a>HP02 | [plugin-converge.md](cases/20261105-bge-m3-mx59-serve-cleanup/plugin-converge.md)<br>`/tmp/bgem3-plugin-slim-20261105-delivery.tar.gz` | **已检查范围内未找到可确认副本**；保留原路径 |
| <a id="hp03"></a>HP03 | [plugin-converge.md](cases/20261105-bge-m3-mx59-serve-cleanup/plugin-converge.md)<br>`/tmp/bgem3-plugin-slim-20261105-delivery/plugin-full.patch` | **已检查范围内未找到可确认副本**；保留原路径 |
| <a id="hp04"></a>HP04 | [plugin-review-fix.md](cases/20261105-bge-m3-mx59-serve-cleanup/plugin-review-fix.md)<br>`/tmp/bgem3-review-fix-20261105-delivery.tar.gz` | **原包未恢复；组件已核验**：[plugin-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bge-m3-review-fix-20261105.9La1x0/plugin-final.patch>) · [fg-companion.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bge-m3-review-fix-20261105.9La1x0/commands/fg-companion.patch>) · [FINAL_VALIDATION.json](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bge-m3-review-fix-20261105.9La1x0/FINAL_VALIDATION.json>) |
| <a id="hp05"></a>HP05 | [operator-repositories.md](cases/20261105-bge-m3-mx59-serve-cleanup/operator-repositories.md)<br>`/tmp/bgem3-three-repos-20261105-delivery.tar.gz` | **原包未恢复；组件已核验**：[fg-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/fg-final.patch>) · [fgv-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/fgv-final.patch>) · [plugin-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/plugin-final.patch>) · [FINAL_VALIDATION.json](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/FINAL_VALIDATION.json>) |
| <a id="hp06"></a>HP06 | [README.md](../models/Qwen3.8-Flash-Next/metax/20261123-qwen38-mx60-qsa-prefill-opt-01/README.md)<br>`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004e/gate-exceed-analysis.md` | **副本已核验**：[文件](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-60/host/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004e/gate-exceed-analysis.md>)；SHA `aba520848e639a1d…` |
| <a id="hp07"></a>HP07 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/installed-plugin-vs-pr454.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp08"></a>HP08 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/installed-worker-fix-vs-v3.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp09"></a>HP09 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/flaggems-vllm-vs-official-main.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp10"></a>HP10 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-contract-okK4Iv/runtime-contract-final-vs-installed.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp11"></a>HP11 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-contract-okK4Iv/runtime-contract-final-v3-vs-installed.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp12"></a>HP12 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-contract-okK4Iv/runtime-contract-review-ready.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp13"></a>HP13 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin-vs-point44.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp14"></a>HP14 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/flaggems-vllm-vs-point44.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp15"></a>HP15 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin-vs-pr454.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp16"></a>HP16 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/flaggems-vllm-vs-official-main.patch` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp17"></a>HP17 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/dispatch/backends/flaggems/register_ops.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp18"></a>HP18 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/dispatch/backends/flaggems/bf16_register_ops.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp19"></a>HP19 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/models/glm5next.py:131` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp20"></a>HP20 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/dispatch/config/thead.yaml:30` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp21"></a>HP21 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/dispatch/backends/flaggems/bf16.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp22"></a>HP22 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/ops/fused_moe/activation.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp23"></a>HP23 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/gems/src/flaggems_vllm/runtime/backend/_thead/ops/moe_align_block_size.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp24"></a>HP24 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/gems/src/flaggems_vllm/runtime/backend/_thead/ops/bounded_activation.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp25"></a>HP25 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/patches/kda_prefill_metadata.py` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |
| <a id="hp26"></a>HP26 | [20261020-multiplatform-architecture-45.md](../models/GLM-5.3-Flash-BF16/ppu/optimize/20261020-multiplatform-architecture-45.md)<br>`/tmp/glm-p45-Vdmo38/plugin/vllm_fl/worker/worker.py:256` | **无可确认本地副本；远端未核验**（PPU-13 不在 inventory） |

## 回收文件与完整 SHA

下表是新回收的小型文件，不代表新增实验通过。JSON 中历史 `passed` 仅属于原记录，不是本轮重新验收。

| Host / 来源 | 本地文件 | SHA-256 | 身份依据 |
|---|---|---|---|
| mx-59 / container | [plugin-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bge-m3-review-fix-20261105.9La1x0/plugin-final.patch>) | `146758d9791c8e6ceb7bb51695925215ca4d50ba2563c7dfaa4f99d2e935db42` | 与历史 SHA 一致 |
| mx-59 / container | [fg-companion.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bge-m3-review-fix-20261105.9La1x0/commands/fg-companion.patch>) | `7754ff52816e1e8cab03300ec37ef94804b2c054954eb3bb5bbb9646f7c5dcce` | 与历史 SHA 一致 |
| mx-59 / container | [FINAL_VALIDATION.json](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bge-m3-review-fix-20261105.9La1x0/FINAL_VALIDATION.json>) | `737c217f8d3e475355c6d65c92338d506306c2bc6d21c993d95e55deb35e4c50` | 与历史 SHA 一致 |
| mx-59 / container | [fg-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/fg-final.patch>) | `d5aa1dbee7bce2b6c9862638d11b853636fae8665f4a4ef22f873c8231bbb7e8` | 与历史 SHA 一致 |
| mx-59 / container | [fgv-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/fgv-final.patch>) | `e2afb78b80c84978e231fd2667cd71f896ccab52f7c9d6830b23a1eecc3ee731` | 与历史 SHA 一致 |
| mx-59 / container | [plugin-final.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/plugin-final.patch>) | `146758d9791c8e6ceb7bb51695925215ca4d50ba2563c7dfaa4f99d2e935db42` | 与历史 SHA 一致 |
| mx-59 / container | [FINAL_VALIDATION.json](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-59/container/tmp/bgem3-operator-repos-20261105.ewdv1kyz/FINAL_VALIDATION.json>) | `2cef66de1740e3c6a5ae498cd18a8682c9d8f57b4dbec55990d1e91360f2625a` | 与历史 SHA 一致 |
| mx-60 / host | [gate-exceed-analysis.md](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-60/host/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004e/gate-exceed-analysis.md>) | `aba520848e639a1d3201516f5d9877bd5295232c2dde384cdc8c5993928045e1` | 远端原件与已有缓存一致 |
| mx-104 / host | [op004-final-stage1-tile64x16.patch](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-104/host/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/patches/op004-final-stage1-tile64x16.patch>) | `76e4556f40574d34e827aa5112194a51b4314a3c2ec886984f7da06696a2699b` | 与历史 SHA 一致 |
| mx-104 / host | [op004-artifact-index.json](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-104/host/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/op004-artifact-index.json>) | `625bf707d03dfcd2e2430b907ce6a05fb5294e8f557e6bbbfa655d4990e58585` | 辅助索引；本轮只读取回，未补造历史 SHA |

## 留存、验证与限制

验证结果：六份来源文档逆向移除链接注记后与原字节一致；255 份 `state.yml` 完全未变。10 个回收文件均通过 SHA 校验，其中 8 个匹配历史 SHA、1 个报告与已有缓存一致、1 个为辅助索引。`git diff --check`、相对链接与章节锚点检查通过；不可访问旧路径已改为明确状态的文本，并非全部恢复成功。

**全局记录审计未通过**：另有本轮未创建或改动的 GLM 过程文件 `models/GLM5.4-W8A8/metax/20261130-glm54-w8a8-mx-pp3-e2e-01/scripts/rounds_probe.py` 不符合模型产物目录规则。该模型记录按用户要求暂不提交，此处保留本机原路径。本轮未迁移可能在用的其他任务文件；这不改变上述路径核对结果。原有 history 依赖与继承远端根提示继续保留。

本地归档：[20261201-historical-path-review-01](../.cache/model-record-archives/20261201-historical-path-review-01)。完整原路径、状态、读取位置、SHA 及查找范围见[逐项清单](../.cache/model-record-archives/20261201-historical-path-review-01/path-review-manifest.json)。六份来源文档及索引的原文保存在 `before/`，[改链清单](../.cache/model-record-archives/20261201-historical-path-review-01/link-replacements.json)支持逐项逆向核对；[验证回执](../.cache/model-record-archives/20261201-historical-path-review-01/verification.json)记录原文、SHA、记录审计与链接检查。

归档在本机 Git 忽略的 `.cache/`，需随工作区备份保留。原临时位置缺失或当前 Host 未纳管，不等于能证明产物永久丢失；本轮仅标注已检查范围。未删除原始证据，未改实验数值、结论、验收状态或任何 `state.yml`，也未扩大 Host 清单。旧审计报告和旧校验 JSON 保持其原时间口径，当前恢复状态以本页为准。
