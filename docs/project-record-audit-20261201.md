# 本地记录审计与过程文件归档（2026-12-01）

[文档总导航](README.md) · [模型索引](../models/README.md) · [产物契约](model-artifact-contract.md)

用户要求继续核对案例身份与过程文件归档，保留原始证据、不改变实验结论。本轮只处理本项目本地记录与归档，责任人为当前 Agent。执行前冻结原记录和审计清单，核对引用与本地使用情况，再逐项校验迁移；成功条件为审计阻断项清零、原始文件可恢复、实验数值与决定不变。源文件发生变化或归档校验失败时停止迁移。

## 结果与范围

| 检查项 | 结果 |
|---|---|
| AREX-2 三阶段身份冲突 | 恢复原 PPU-166 / TP1 anchor 身份；原拓扑历程完整保留并标明适用范围 |
| 过程文件目录错误 | 52 个文件逐 SHA 核验后移至本地归档：GLM5.4 20 个、Qwen3.8 30 个、Senova 2 个，共 570,765 字节 |
| 原模型记录保护 | 归档前备份 1,630 份 Markdown/YAML；用原生恢复工具写入新目录并校验 |
| 原始契约与报告 | GLM5.4 契约、计划、执行器和已绑定测量报告保持原字节；只更新必要的本地归档路径 |
| 历史依赖 | xing4 的 `performance-measurements.json` 仍由历史文档引用，保留原位置并增加校验副本 |
| 验证 | `validate-local --records` 通过（0 阻断项）；原始证据、恢复、语义差量、相对链接/章节锚点及 `git diff --check` 核验见下方归档 |

校验覆盖 255 份 YAML 和 783 个原实验条目；52 个归档文件及 1,630 份恢复记录的 SHA 均通过。记录审计阻断项为 0，相对路径与 Markdown 章节锚点错误为 0，`git diff --check` 通过。

本轮未执行模型精度/性能测量，不改变已有精度分数、性能数值、保留/回退决定、失败结论或验收状态。远端原件和既有 `history/` 保持原样。

## AREX-2 身份为何冲突

[原案例](../models/AREX-2/ppu/20261124-arex2-ppu166-noprefix-prof-opt/README.md)的 baseline 与 acceptance 都记录 PPU-166、TP1、PPU4；baseline 的启动命令和第一轮实验也对应单卡。optimize 的 `identity.topology` 后来被改成一段历程，混入 PPU-166 TP2 和 PPU-167 交付环境，而 `identity.host`、`baseline_id` 仍是原值。

修正以原 baseline/acceptance 身份及实验正文为依据，不选择后来的部署去覆盖早期基线：

| 原实验范围 | 本轮保留方式 |
|---|---|
| PPU-166 TP1 baseline、fc-001、op-001 | 仍归原单卡 anchor，原数值与失败/回退决定不变 |
| PPU-166 TP2、fc-002/003 | 保留原部署比较和按用户要求交付的决定；明确不是同拓扑软件验收 |
| fc-004：PPU-166 复现 → PPU-167 TP2 验证/打包 | 保留全部原实验正文、payload、候选与决定，明确各阶段 Host 范围 |

仅将 optimize 的 `identity.topology` 恢复为原 anchor 的准确描述；旧字段全文、依据和接续要求写入 `record_identity_review`。原 `current`、实验、指标、决策、payload 和 `acceptance=not_run` 不变。补齐原先缺少的 fc-001、op-001、fc-004 文档链接。

这份历史记录仍包含跨拓扑研究历程。未来接续实际运行时，先确认 Host、拓扑和 anchor，再创建对应案例；不能把原 TP1 身份或 gate 绑定到 TP2 / PPU-167。现有汇总不足以补造新的 TP2 或 PPU-167 anchor baseline。

## 归档方式与证据

归档根：[`.cache/model-record-archives/20261201-record-audit-01`](../.cache/model-record-archives/20261201-record-audit-01)。这是本机工作区中的归档，沿用项目既有本地记录归档位置；被 Git 忽略，需要随本机工作区备份保留。

| 产物 | 内容 |
|---|---|
| [迁移清单](../.cache/model-record-archives/20261201-record-audit-01/migration-manifest.json) · [SHA](../.cache/model-record-archives/20261201-record-audit-01/migration-manifest.json.sha256) | 52 个文件的原绝对/相对路径、归档位置、大小、SHA、原 mtime、权限与迁移状态 |
| [过程文件压缩包](../.cache/model-record-archives/20261201-record-audit-01/process-artifacts.zip) · [SHA](../.cache/model-record-archives/20261201-record-audit-01/process-artifacts.zip.sha256) | 按原层级保存脚本、JSON、patch、日志及迁移清单；另有 `files/` 可逐项查看 |
| [原模型记录备份](../.cache/model-record-archives/20261201-record-audit-01/before-models.zip) · [SHA](../.cache/model-record-archives/20261201-record-audit-01/before-models.zip.sha256) | 原始 Markdown/YAML 与内嵌逐文件 SHA；原生恢复核验使用独立的 `restore-verification/` |
| [文档修改前指纹](../.cache/model-record-archives/20261201-record-audit-01/documents-before-manifest.json) | 用于核对本轮变更边界、原实验正文及 history 完整性 |
| [引用扫描](../.cache/model-record-archives/20261201-record-audit-01/references-before.json) · [链接改动](../.cache/model-record-archives/20261201-record-audit-01/link-changes.json) | 区分实际本地文件引用、远端历史路径和仅同名的其他实现 |
| [xing4 保留说明](../.cache/model-record-archives/20261201-record-audit-01/retained-history-dependency.json) | 原位置、备份位置与 SHA，未删除原件或改写 history |
| [同期更新差异](../.cache/model-record-archives/20261201-record-audit-01/concurrent-record-updates.json) | GLM5.4 在本轮编辑计划之外新增 F1/F2 报告与实验条目、更新描述和下一步；单独留存，未被旧备份覆盖 |
| [校验摘要](../.cache/model-record-archives/20261201-record-audit-01/verification.json) | 归档、恢复、语义差量、原始报告、history 与审计结果 |

归档过程中观察到 GLM5.4 记录的同期增补：F1/F2 报告、exp-016 计划及相关描述/下一步。其原文、SHA 和结构化差异单独保存；本轮保留这些更新，不对其新实验结论作重新验收。语义核验将这些已观察到的外部差异与本轮维护改动分别列出。

迁移前未检出匹配这些本地案例路径的运行进程或已打开文件，文件 SHA/mtime 在核对期间稳定；GLM5.4 路线整理聊天为 idle。这里只证明本地文件的迁移条件，不据此推断远端服务状态。

迁移先复制、逐文件校验，再封装并核验 ZIP，更新导航后才移除精确匹配的旧本地文件。只移除已空的直接父目录。未扩大过程文件白名单，也未调整审计器规则。

三个案例的 `optimize/state.yml` 增加 `local_process_artifact_archive`，案例/阶段 README 提供归档导航。GLM5.4 的三个本地契约/计划指针改到归档副本，旧引用值完整保留。原测量报告和其 SHA 不变，历史命令、内嵌远端路径保留原文；其他旧相对路径可用迁移清单精确映射，不能将同名远端文件视为已验证副本。

## 保留项和恢复

[xing4 历史复现文档](../models/xing4/ppu/optimize/history/reproduction.md)仍通过原相对链接读取 JSON。按用户保护 history 的要求，本轮保留此文件及其原路径；记录审计继续报告 1 个既有过程材料告警。它不是新增白名单或永久豁免。

AREX-2、BGE-reranker 的继承远端工作根仍会产生提示：若以后创建新的远端案例目录，必须另行确认。本轮没有产生远端写入，不追改既有授权记录。

恢复时先核验对应 `.sha256`，再按清单核对每个文件；优先恢复到新的检查目录，确认目标原位置没有新修改后再决定是否回填。模型记录使用 `scripts/case_records.py restore`，过程文件从 ZIP 或 `files/` 按原相对路径恢复。禁止直接覆盖活跃案例，也不要直接运行归档中的历史启动/停止脚本。

上轮文档检查发现的 26 处本机不可访问历史绝对路径仍保持原样；本次归档的是另外 52 个确实存在的本地文件，不能把它当作这些历史路径已恢复的证明。

后续按用户要求完成[26 处历史路径核对](historical-artifact-path-review-20261201.md)：2 处完整副本已核验，2 处仅恢复已核验组件，22 处未找到可确认副本。上文保留本轮审计时的原统计；恢复情况与查找范围以该后续报告为准，原实验结论未改。

## 分批提交的补充核对

2026-12-01 再次核对未提交内容：公共 FlagEval 芯片规范、提交校验、精度 Skill 和回归测试单独提交；本报告、AREX-2 的审计导航及历史路径限制说明作为公共记录维护提交。报告中的 GLM5.4 归档统计保留当时事实，不引入其模型目录、实验正文或新的验收结论。MiniCPM5、Qwen4、GLM5.4 的模型文件与新增专属索引继续暂缓提交。

Qwen3.8 的 `analysis/op-004f/gate_ulp_aware.py` 是既有报告直接引用的历史数值检查器，按原 SHA 纳入历史分析材料，便于复核；不提升为公共评测工具，不修改其算法或既有数值结论。

其余 Qwen3.8 的临时命令、调试/源码快照、GPQA 运行配置和原始过程汇总共 55 个文件，以及根目录 `acceptance.py/` 的 13 个旧脚本/示例副本，继续保留本机原位置，不作为维护版公共实现提交。另将它们、上述历史检查器及旧 README 共 70 个原文件逐 SHA 复制至[补核原件归档](../.cache/commit-recheck-20261201-01/originals/)，[完整清单](../.cache/commit-recheck-20261201-01/local-originals-manifest.json)保留原路径、大小、SHA 和副本位置；原件未删除、未执行。旧工具目录只提交[维护入口说明](../acceptance.py/README.md)。这是本地留存，不代表模型测试通过，也不代表这些外部原件已经随 Git 分发。
