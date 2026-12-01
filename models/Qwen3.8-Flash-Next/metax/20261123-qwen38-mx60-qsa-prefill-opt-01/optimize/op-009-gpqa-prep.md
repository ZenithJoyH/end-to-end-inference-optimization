# op-009B：GPQA 198 正式精度 · 准备阶段（不碰服务）

状态：**prepared / blocked-on-approval**。日期：2026-11-26。执行子 Agent（准备阶段专用）。
范围：只读确认 + 契约/配置冻结 + 预检。**未重启服务、未切 prefix cache、未发大规模请求**（同服务上另一子 Agent 正在跑 16K/64K 性能测量）。

远端产物：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-009/gpqa-prep/`（完整说明见其 `README.md`，SHA 清单见 `evidence/SHA256SUMS.txt`）。
本地镜像：`analysis/op-009/gpqa-prep/`（README + configs）。

## 结论（5 行）

1. **数据/协议资产**：数据齐 —— 评测镜像内已内置离线缓存 `Idavidrein/gpqa/gpqa_diamond/train` 198 题，provenance `4eb40d88…e6eb`，dataset_revision `content-sha256:167548b0…3dadc`；runner 原始件 `test/Accuracy_test/llmrun.py` SHA `82cf6e83…c61e`（= `acceptance.RUNNER_SHA256` = `test/IMPORT_MANIFEST.md`）。**198 行 GPQA reference protocol 资产不存在**：仓库/本地其他项目/远端 `/public-flash/jinghao`（qwen3.8-flash 04-runs、x41-gpqa002-full、deepseekV4.1）均无 `{index,gold,request}`+parameters+implementation 的同源目录，故不发明 protocol，走默认 `gpqa_diamond_generative_cot` 任务路径。
2. **contract/manifest 就绪**：`configs/contract.json`（schema 3，metric `exact_match,strict-match`，threshold **0.88** 冻结，来源=上游 `accuracy-gpqa-100k.md` 183/198=0.9242 且预先约定 ≥0.88）通过 `acceptance.validate_contract`；正式 config c2/**max_gen_toks 62000**（本机 `max_model_len=65536`，上游 96000 物理不可用；6/198 题触顶需披露），另备 reduced c8/32768 与 parallel 模板。service-manifest 为 **prefix-ON 计划态**（当前实测实例记录在 `.current-observed.json`，重启后需实测替换 instance_id/pid/model_sha256/cache_state）。
3. **预检结果与阻塞**：诚实 `--preflight-only` 在 prefix-cache 门禁**按预期失败**（当前生产 prefix off，不为此重启）；plumbing dry-run（占位身份）`Preflight passed`，证明 contract/config/provenance/镜像 image ID `sha256:1396e5…`/容器内 `/v1/models` 可达全部就绪。单条短 chat 探测通过：qwen3 parser 返回 **`reasoning`** 字段（非 reasoning_content）+ `content="\n\n4"` + `reasoning_tokens=31`，`enable_thinking`/`reasoning_effort=xhigh` 被接受。唯一阻塞＝**需批准的 prefix-on 服务重启**；另 lm-eval 实测 **0.4.8**（解析器注释按 0.4.9），开跑后由 `verify_result_provenance` 立即暴露结构差异，不会静默通过。
4. **两档预算预计耗时**：正式 c2/62000 ≈ **10–16 h**（上游 198 题 completion 合计 2.52M tok、c2 实测 16h02m；理论 2.39M/(2×33.3 tok/s)≈10h）；reduced c8/32768 ≈ **2.5–4 h**（≈1.95M tok，理论 2.9h）。另加 manifest 实测（含 model 全量哈希）10–20 min、启动 2 min、签发 10 min。
5. **需要批准的动作**：①等 16K/64K 性能测量结束并独占窗口；②同容器同 argv/env 仅把 `--no-enable-prefix-caching` 换成 `--enable-prefix-caching` 重启 18080（会改变 mamba cache mode：关闭时被强制 none）；③重启后实测 manifest（含 671 GB 模型权重哈希，NFS 独占，避免与性能测量争 I/O）；④`--preflight-only` 必须 PASS；⑤跑全量 198（c2/62000，10–16h，单观察者）；⑥`acceptance.py issue` + `check` 签发绑定 gate。备选 reduced 需另跑 provenance+另立契约并标注 reduced。

## 证据位置

| 内容 | 路径（远端 gpqa-prep/） |
|---|---|
| 完整 README（含命令、估算、风险） | `README.md` |
| 契约 / 配置 | `configs/contract.json` `8bc859c2…7cfc`；`configs/llm_config.json`；`.reduced.json`；`.parallel_config.json` |
| manifest | `configs/service-manifest.json` `be381b44…188d`（计划态）；`.current-observed.json`；`.dryrun-plumbing.json` |
| 数据 provenance | `evidence/task-provenance.json` `4eb40d88…e6eb`（离线解析成功） |
| 评测容器 | `evidence/evaluator.inspect.json` `62c03aa8…96bf`（image ID `sha256:1396e5d6…`） |
| 运行时身份 | `evidence/runtime-evidence.json` `a9c6001f…fe1b`（argv/env/GPU/health/models） |
| 短探测 | `evidence/probe-chat.json` |
| preflight | `evidence/preflight-current-noprefix.log`（预期 FAIL）；`evidence/preflight-dryrun-plumbing.log`（PASS） |
| 树清单 | `evidence/{vllm,vllm_fl,flag_gems,flaggems_vllm}-tree-manifest.json`、`tokenizer-manifest.json`、`model-manifest.pending.json` |

## 本轮未做 / 后续

- 未重启服务、未切 prefix cache、未跑评测、未签发 gate、未做 performance-bind。
- 观察：perf 子 Agent 在 10:09 前后重启过服务（pid 2979579 → 3684423），本轮以重启后实测实例记录 manifest；正式 manifest 仍须在 **GPQA 专用 prefix-on 重启后**重测。
- 下一步触发条件：主 Agent 批准 §5 清单并给出独占窗口 → 重启 prefix-on → 实测 manifest → preflight PASS → 全量 198 → 签发 schema 3 gate。
