# 精度工具

实际评测由 [推理精度评测技能](../../skills/inference-accuracy-evaluation/SKILL.md)编排。短评测使用前台进度，长评测按[项目观察规则](../../docs/agent-execution.md#按事件观察)复用一个观察者，按用户约定和可核验的状态变化更新，终态关闭专用监控。

当分数低于阈值时，由 [推理精度问题定位技能](../../skills/inference-accuracy-diagnosis/SKILL.md) 消费冻结产物进行定位。输出异常可作为运行问题单独诊断，但不否决已达阈值的精度结论。

正式命令与证据要求统一见 [评测入口](../README.md)。

| 工具 | 职责 |
|---|---|
| `formal_accuracy.py` | 原生评测产物的来源与复核入口 |
| `flageval_api.py` | 提交 FlagEval 平台评测、跟踪进度并回收平台结果 |
| `sample_validation.py` | 唯一 ID、完整集合与可选输出健康观察 |
| `verify_accuracy.py` | 纯分数 `score >= threshold` 比较；不代表服务身份已绑定 |
| `acceptance.py` | 按冻结阈值签发 gate，并核验服务、契约与结果证据 |
| `llmrun.py` | 维护版辅助 runner，复用严格样本检查；非默认正式模型评测实现 |
| `llmrun_parallel.py` | 显式指定多服务/分片时使用；不自动签发单服务正式 gate |
| `score_progress.py` | 阶段计分，仅用于排障 |

原始正式 runner 与导入 SHA 位于 [test/Accuracy_test](../../test/Accuracy_test/README.md)。维护版与原始副本不要求字节一致，正式 wrapper 记录它实际调用的原始 SHA。

既有原生精度契约为一个 `metric` 冻结数值型 `threshold`。FlagEval 契约按数据集冻结阈值与样本数。两种方式都在评测前冻结，等于阈值时通过。
配置中的 `allow_timeouts` 仅为兼容原 runner 保留，取值 `true` 或 `false` 都不影响正式 gate；本项目示例使用 `true` 以避免原始执行层提前拦截超时样本。无论该字段取值如何，正式 gate 都要求 timeout=0：任何 timeout、无响应或 HTTP/传输错误样本都会把 run 判为 `incomplete`，拒绝签发 gate，而不是按幸存样本的分数通过。

服务端精度评测必须开启 prefix cache，具体配置与切换流程见下节。历史原生 runner 每次启动采用独立 UUID 响应缓存。Ctrl+C 取消会清理该次评测及计分子进程并向上传播，并行入口同时取消当前分片。FlagEval API 的响应缓存复用规则见下节。

既有原生 gate 先重建分母再比较分数：samples 必须覆盖冻结的完整唯一 sample 集合，逐题要求非空回答、无 timeout 标记（含 `<TIMEOUT>`）、无 HTTP/传输错误、`finish_reason` 为 `stop`/`eos` 或未记录、无显式截断/乱码。任一项不满足即判 `incomplete`，不签发 gate；`acceptance.py issue` 会写 `kind=accuracy_gate_incomplete`、`passed=false` 的拒绝回执并以退出码 2 结束。原生 samples 暴露逐样本 metric（如 `exact_match`）时，还会用其重建分母与总和：分母必须等于冻结的 `expected_samples`，重建分数必须与 results JSON 的 metric 一致，否则拒绝。这样 lm-eval 把 timeout 排除出分母得到的 57/59 不会被误当成 198 分母下的通过分数。独立输出健康观察（health observation）仍只作诊断，不改变分数比较；完整性判定直接来自原生 samples 与 results 的 `n-samples.timeout`。

## FlagEval API 评测

模型精度评测统一选择精度 Skill 的 `flageval-api` 模式。提交前请用户确认每个任务的准确 `base_model_name`、`gen_kwargs` 和数据集范围，包括全量或显式样本子集。把确认的数据集 ID 写入 `datasets`，评测子集时按实际范围填写 `doc_ids`。运行端需要 Python 3 及到 FlagEval API 的网络访问，所选 `region` 的评测集群还需要能访问模型服务的 `eval_url`。按精度 Skill 冻结服务身份和其余输入。API 地址由 `FLAGEVAL_BASE_URL` 或子命令前的 `--base-url` 提供。

### 芯片标注（提交必填）

依据 [Auto_Evaluation接口文档1117 的 `EvalInfo.chip` 字段定义](https://jwolpxeehx.feishu.cn/wiki/P3dPwwlzIidK1ekez1KcQhHtnrc)（2026-12-01 核对），芯片名称使用 `厂商-芯片名称` 格式，例如 `Nvidia-H100`。接口省略该字段时默认使用 `Nvidia-H100`，因此本项目所有新提交的每个 `eval_infos[]` 条目必须显式填写 `chip`。仅填厂商、空值或带空白的值会在创建运行目录和网络提交前被拒绝。文档旧示例中仅填厂商的写法不作为命名依据；`region` 表示评测集群，不能代替芯片字段。

文档未提供完整的平台/芯片枚举。下表是项目用于核对已观测硬件的厂商写法与格式示例，并非接口官方型号清单；示例型号只用于说明格式，实际提交必须替换为目标服务的真实型号。厂商匹配不区分大小写。

| 项目平台 | 本地校验接受的厂商写法 | 格式示例 |
|---|---|---|
| `nvidia` | `Nvidia` | `Nvidia-H100` |
| `metax` | `MetaX`、`沐曦` | `MetaX-C550` |
| `ppu` | `T-Head`、`THead`、`平头哥` | `T-Head-ZW810E` |
| `ascend` | `Huawei`、`华为` | `Huawei-Ascend910B` |
| `mthreads` | `MooreThreads`、`MThreads`、`摩尔线程` | `MooreThreads-MTTS4000` |
| `hygon` | `Hygon`、`海光` | `Hygon-DCUK100` |

评测项目服务时，按精度 Skill 在提交中传入 `--service-manifest`，使用现场核验的 `performance_context.platform`、`device_model` 和 `device_ids`，并在案例记录设备观测来源及 SHA。runner 核对标签厂商、完整型号与清单中的平台/型号，以及请求的模型名和服务地址；型号可合并原始设备名称中相邻的完整词元，例如 `Ascend 910B` 对应 `Ascend910B`。型号从设备名称开头或已识别的厂商/平台前缀之后匹配，不接受把 `C550` 截成 `C55`，或单独取后面的显存容量充当型号。不能从 Host、评测集群或历史案例推断型号，缺少硬件事实时先补只读设备观测。清单校验不等于 runner 自动探测硬件。

普通提交带清单时只接受单服务，收据保存清单路径和 SHA，标记 `chip_verification=service_manifest_matched`。API 工具也支持无清单的外部提交，此时仅校验格式，标记 `explicit_label_only`，不能声称芯片已和运行环境核对。所有新提交均记录 `chip_policy_version=1` 和实际提交的 `chip`。旧收据仍可续查与复核，不追填未知芯片、不改写旧请求、分数或结论。

将以下示例保存为用户授权的产物目录中的请求 JSON，按确认的配置替换示例值。`eval_infos` 可包含多项。`eval_model` 是评测任务名和缓存复用标识，`model` 是服务实际暴露的模型名。显式 `datasets` 优先于 `mode` 绑定的数据集。`gen_kwargs` 是逗号分隔的参数字符串，用户确认使用平台默认时显式填写空字符串 `""`。`user_id` 由 runner 固定为整数 `2714`，允许省略。模型服务需要鉴权时，在相应条目填写 `"api_key_env": "MODEL_API_KEY"`，通过运行环境提供值。

```json
{
  "domain": "NLP",
  "region": "bj",
  "mode": "Day0_LLM",
  "user_id": 2714,
  "datasets": ["lm_eval-gpqa_diamond_generative_cot"],
  "eval_infos": [
    {
      "eval_model": "example-candidate-unique-run-id",
      "model": "ExampleModel",
      "base_model_name": "ExampleModel",
      "chip": "Nvidia-H100",
      "eval_url": "https://model.example.com/v1/chat/completions",
      "tokenizer": "example-org/ExampleModel",
      "is_day0": true,
      "num_concurrent": 1,
      "gen_kwargs": "temperature=0,max_gen_toks=1024",
      "cached_only": false
    }
  ]
}
```

```bash
export FLAGEVAL_BASE_URL='https://flageval.example.com'
run_dir='/external/case/flageval-run'

python3 evaluation/accuracy/flageval_api.py submit \
  --config /external/case/flageval-request.json \
  --service-manifest /external/case/service-before.json --run-dir "$run_dir"
python3 evaluation/accuracy/flageval_api.py progress --run-dir "$run_dir"
python3 evaluation/accuracy/flageval_api.py wait \
  --run-dir "$run_dir" --interval 30 --timeout 3600
python3 evaluation/accuracy/flageval_api.py collect --run-dir "$run_dir"
```

| 命令 | 接口和产物 |
|---|---|
| `submit` | `POST /evaluation`，在 `flageval-run.json` 保存脱敏请求、提交状态，以及成功任务的 `request_id`、`batch_id`、`eval_model` 和 `rank`。同一运行目录只提交一次。 |
| `progress` / `wait` | `POST /evaluation_progress`，保存各任务最新的 `progress-<request_id>.json`。`progress` 查询一次。`wait` 按间隔跟踪至终态，暂时的网络或服务错误在同一预算内重试，到达本地超时以退出码 `124` 结束。 |
| `collect` | 对成功结束的任务调用 `POST /evaldiffs`，在 `evaldiffs-<request_id>.json` 保存平台结果，摘要保留数据集分数和样本、缓存计数。结果缺项时保留已返回的分数，并将该响应写入 `evaldiffs-<request_id>.incomplete.json`。稍后可再次 `collect`。 |

各后续命令可用 `--request-id <UUID>` 选取收据中的单项。部分提交成功时，用同一目录继续跟踪已受理的任务。`wait` 到时退出或被打断后可原地续查。若提交响应丢失，先从平台核对任务是否已创建。已知外部任务的 `request_id` 和 `domain` 时，可在独立产物目录用 `progress`、`wait` 或 `collect` 加 `--request-id <UUID> --domain NLP`（或 `MM`）恢复跟踪。

需要独立实跑时，每次使用唯一 `eval_model`，并在结果中核对 `cachedCount`、`totalCount` 和实际数据集范围。报告沿用接口返回的分数尺度和状态，完整 JSON、日志链接和样本链接留在授权产物目录。案例记录提交和结果路径、SHA、任务 ID、分数和缓存覆盖。平台的 `all_within_threshold` 反映其内部口径。

接口字段与集群定义见 [Auto_Evaluation 接口文档](https://jwolpxeehx.feishu.cn/wiki/P3dPwwlzIidK1ekez1KcQhHtnrc)。

## FlagEval 正式验收

正式范围使用一个已核验服务和一个或多个完整注册数据集。提交前确认 `base_model_name`、`gen_kwargs` 和数据集范围，按实验契约冻结每个数据集的 API ID、结果中的准确名称、独立确认的完整样本数、平台分数尺度与阈值。下例仅展示格式，名称、样本范围和阈值按实际任务填写。

```json
{
  "schema_version": 1,
  "kind": "flageval_accuracy_contract",
  "api_base_url": "https://flageval.example.com",
  "domain": "NLP",
  "region": "bj",
  "base_model_name": "ExampleModel",
  "chip": "Nvidia-H100",
  "gen_kwargs": "temperature=0,max_gen_toks=1024",
  "tokenizer": "example-org/ExampleModel",
  "metric": "accuracy",
  "datasets": [
    {
      "id": "lm_eval-gpqa_diamond_generative_cot",
      "result_name": "GPQA Diamond",
      "expected_samples": 198,
      "score_scale": "percent",
      "threshold": 85.0
    }
  ]
}
```

使用本页请求示例，确保 `eval_infos` 只有一个服务，`eval_url` 等于现场核验的 `/v1/chat/completions` 地址，`cached_only` 显式为 `false`。`datasets` 明确列出范围。正式任务由 runner 为 `eval_model` 添加唯一后缀。生成和保留两份独立的 service manifest 与进程观测，分别在实际提交前和任务结束后取证。用 `scripts/runtime_evidence.py identity` 观察同一服务 PID，并把观测原件及 SHA 填进 manifest 的 `runtime_evidence_files`，将该观测 SHA 填入 `runtime_evidence_sha256`。同时核实平台访问的地址、实际监听和后端路由确实对应已核验服务。[进程取证命令](../../docs/control-observation.md)

新正式提交还要求契约冻结 `chip`，与请求中的值完全一致，并与前后服务清单中的平台和实际型号匹配。正式 gate 保存该标签及核验状态；`rebind` 和 `performance-bind` 沿用同一标签和原始分数，不允许把其他硬件结果转标到当前芯片。旧版无芯片字段的证据维持原有复核口径，不补造硬件标注。

契约和提交配置使用同一个显式 `tokenizer`。如果平台使用的标识与服务的 `tokenizer_path` 不同，在两份 manifest 的 `flageval_tokenizer` 中记录已核验的平台标识，并保留实际 tokenizer 路径和 SHA。

```bash
export FLAGEVAL_BASE_URL='https://flageval.example.com'

python3 evaluation/accuracy/flageval_api.py submit \
  --config /external/case/flageval-request.json \
  --formal-contract /external/case/flageval-contract.json \
  --service-manifest /external/case/service-before.json \
  --run-dir /external/case/flageval-run

python3 evaluation/accuracy/flageval_api.py wait --run-dir /external/case/flageval-run

python3 evaluation/accuracy/flageval_api.py collect \
  --service-manifest /external/case/service-after.json \
  --run-dir /external/case/flageval-run

python3 evaluation/accuracy/acceptance.py issue \
  --run-record /external/case/flageval-run/flageval-formal-run.json \
  --output /external/case/accuracy-gate.json

python3 evaluation/accuracy/acceptance.py check \
  --gate /external/case/accuracy-gate.json \
  --service-manifest /external/case/service-after.json
```

runner 将实际提交范围、平台回执、同一 `request_id` 的进度和结果以及前后服务证据以 SHA 关联到 `flageval-formal-run.json`。正式完整性要求任务终态成功、每个冻结数据集都有唯一的成功结果，且平台 `totalCount` 与该集预期样本数一致。`cachedCount` 按平台回执保留并校验范围。覆盖口径是平台报告的完整数据集计数。正式评分以每集 `accuracy >= threshold` 且使用相同分数尺度为准，等于阈值通过。平台 `all_within_threshold` 单独记录。

证据不全时记为 `incomplete`，完整证据下任一数据集分数低于阈值时记为 `failed`。正式 gate 保留每个数据集的原始分数、阈值和计数。兼容既有读取方的单值来自达标余量最小的数据集。每次消费会重新核验 SHA 和当前服务绑定。原始 FlagEval gate 可用于同配置重启 `rebind`，也可按下节 `performance-bind` 绑定到关闭 prefix cache 的性能实例。

## 用户明确选择已有 GPQA 参考请求协议

下述协议用于识别和复核既有原生评测产物。新评测使用 FlagEval API。

默认任务仍是 `gpqa_diamond_generative_cot`。用户明确要求沿用一套已有的完整 GPQA 参考协议时，
配置、契约和 provenance 可以携带相同的 `reference_protocol`：`task`、用户原话 `authorization`，
以及 `manifest`、`requests`、`parameters`、`implementation` 四个 `{path, sha256}` 引用。
这些资源放在同一个已冻结的协议目录；原 manifest 的 `files` 必须匹配后三项，
`reference_sha256` 标识交付参考源。不能只换任务名或把新结果标成默认任务。

参考 requests 为 198 行 JSONL，按 `index=0..197` 排列，每行含 `gold` 和完整 `request`。
所有请求除 model/messages 外的字段必须等于 parameters；任务只读取该 requests 文件。
使用 `local-chat-completions`、`dataset_path=json`、`dataset_name=null`、`dataset_split=test`，
`gen_kwargs` 为空，由请求自带生成参数，lm-eval seed 与 parameters 一致。
`include_path` 指向该协议目录，完整集合、model、endpoint 和并发仍显式冻结。

仍通过 `formal_accuracy.py --capture-provenance`、`--preflight-only`、完整评测及
`acceptance.py issue/check`；原始 runner 不变。仅允许来源文件与冻结 implementation 完全相同的
ConfigurableTask 子类，并实际调用其请求构造，逐题核对 messages、全部生成字段和空 stop 列表。
原始请求内容、任务源码、评分函数、样本/结果 metadata、服务身份及 198 题完整性共同绑定，
任何漂移均拒绝签发或消费 gate。这是用户授权的协议选择，不是放宽正确性阈值。

无额外生成覆盖时，已核验的 lm-eval 会把原生结果 `config.gen_kwargs` 写为显式 `null`，
而 provenance 的解析值是 `{}`。校验器仅在该键存在、冻结配置 `gen_kwargs=""` 且
provenance 覆盖为 `{}` 时接受这两种等价表示；缺键、错误类型及任何非空参数漂移仍拒绝。
若完整原生运行仅因此被旧封装拒绝，可在保存旧工具/失败回执和新工具 SHA、完成回归后，
用 `formal_accuracy.py --finalize-run <原UUID目录>` 复验同一完整结果，再原生 issue/check。
该路径不查询模型，不改写原始样本、结果、协议或阈值；其他证据缺陷仍阻止签发。

## 精度开启缓存与性能关闭缓存

精度评测服务必须显式设置 `--enable-prefix-caching`，移除 `--no-enable-prefix-caching`。
先确认目标 CLI 支持，再核验实际进程参数和 runtime 状态；不能只依赖默认值或预期启动脚本。
服务 manifest 必须记录 `launch_config.enable_prefix_caching=true`、包含显式开关的 `launch_args`，
以及 `performance_context.prefix_cache_state=cold/warm/mixed` 和非空 `cache_preparation`。
开启但尚无命中的 cold 状态符合要求，不增加命中率门槛。示例不是运行证据，必须替换为实测值。
纯算子测试没有服务缓存；只读 `gate-check` 不发精度请求。

`formal_accuracy.py` 在预检及实际请求前强制检查；新 run-record 与原始 gate 带
`accuracy_prefix_cache_required=true`，后续复验继续检查。`acceptance.py issue` 不允许对关闭
缓存的旧记录新签发 gate。历史记录保留原貌，可按原协议审计，不按新规则追认开启状态。
精度结论仍只比较 `score >= threshold`；配置检查用于确保评测按规定执行。

默认性能测量仍显式使用 `--no-enable-prefix-caching`。开启状态的精度 gate 不能直接用于关闭
状态的性能实例，也不能用严格 `rebind` 绕过配置差异。使用专用绑定：

```bash
python3 evaluation/accuracy/acceptance.py performance-bind \
  --source-gate /external/original-accuracy-gate.json \
  --service-manifest /external/performance-service.json \
  --evidence /external/prefix-cache-transition.json \
  --output /external/performance-bound-gate.json
```

该流程直接引用完整证据仍有效的原始 FlagEval（schema 8）或原生（schema 3）gate，原精度服务须开启缓存，新性能实例须关闭。
相较下节严格重启绑定，仅额外允许四处差异：`launch_config.enable_prefix_caching`、
`launch_args` 中对应开关、`performance_context.prefix_cache_state`、`cache_preparation`。
其他启动参数、代码、权重、tokenizer、Host/容器/endpoint、设备、runtime、调参DB指纹必须相同。
保留两份真实 manifest；禁止改写旧证据或伪造相同实例。它不授权重启其他或共享服务。

证据采用下节 schema1 重启回执及全部核验要求：两份服务引用、当前 runtime、graph capture、
至少两次 replay、绑定当前实例的最小运行回归。另增加 `prefix_cache_regression` 的 `{path, sha256}`
引用，指向缓存切换对照回执：

```json
{
  "status": "passed",
  "source_service_sha256": "<开启缓存的精度服务 manifest SHA>",
  "current_service_sha256": "<关闭缓存的性能服务 manifest SHA>",
  "contract": {"path": "/external/cache-switch-contract.json", "sha256": "<SHA>"},
  "source_result": {"path": "/external/cache-on-result.json", "sha256": "<SHA>"},
  "current_result": {"path": "/external/cache-off-result.json", "sha256": "<SHA>"}
}
```

切换前冻结固定请求/token、生成参数、seed、数值容差及判定方法，覆盖重复前缀命中和相关边界；
在两份服务上实际执行并保存原生结果。随机生成不得简单要求文本逐字相等，应使用冻结的可比
数值/语义回归方法。工具检查回执和 SHA 关联，执行者负责真实采集与按契约判定，不能手填成功
替代对照。切换后的关闭缓存运行回归用于确认性能执行路径，不冒充新的正式精度评测。
证据缺失保持 `incomplete`；回归失败进入定位、修复或回退，不关闭精度缓存重新跑 GPQA 来绕行。

输出为 schema7、`evaluation_reused=true`，保留原分数和阈值，绑定当前性能实例。
性能比较和最终验收会递归复验源 gate、两份 manifest 及转换证据。每个独立性能进程都直接从
原始 gate 创建新绑定，不支持链式绑定，也不同时放宽调参DB或其他配置漂移。

## 服务身份与重启复用

服务 manifest 必须填实测布尔值 `flaggems_vllm_installed`。已安装时
`flaggems_vllm_sha256` 必须是实际使用源码（含未提交改动）的内容 SHA；未安装时为 `null`。
缺失不能当作未安装。旧 manifest 缺字段时保持证据不足，不回填猜测值或改写已冻结回执。

默认 `check` 仍严格绑定原实例。相同候选仅重启服务时，可显式创建新的 schema 4 绑定回执：

```bash
python3 evaluation/accuracy/acceptance.py rebind \
  --source-gate /external/original-accuracy-gate.json \
  --service-manifest /external/current-service.json \
  --evidence /external/rebind-evidence.json \
  --output /external/rebound-accuracy-gate.json
```

原 gate 必须为真实评测生成的 schema 8 或 schema 3，并通过完整证据复验。重绑直接引用原评测 gate。
新旧 manifest 仅允许 `service_instance_id` 和 `runtime_evidence_sha256` 变化；endpoint、Host、容器、
源码/权重/tokenizer、启动配置、设备/镜像/runtime 等其余字段逐项相等。设备与环境字段必须明确，
不得用删除字段或改写原始 manifest 来凑一致。

`rebind-evidence.json` 为 schema 1，包含四个 `{path, sha256}` 引用：`source_service`、
`current_service`、`runtime_evidence`、`minimal_regression`。运行证据 JSON 必须由当前实例取证生成，包含：

- `service_instance_id`；
- `stable_identity_sha256`：用 `acceptance.content_sha256(acceptance.stable_service_identity(service))` 计算；
- `graph_capture_completed: true`、`graph_replays >= 2`；
- 建议同时保存实际导入路径、进程参数、设备/环境和 capture/replay 的原生证据路径。

最小回归回执包含 `status: passed`、当前 `service_sha256` 和指向原始回归结果的 `evidence` 引用。
工具核验文件及关联，不替代远程实际取证，不能从期望配置伪造观察值。
新 gate 标记 `evaluation_reused: true`，保留原分数和阈值，并绑定当前服务；这不是新跑出的精度分数。
严格 `rebind` 不接受任何代码、配置或环境变化；证据缺失、回归失败必须诊断或重新完整评测。精度开启→性能关闭只能按上节专用流程处理。

正式案例中的整数参数必须写为 JSON 整数，不能使用浮点数、字符串或布尔值；包装器在原 runner 的类型转换前检查，避免 `limit: 0.9` 被转换成完整评测的 `0`。并发、超时必须为正数，重试次数与等待时间不得为负数。

`run-record.json` 只在分数达到预冻结阈值且其身份、原生结果和样本来源可核验时生成。后三者用于防止拿错分数，不是额外的精度通过条件。

先使用 `--capture-provenance` 采集数据/任务内容指纹，再冻结 schema 3 契约。正式签发交叉检查原生结果 metadata 与实际题目内容，字段缺失或不支持时记为证据无效，不产生可消费的 gate。

## 真实接口与镜像集成边界

### 同一实例的正常调参缓存写入

调参DB内容是可变运行状态，不等同于模型代码或启动参数。默认schema3/4检查不放宽；
用户明确授权处理该差异后，可以使用新增`cache-update`签发schema5回执：

```bash
python3 evaluation/accuracy/acceptance.py cache-update \
  --source-gate /external/original-evaluated-gate.json \
  --service-manifest /external/current-service.json \
  --evidence /external/cache-update-evidence.json \
  --output /external/cache-bound-gate.json
```

原生`issue`仍从真实run-record签发原始schema3 gate。schema5只引用原gate，不改旧manifest、
样本、契约、分数或阈值，不代表重跑精度。只允许同一实例的
`launch_config.flaggems_db_sha256`及运行快照SHA变化；DB URL、调参策略、源码、设备、权重、
tokenizer、graph和启动参数仍严格相同。不同实例不能走此分支，禁止链式绑定。

证据schema1的`kind`为`flaggems_tuning_cache_update`，必须含用户授权原文`authorization`，以及
`source_service/current_service/before_runtime/current_runtime/cache_audit`五个SHA引用。
runtime SHA逐项对应原始/当前manifest。cache_audit包含`status: passed`、
`kind: flaggems_autotune_cache`、`service_instance_id/cache_url/before_sha256/after_sha256`、
以`tuning_cache_identity(current)`计算的`stable_identity_sha256`、实测布尔值
`cache_tables_only: true`与`manual_reset_copy_or_policy_override: false`，以及实际缓存表结构/
写入实现与当前服务检查的`inspection`引用。观察由调用方现场采集，不能用期望值代替。

开始DB未保存字节快照时，必须注明不能逐行证明全部历史写入者；不能伪造行级差分。
后续DB再次变化需新证据/新schema5回执，不能把所有未来DB变化默认视作相同身份。

### 同时重启且调参缓存发生正常写入

此时纯`rebind`和同实例`cache-update`都仍拒绝，不伪造中间实例或链式签发。
用户明确授权后，可用`cache-rebind`签发独立schema6回执，直接引用原始schema3 gate：

```bash
python3 evaluation/accuracy/acceptance.py cache-rebind \
  --source-gate /external/original-evaluated-gate.json \
  --service-manifest /external/current-service.json \
  --evidence /external/cache-restart-evidence.json \
  --output /external/cache-restart-gate.json
```

证据schema1/kind=`flaggems_cache_restart`，含非空`authorization`、原始/当前精确
`source_service/current_service`、`before_runtime/current_runtime`、`minimal_regression`、
`cache_audit`路径/SHA引用。只省略实例、已核验进程证据及DB内容SHA，URL、调参策略、源码、
环境、权重、tokenizer、设备和全部推理参数仍严格相等；必须真实新实例及当前完整最小回归。
当前runtime须含实例、`cache_restart_identity`的稳定身份SHA、capture完成、至少两次真实replay，
以及支撑这些断言的`observations`路径/SHA。不得以旧实例trace或CPU子图代替当前模型证据。

cache audit kind=`flaggems_autotune_cache_restart`，含原/当前实例ID、DB URL、前后内容SHA、
稳定身份SHA、`cache_tables_only=true`、`manual_reset_copy_or_policy_override=false`及真实
schema/writer/运行事实`inspection`引用。`historical_row_delta_available`必须显式为布尔值：
true时引用逐行差分，false时写非空`history_gap`，不能将较早快照冒充本次原始快照。
该回执复用原生精度结果，不声称仅靠SHA证明写入因果或性能缓存条件相同。
性能可比性仍须独立冻结和检查，不能因此允许性能比较忽略DB变化。
消费schema6时重验原生结果及上述全部引用，不链式绑定，不改变分数/阈值；新源码不适用。
此分支只修复缓存分类与绑定问题，不豁免性能实验的预热、缓存准备和可比性要求。

采集器按 lm-eval CLI 的实际行为，将解析后的 `model_args` 传给 `TaskManager(metadata=...)`；模型、endpoint 和请求参数会进入任务配置的 metadata，正式结果必须与之相等。忽略这一步会令采集配置与真正执行的配置不同。接口依据是 [lm-eval v0.4.9 CLI](https://github.com/EleutherAI/lm-evaluation-harness/blob/v0.4.9/lm_eval/__main__.py) 和 [TaskManager](https://github.com/EleutherAI/lm-evaluation-harness/blob/v0.4.9/lm_eval/tasks/__init__.py)。

正式验收始终检查 **198 个唯一题目**。lm-eval 对每个 filter 分别写 samples 行，存在多个 filter 时，行数可以多于 198；按冻结的 `task_config.filter_list` 检查每个 `(doc_id, filter)` 恰好一次，并核对同一题跨 filter 的原始 `doc/resps/target/arguments` 一致。允许过滤结果和 metric 不同，拒绝缺失 filter、未知 filter、重复同 filter 或内容冲突。普通 `validate_sample_file` 未显式传入 filter 集合时仍保持按题目严格去重。原生行结构见 [evaluator](https://github.com/EleutherAI/lm-evaluation-harness/blob/v0.4.9/lm_eval/evaluator.py)。

公开的 `lm_eval==0.4.9` wheel 不包含本项目固定的 `gpqa_diamond_generative_cot` 任务名。该任务必须来自规定评测镜像或明确核验的任务定义；不能静默替换为 `gpqa_diamond_cot_zeroshot` 等相近名称。采集时未注册精确任务即失败。

本地固定源码验证可以在不安装 torch/datasets、不加载模型的情况下执行：

```bash
E2E_LM_EVAL_WHEEL=/external/lm_eval-0.4.9-py3-none-any.whl \
  python3 -m unittest discover -s unit_tests -p 'test_lm_eval_source_interface.py'
```

该测试先校验公开 wheel 的 SHA，再执行其中未经修改的任务 metadata 合并、配置方法和原生 samples 字典构造代码；数据与依赖构造使用合成对象。它是固定源码接口检查，**不是完整包导入、规定镜像或正式 GPQA 通过证据**。未提供 wheel 时测试明确跳过，不联网下载或安装依赖。

规定镜像集成仍需在用户指定的目标机器和评测容器中执行以下核验；截至 2026-09-07，本次本地工作没有执行这些步骤：

1. 核验精确容器的镜像引用/image ID 和当前解释器；确认实际 `lm_eval/torch/datasets` 可导入，精确任务已注册，记录实际 task YAML/helper 的来源，不根据版本号推定定制任务存在。
2. 用同一案例配置执行两次 `--capture-provenance`，输出到不同新文件，确认任务 metadata、实际 dataset path/name/split、原始/处理后题目指纹和 filter 集合一致。采集不会查询模型服务或生成答案；不得为让采集通过而自动改写数据集路径。
3. 根据采集内容冻结契约，确认源码/schema 与适配器匹配后，再核验服务身份并执行 `--preflight-only`。这是服务 `/v1/models` 预检，不能代替精度评测。
4. 当精度评测 Skill 的 `formal-gate` 触发条件满足，或用户明确恢复此前暂缓的正式评测后，才执行完整 GPQA 和 gate 签发；核对真实 metadata 与多 filter 样本是为了确认分数属于当前候选。


### 已有原生 API 产物的 CPU 观察

`response_observations.py` 可在不调用模型的情况下核验返回 token/prompt/usage，
并通过完整原生 prompt 将日志对象映射到样本。原生 `lm_eval` 的 JSON 聊天参数先按
role/content 结构解码，再唯一匹配返回的完整 prompt；不按返回顺序、问题片段或模糊文本猜身份。
重复 doc、多轮歧义、残缺对象及未映射记录必须显式处理。其输出是完整解析 API 对象，
不是 HTTP wire，也不替代 native score、正式 acceptance 或服务身份绑定。
已有正式审计需要修正时另存新输出和 SHA，保留原失败回执、样本与分数。

公共观察器不预设模型词表或生成长度：`thinkend_token_id`、`eos_token_ids`、
`max_completion_tokens` 由调用方显式传入；未配置时相关观察为 `None`／空映射。
案例中已经冻结的旧观察器副本及模型专用字段保持原样，新审计记录各自代码SHA，不能
在已执行的评测中静默替换冻结工具。
