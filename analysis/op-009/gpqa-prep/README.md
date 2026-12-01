# op-009B：GPQA 198 正式精度 · 准备阶段（不碰服务）

状态：**prepared / blocked-on-approval**。日期：2026-11-26。Host：mx-60，优化容器 `qwen3.8-flash-opt-20261123`，服务 `127.0.0.1:18080`。
本轮只做只读确认、契约/配置冻结与预检；**未重启服务、未切 prefix cache、未发大规模请求**（另一子 Agent 正在同一服务上跑 16K/64K 性能测量）。
评测正式运行需要的动作全部列在 §7「待批准清单」。

## 1. 结论摘要

| 项 | 结果 |
|---|---|
| 数据/任务 | ✅ 评测镜像内已内置并可离线解析：`Idavidrein/gpqa` / `gpqa_diamond` / `train`，198 题，revision `content-sha256:167548b01bcfd7d38d0eb80bb01bd1e6dded4d3aa14b41a4bdba0beb5423dadc` |
| 参考协议（198 行 requests） | ❌ 项目内/远端均**未找到**已冻结的 GPQA reference protocol 资产；按 op-008 的教训**不发明** protocol，改走默认 `gpqa_diamond_generative_cot` 任务路径（§3.3） |
| 冻结契约/配置 | ✅ `configs/contract.json`（schema 3，threshold 0.88 已冻结）+ `configs/llm_config.json`（c2 / max_gen_toks 62000）+ reduced 备选 + parallel 模板 |
| 服务 manifest | ⚠️ 当前实例已实测记录（prefix **off**）；GPQA 计划态 manifest（prefix **on**）为 plan，重启后需实测替换 4 个字段（§5） |
| preflight | ⚠️ 诚实 preflight 在 prefix-cache 门禁按预期失败（当前服务 prefix off）；**plumbing dry-run 全链路 PASS**（contract/config/provenance/evaluator/probe_service） |
| 服务可达性 | ✅ 评测容器 `--network host` 内 `/v1/models` 探测通过（dry-run 的 probe_service 即此调用） |
| 预算 | c2/62000 ≈ **10–16 h**；reduced c8/32768 ≈ **2.5–4 h**（§8） |

## 2. 规范与工具确认（只读）

- `evaluation/README.md`（正式精度）、`evaluation/accuracy/README.md`、`skills/inference-accuracy-evaluation/SKILL.md` 已通读。
- `formal_accuracy.py --help` 实测参数：`--config`、`--contract`、`--service-manifest`、`--evaluation-inspect`、`--preflight-only`、`--capture-provenance <path>`、`--finalize-run <dir>`。**没有** `--threshold`/`--metric` 之类命令行覆盖；阈值只能来自契约。
- 精度服务必须 prefix cache ON（`--enable-prefix-caching`，移除 `--no-enable-prefix-caching`），manifest 需 `launch_config.enable_prefix_caching=true` + 显式 launch flag + `performance_context.prefix_cache_state` + 非空 `cache_preparation`。

### 2.1 runner SHA 关系

| 文件 | SHA-256 | 角色 |
|---|---|---|
| `test/Accuracy_test/llmrun.py` | `82cf6e8304cb6f9eb8ca48fe4055f6bbb2054a7b6a90d56de3d6b7a08e90c61e` | **正式原始 runner**；与 `acceptance.RUNNER_SHA256` 及 `test/IMPORT_MANIFEST.md` 一致；`formal_accuracy.py` 加载前强校验 |
| `evaluation/accuracy/llmrun.py` | `cacc08baafb594a9da2d19bd4bbb62048d91cad0bd3257f4ebb20ffd7354849b` | 维护版辅助 runner，非默认正式实现；与原始件不要求字节一致，正式 wrapper 记录实际调用的原始 SHA |
| `evaluation/accuracy/llmrun_parallel.py` | 仅显式分片/多服务时使用 | 不自动签发单服务正式 gate |

### 2.2 评测镜像与解释器（实测）

| 项 | 实测值 |
|---|---|
| 镜像 | `harbor.baai.ac.cn/flageval/flageval-llmeval:v1` |
| image ID | `sha256:1396e5d63553530425db81ebf9a724aa98dc2e11aaf2e677c908f991a9cb7ce3`（与上游记录一致） |
| entrypoint | `tail -f /dev/null`（需显式 `--entrypoint` 覆盖） |
| python / lm_eval | Python 3.10.20；**lm_eval 0.4.8**（`/app/lm_eval`），datasets 版本随镜像 |
| 任务注册 | `gpqa_diamond_generative_cot` 已注册（7636 个任务；离线可解析，无需联网） |
| 数据缓存 | 镜像内 `/root/.cache/huggingface/datasets/Idavidrein___gpqa/gpqa_diamond/0.0.0/633f5ee8...`（2.6 GB），`HF_DATASETS_OFFLINE`/`HF_HUB_OFFLINE` 下可用 |

> ⚠️ 契约/解析器注释按 lm-eval v0.4.9 编写，镜像实际是 **0.4.8**。本轮 `--capture-provenance` 在该镜像内成功完成（task_config/raw_doc/eval_doc 指纹齐全），说明本次用到的 ConfigurableTask 接口可用；上游 op-008 也记录该镜像实际为 0.4.8。正式签发自带 `verify_result_provenance` 会再次核对原生 results 结构，若 0.4.8 结构有差异会在开跑后立刻暴露（不会静默通过）。

### 2.3 网络与容器

- 评测容器以 `--network host` + `-v /public-flash:/public-flash` 运行，容器内直接访问 `http://127.0.0.1:18080`；dry-run preflight 的 `probe_service` 已证明可达。
- 容器名：`qwen38-gpqa-eval-prep`（image ID 见上）；`evidence/evaluator.inspect.json` 为对**该精确容器**的 `docker inspect`。

## 3. 数据与 reference protocol 检索

### 3.1 默认任务数据（已验证）

- `dataset_path=Idavidrein/gpqa`、`dataset_name=gpqa_diamond`、`dataset_split=train`、`expected_samples=198`。
- provenance：`evidence/task-provenance.json`（SHA `4eb40d887cda4f006cdf879b1286feb98ab559a86ab88393d84d3ffed55ee6eb`），
  `dataset_revision=content-sha256:167548b01bcfd7d38d0eb80bb01bd1e6dded4d3aa14b41a4bdba0beb5423dadc`。
- 完全离线可解析（镜像内数据），**评测时不会联网失败**。

### 3.2 上游适配记录（阈值冻结依据）

`/Users/baai/Documents/ChatGPT/新模型适配/models/Qwen3.8-Flash-Next/metax/frameworks/vllm-plugin-fl/acceptance/accuracy-gpqa-100k.md`
（SHA `b65de0922e27155a796efd30657c38f7a71d1486597d9075f5138b55de02804f`）：
GPQA full198、xhigh thinking、单题 96000 上限、并发 2，strict-match **183/198 = 0.9242424242424242**，预先约定 **≥0.88**。
上游原生运行数据（本次耗时/截断估算的依据，只读）：
`/public-flash/jinghao/qwen3.8-flash/04-runs/gpqa-full198-c2-100k-20261024/`
- samples：`.../samples_gpqa_diamond_generative_cot_2026-10-25T04-26-56.121843.jsonl`（198 unique / 396 filter 行）
- completion tokens：sum **2,517,969**，mean 12,717 / median 3,962 / p90 39,789 / p95 56,045 / max 96,000
- prompt tokens：mean 403 / max 2,933；上游 1 题 timeout（计错）
- 墙钟：2026-10-24 12:24 起跑 → 2026-10-25 04:26 出 samples ≈ **16 h 02 m**（c2；mx-101 100K 服务）

### 3.3 reference protocol（198 行 requests）结论：**不存在，不发明**

已检索（全部只读）：
- 本项目仓库：`grep -rn reference_protocol` 仅命中工具实现与文档（无协议目录）；`evaluation/accuracy/README.md §用户明确选择已有 GPQA 参考请求协议` 为使用规范。
- 本地其他项目：`/Users/baai/Documents/ChatGPT/{新模型适配,skills-hub,...}` 下无 `parameters.json` / `requests*.jsonl` / 198 行 JSONL。
- 远端 `/public-flash/jinghao/` 候选：`qwen3.8-flash/04-runs/gpqa-full198-c2-100k-20261024`、`gpqa-full198-c8-...`、`gpqa-full198-c64-mx103-20261102`（原生 results/samples，无 protocol 目录）；`x41-gpqa002-full/04-runs/*gpqa198*`（samples，无 protocol）；`deepseekV4.1/04-runs/v41-gpqa-diamond-c32-v1-20261105`。均为原生运行产物，不含 198 行 `{index,gold,request}` 协议目录。

**决定**：按默认任务路径执行（`model_type=openai-chat-completions`，`apply_chat_template=true`，`gen_kwargs` 显式冻结）。
不把历史 samples 反推成 protocol（samples 只有 resps/doc，没有完整 request 与 parameters 的同源冻结），也不改名冒称默认任务（op-008 教训：默认 GPQA198/C64/strict≥0.8 时不发明 reference_protocol）。
如主 Agent 确有用户授权的协议源，需提供 5 个资产（manifest/requests/parameters/implementation + 授权原文），届时契约改走 `reference_protocol` 分支并重新 capture provenance。

## 4. 冻结契约与配置（本轮产物）

| 文件 | 要点 |
|---|---|
| `configs/contract.json` | schema 3；task `gpqa_diamond_generative_cot`；metric `exact_match,strict-match`；expected_samples 198 / doc ids 0..197；**threshold 0.88**（来源与原文写入 `threshold_source`）；`allow_timeouts_policy`；`scenario_id=op-009B-gpqa198-formal-c2-62000`；dataset_revision + provenance 引用 |
| `configs/llm_config.json` | 正式：c2、`max_gen_toks=62000`、timeout 21600、retries 0、seed 42、gen_kwargs `temperature=1,top_p=0.95,top_k=20,enable_thinking=True,reasoning_effort=xhigh`、offline、镜像内数据集缓存路径 |
| `configs/llm_config.reduced.json` | **预算受限备选（reduced）**：c8、`max_gen_toks=32768`、timeout 10800。**不是**冻结正式契约：生成预算变了，若采用必须重新 capture provenance + 另行冻结契约，并在记录中标注 reduced |
| `configs/llm_parallel_config.json` | 显式分片/多服务模板，**默认不用**（不自动签发单服务正式 gate） |

> 关键调整：本机 `max_model_len=65536`，上游 96000 单题上限**物理不可用**（prompt max 2933 + 96000 > 65536）。
> 取 `max_gen_toks=62000`（2933+62000=64933 ≤ 65536）。按上游 198 题分布：`completion_tokens ≥ 62000` 的有 **6/198（3.0%）**，受影响 token 量仅约 5%（总 completion 2.52M → 约 2.39M）。
> 因此截断风险可控，但**必须在最终记录中披露为「生成预算缩减」**，不能声称与上游 96000 完全同配置。

契约可直接被工具校验：`acceptance.validate_contract(contract)` 在评测容器内通过（`contract OK`）。各文件 SHA 见 `evidence/SHA256SUMS.txt`。

## 5. 服务身份与 manifest

### 5.1 当前实例（prefix OFF，性能策略；仅记录，不用于精度）

实测（`evidence/runtime-evidence.json`，SHA `a9c6001fade7eeb883c89d6f54be0c8da9a3387d916f3a019be8430d6ee7fe1b`）：

- container id `092f79844750711d6ed758da99a60a9e865b53a7d01ef609e92a7cdfe0ec2cc6`，image `sha256:75792e8211f2be25e1435a5a3f5619cdbf91137842aa472d9b4f1e0fa7499de0`
- api pid `3684423`，start_ticks `859970702`（实例在 perf 测量期间重启过；pid 会变，必须以重启后实测为准）
- 当前 argv（节选）：`... --max-model-len 65536 --max-num-seqs 64 --max-num-batched-tokens 8192 --kv-cache-memory-bytes 10737418240 --mamba-cache-mode align --compilation-config {...FULL_DECODE_ONLY...} --reasoning-parser qwen3 --no-enable-prefix-caching --port 18080`
- 环境：`VLLM_FL_USE_FLAGGEMS_VLLM=1`、`VLLM_USE_V2_MODEL_RUNNER=1`、`HF_HUB_OFFLINE=1`，native 路径 `PREFILL_NATIVE=1 / FUSED_PREP=1 / COMPACT_KV=1 / CAP=4096 / BITMAP=bt / SPARSE_COPY=1 / COPY_FUSED=1 / FUSE_GATE=1 / MIN_ROWS=1280`、`BN=16 / WARPS=2`
- GPU：MetaX C550 ×8（device ids 0–7），driver 3.8.1，MACA 3.7.1.5

### 5.2 三个 manifest 文件（避免把计划当证据）

| 文件 | 状态 | 用途 |
|---|---|---|
| `configs/service-manifest.current-observed.json` | 实测但 prefix **off**、`model_sha256` 全 0 占位 | 记录重启前生产实例，仅审计用；**不得**签发 gate |
| `configs/service-manifest.json` | **计划态**（prefix ON 的 launch_args；`service_instance_id/api_pid/model_sha256` 待实测） | 重启后按 §7 流程实测替换后成为正式 manifest |
| `configs/service-manifest.dryrun-plumbing.json` | 占位身份，明确标注 DRY-RUN | 仅用于验证 preflight 管道；**不得**签发 gate/run-record |

### 5.3 身份哈希口径

`*_sha256` 字段 = 对应证据清单文件的 SHA-256（与既有正式 gate manifest 约定一致）；文件内部另有 `content_sha256`（排序后的 `(path,sha256)` 列表指纹）。
已实测：vLLM 树（3295 文件）、vllm-plugin-FL/vllm_fl 树（304）、FlagGems 树（7265）、FlagGems-vllm 树（1249）、tokenizer/config 清单、运行时证据。
**未实测**：`model_sha256` —— 模型目录 671 GB（131 个 safetensors，360 GB 权重），哈希需读取全部权重并经 NFS，会与同服务上并行的 16K/64K 性能测量争 I/O。按本轮约束留到开跑窗口内实测（`evidence/model-manifest.pending.json` 已列出全部文件与尺寸）。

### 5.4 prefix cache 语义注意

当前生产默认 `--no-enable-prefix-caching`；vLLM 启动日志明确 `Mamba cache mode is set to 'none' when prefix caching is disabled`。
切到 `--enable-prefix-caching` 后，`--mamba-cache-mode align` 才会实际生效，**这是精度/性能两种服务状态的真实差异**。
重启后必须重新读取非默认参数（`enable_prefix_caching=True`、`mamba_cache_mode=align`）并记录 `prefix_cache_state=cold`（不预热）。
另注意：精度 ON → 性能 OFF 的状态转换属于 `acceptance.py performance-bind` 专用流程，本轮不做。

## 6. 预检结果（不重启服务）

| 检查 | 命令 | 结果 |
|---|---|---|
| 诚实 preflight（当前 prefix-off manifest） | `formal_accuracy.py ... --preflight-only` | ❌ **预期失败**：`FAIL: accuracy evaluation requires enabled prefix cache, explicit launch flag and runtime state`（`evidence/preflight-current-noprefix.log`，exit 1）。**不因此重启服务** |
| plumbing dry-run（计划态 prefix-on manifest，占位身份） | 同上，换 `service-manifest.dryrun-plumbing.json` | ✅ `Preflight passed; no evaluation was started`（`evidence/preflight-dryrun-plumbing.log`，exit 0）。说明 contract/config/provenance/evaluator image/服务可达性全部就绪，唯一缺口是真实 prefix-on 实例 |
| `/v1/models` | curl / probe_service | ✅ 200，`Qwen3.8-Flash-Next`，`max_model_len=65536` |
| 单条短 chat 探测 | `evidence/probe-chat.json` | ✅ 200，`finish_reason=stop`；usage `completion_tokens=35` 且 `completion_tokens_details.reasoning_tokens=31`；message 含 **`reasoning`** 字段（不是 `reasoning_content`），`content="\n\n4"`；`enable_thinking=true`、`reasoning_effort=xhigh`、`seed` 均被接受 → qwen3 parser 与 strict-match 从 content 取答案的路径兼容 |
| 数据集离线解析 | capture-provenance（无模型请求） | ✅ 离线命中镜像内缓存 |
| 评测容器 inspect | `evidence/evaluator.inspect.json` | ✅ image tag = 规定镜像，image ID `sha256:1396e5...` |

## 7. 待批准动作清单（本轮一律未执行）

1. **等待 16K/64K 性能测量结束**（另一子 Agent），确认窗口独占。
2. **重启 18080 服务到 prefix-on**：同一容器、同一 argv/env，仅把 `--no-enable-prefix-caching` 换成 `--enable-prefix-caching`。预计启动 ~1–2 min（含 graph capture 11/11）。
3. 重启后实测重写 `configs/service-manifest.json`：`service_instance_id`、`api_pid`/start_ticks、`model_sha256`（model manifest 全量哈希，预计 10–20 min，NFS 独占窗口）、`launch_args`（/proc 实测）、`prefix_cache_state=cold`、`cache_preparation`。同时核对 `enable_prefix_caching=True` 与 mamba cache mode。
4. 跑 `--preflight-only`（必须 PASS），保存日志。
5. 启动全量 198 题（c2/62000）：评测容器内 `formal_accuracy.py` 不带 `--preflight-only`；预计 **10–16 h**（§8），全程只需一个观察者按事件观察（进度取日志/逐题 cache），不并发压服务。
6. 完成后 `acceptance.py issue` 签发 schema 3 gate，并用 `acceptance.py check` 对同一 manifest 复验；随后（如需要）按 `performance-bind` 回性能态。
7. 预算受限备选（仅当明确接受 reduced 口径）：c8/32768，预计 2.5–4 h；必须另跑 provenance + 另立契约并把 `reduced` 写进记录，不得冒称正式 full-budget 结果。

执行命令（批准后照抄，路径已固定）：

```bash
CASE=/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-009/gpqa-prep
# 1) 服务重启（prefix-on；由主 Agent/用户执行）
docker exec -d qwen3.8-flash-opt-20261123 bash -lc '<same argv/env as current, only --enable-prefix-caching>'
# 2) 实测 manifest 后 preflight
docker exec -w $CASE/stage qwen38-gpqa-eval-prep python3 evaluation/accuracy/formal_accuracy.py \
  --config $CASE/configs/llm_config.json --contract $CASE/configs/contract.json \
  --service-manifest $CASE/configs/service-manifest.json \
  --evaluation-inspect $CASE/evidence/evaluator.inspect.json --preflight-only
# 3) 全量
docker exec -w $CASE/stage qwen38-gpqa-eval-prep python3 evaluation/accuracy/formal_accuracy.py \
  --config $CASE/configs/llm_config.json --contract $CASE/configs/contract.json \
  --service-manifest $CASE/configs/service-manifest.json \
  --evaluation-inspect $CASE/evidence/evaluator.inspect.json
# 4) 签发 + 复验
docker exec -w $CASE/stage qwen38-gpqa-eval-prep python3 evaluation/accuracy/acceptance.py issue \
  --run-record <run-dir>/run-record.json --output $CASE/gate/accuracy-gate.json
```

## 8. 预算估算

依据：上游 198 题实际 completion token 分布（sum 2.52M）+ 本 case 实测 decode 并发模型
`TPOT ≈ 25.7 + 2.14·c` ms（op-007 并发扫描，c1 24.68 / c64 154.52）→ 每流速率 `1000/TPOT` tok/s。

| 档位 | 配置 | 估算 token 量 | 估算墙钟 | 说明 |
|---|---|---|---|---|
| 正式 | c2 / max_gen_toks 62000 | ≈2.39M（截断后） | **10–16 h** | 理论 `2.39M/(2×33.3)≈10 h`；上游 mx-101 同规模实测 16 h，取 10–16 h，按 16 h 预留 |
| Reduced | c8 / max_gen_toks 32768 | ≈1.95M | **2.5–4 h** | 理论 `1.95M/(8×23.4)≈2.9 h`；c8 长上下文有排队/抢占风险，按 4 h 预留 |

两档都额外需要：服务启动+graph capture ~2 min、manifest 实测（含 model 哈希）10–20 min、preflight ~2 min、结果校验/签发 ~10 min。
官方 198 题不使用并行 runner（Skill 要求）；超时策略沿用原生（`allow_timeouts=true`，timeout 计错保留在分母）。

## 9. 风险与未完成项

1. **lm-eval 0.4.8 vs 解析器 0.4.9**：provenance 已成功，但原生 results/samples 结构需在开跑后由 `verify_result_provenance` 实测确认；若结构不符会立即失败（需按 README 的 `--finalize-run`/适配路径处理，不改分数）。
2. **生成预算缩减**（96000 → 62000）：6/198 题触顶；最终记录必须披露，不得与上游记为完全同配置。
3. **prefix-on 会影响性能状态**（mamba cache mode、KV 复用），这正是精度/性能分离流程要求；重启窗口需等性能测量结束，属于待批准动作。
4. `model_sha256` 未测（见 §5.3），是 manifest 目前唯一未实测的身份字段。
5. 本轮未做：服务重启、prefix 切换、全量/分片评测、gate 签发、performance-bind。

## 10. 产物清单

```
analysis/op-009/gpqa-prep/
├── README.md                              # 本文件
├── configs/
│   ├── contract.json                      # 冻结契约（threshold 0.88）
│   ├── llm_config.json                    # 正式 c2/62000
│   ├── llm_config.reduced.json            # 预算受限 c8/32768（reduced 口径）
│   ├── llm_parallel_config.json           # 分片模板（默认不用）
│   ├── service-manifest.json              # 计划态 prefix-ON manifest
│   ├── service-manifest.current-observed.json
│   └── service-manifest.dryrun-plumbing.json
└── evidence/
    ├── evaluator.inspect.json             # 评测容器 inspect
    ├── task-provenance.json               # 198 题 provenance（离线）
    ├── tokenizer-manifest.json
    ├── model-manifest.pending.json        # 671GB 模型文件清单（哈希待实测）
    ├── vllm-tree-manifest.json / vllm_fl-tree-manifest.json
    ├── flag_gems-tree-manifest.json / flaggems_vllm-tree-manifest.json
    ├── runtime-evidence.json              # 当前实例 argv/env/GPU/health/models
    ├── probe-chat.json                    # 单条短 chat 探测（reasoning 格式）
    ├── preflight-current-noprefix.log     # 诚实 preflight（预期失败）
    ├── preflight-dryrun-plumbing.log      # plumbing dry-run（PASS）
    ├── identity-map.json
    └── SHA256SUMS.txt
```
