# 控制记录、运行证据与启动核对

[文档总导航](README.md)

沿用[执行说明](agent-execution.md)的分工、单一启动者与单一观察者。观测文件、启动 spec 和原始回执放在本轮批准的外部 case 或控制目录，业务记录引用证据路径与必要的 SHA。下列命令使用已核实并获授权的路径、Host 和容器。

## 默认查看短状态

观察者使用 `agent_status.py` 查看同一个 `run.json` 或登记已核验的进度。已有脚本继续通过 `agent_step.py` 得到原有字段与输出。两个入口共用原 journal、锁、决策和退出码，旧 run 的控制源码指纹继续有效。

```bash
python3 scripts/agent_status.py check --run-dir "$RUN"
python3 scripts/agent_status.py observe --run-dir "$RUN" \
  --evidence "$IMMUTABLE_PROGRESS_SNAPSHOT" --completed "$VERIFIED_UNITS" --note "$ROUND_OR_SAMPLE_MARKER"
python3 scripts/agent_status.py check --run-dir "$RUN" --full
```

默认响应最多 4 KiB，包含控制状态、进度、阻塞原因、最近观察及人工接管摘要和 `automation_allowed`。长文本可截断，原字段请用 `--full`。只有 `automation_allowed=true` 才可继续自动变更。退出码 0 表示控制操作成功，正式验收继续由原生 gate 决定。已有原生事件可用时沿用，按决策检查点读取变更。

## 读取长评测和 profiling 的原始进度

```bash
python3 scripts/agent_status.py log --path "$ACCURACY_SCORE_LOG" --format accuracy
python3 scripts/agent_status.py log --path "$DIAGNOSTIC_DIR/rounds.csv" --format profiling
python3 scripts/agent_status.py log --path "$BENCHMARK_RUN/CASE-r2.validation.json" --format benchmark
python3 scripts/agent_status.py log --path "$NATIVE_LOG"
python3 scripts/agent_status.py log --path "$NATIVE_LOG" --format bytes --offset 0 --limit 4096
```

- `accuracy` 返回可见页内最后一个完整原生 `[SCORE]` 行的完成、总数、匹配和超时数。匹配异常时结合原日志核对协议或缓存。进度来自评估缓存，正式得分需原生结果和 gate。
- `profiling` 返回页内最后一个完整 `rounds.csv` 行的 case、阶段、轮次、是否请求 profiling 和成功请求数。实际 trace 覆盖与诊断终态看原生 `diagnostic.json` 及 trace。
- `benchmark` 查看配置化 vLLM 的一份原生轮次 validation，返回路径、case、轮次、`valid` 和返回码。尚未写完的记录返回 `incomplete`，后续按检查点重新读取。同一计划的轮次核准及最终结论保留原生 `run-record.json` 和比较 gate。
- `text` 从尾部默认读取 1024 字节，上限 8192。需要继续时以 `next_offset` 翻页，核对文件的 device/inode 和截断情况。文本页是 UTF-8 预览，跨页精确保留字节使用 `bytes` 返回的 Base64 或读取原件。结构化文本模式只解析页内完整行，缺失时 `progress=null`。若把该检查点写入 journal，先保留不可变快照，用原生已确认的单调完成数调用 `observe`。

## 设备和运行实例取证

用已有预检入口请求结构化设备视图，需要原生全文时加 `-e full_output=true`。

```bash
./scripts/accelerator-check --limit "$TARGET_HOST" --structured -e show_processes=true
```

NVIDIA、PPU 和 MetaX 已知表格输出设备索引、PCI 地址、显存、利用率和原生视图可见的 PID。其他格式保留 `unknown`。缺失或截断的进程表保留未知，`no_activity_observed` 只描述当次可见表格。结合容器视图、共享占用与任务 lease 确认资源，驱动查询返回的 PID 命名空间需要现场核对。

在批准的执行层先用容器 runtime 核对准确的容器 ID、容器 init 的 Host PID 及所属进程。对已绑定的目标 PID 保存以下探针结果。传入的 Host、容器与 PID 视图是操作者依据原生核查提供的标签。容器中运行时使用 `--pid-scope container` 并提供该 `/proc` 视图的 PID。

```bash
python3 scripts/runtime_evidence.py identity --host "$TARGET_HOST" --container "$CONTAINER_ID" \
  --pid-scope host --pid "$HOST_PID"
python3 scripts/runtime_evidence.py maps --host "$TARGET_HOST" --container "$CONTAINER_ID" \
  --pid-scope host --pid "$HOST_PID" --boot-id "$BOOT_ID" --start-ticks "$START_TICKS" \
  --cmdline-sha256 "$CMDLINE_SHA256" --pid-namespace "$PID_NAMESPACE" --library 'libexample.so*'
python3 scripts/runtime_evidence.py python --distribution vllm --module vllm
```

`identity` 返回当前 procfs 到最内层的 `NSpid` 链和命名空间 inode。先核实 Host 视图和目标容器命名空间，遇到嵌套容器时按实际 namespace 比较。rank 环境变量仅作提示，实际 rank、分组及设备由框架日志或原生 trace 对应。缺字段或访问受限时保留未知。将 `identity` 的 boot/start/命令 SHA 和目标 PID 命名空间传给 `maps`。它在读取前后校验身份，检查指定映射在进程根下的设备和 inode，并保留删除、路径不一致或不可访问状态。当前解释器的安装路径和 module spec 是候选，进程映射能证明选定文件被映射。真实 operator dispatch 以绑定该实例、rank 和代表性请求的原生 trace 或框架 dispatch 证据为准。

在新 service manifest 的既有 `runtime_evidence_files` 中登记批准的原件绝对路径与 SHA-256，例如进程身份、映射和已有的 dispatch trace。保留原有 `runtime_evidence_sha256` 主运行证据 SHA，并让该 SHA 对应映射中的一个原件。原生性能和精度 rebind 路径按既有方式重验引用。已签发的旧 manifest 和原始证据保留当时内容。证据缺失、只有部分 rank 或只有映射时按实际覆盖报告。

## 单 Host 启动登记与丢失回执

适用于已经建立 `agent_step` journal 的配置化 vLLM benchmark 和 GPQA 正式精度评估。登记前先按现有规则核对一个服务 Host、进程、资源、授权、原生前置 gate、确切执行环境和时限，并冻结原命令及输入。journal 的 `context_files` 包含此命令的配置、service manifest、比较/精度契约及适用的现有 gate/评估容器检查产物。控制工具随原生客户端在能够核对这些实际路径的控制层运行。

单次测量示例 spec 如下。目录和命令按本次授权填写。性能 `--run-id` 对应 journal 的 `run_id`，原生 run-record、plan、comparison contract 和服务文件匹配原 journal 的后置 gate。

```json
{
  "run_id": "targeted-01",
  "attempt_id": "try-01",
  "host": "HOST-01",
  "container": "service-container-name",
  "cwd": "/approved/checkout",
  "work_root": "/approved/case",
  "argv": [
    "python3", "evaluation/performance/vllm_perf.py",
    "--config", "/approved/case/plan.json",
    "--service-manifest", "/approved/case/service.json",
    "--comparison-contract", "/approved/case/comparison.json",
    "--role", "baseline", "--run-id", "targeted-01", "--output-dir", "/approved/case/runs"
  ],
  "evidence": {
    "native_root": "/approved/case/runs/targeted-01",
    "client_log": "/approved/case/targeted-01.client.log",
    "process_observation": "/approved/case/targeted-01.process.json"
  }
}
```

精度使用 `evaluation/accuracy/formal_accuracy.py --config ... --contract ... --service-manifest ... --evaluation-inspect ...`，配置中的 `output_root` 使用本 run 专用的空目录，或尚未创建的专用路径。原 runner 在该目录下生成原生 UUID，随后从该次启动的日志和进程核对 UUID。这里的 `container` 对应服务 manifest 的 `optimization_container_name`。评估客户端的实际运行容器由原生 `--evaluation-inspect` 和客户端进程证据核对。

```bash
python3 scripts/launch_receipt.py register --run-dir "$RUN" --spec "$LAUNCH_SPEC"
python3 scripts/launch_receipt.py status --run-dir "$RUN" --attempt-id try-01
python3 scripts/launch_receipt.py status --run-dir "$RUN" --attempt-id try-01 --spec "$LAUNCH_SPEC"
```

登记用原 journal 锁和同一份 `run.json`。只有唯一启动者拿到首次 `outcome=created` 且前置条件持续有效时，才调用一次已批准的原生命令；登记工具仅保存命令摘要、输入哈希和观察位置。启动后保留原进程或原生任务身份，使用现有观察入口核对一次真实启动或快速终态。可向 `status` 传原 spec 重验命令和当前输入哈希。

重复登记返回 `existing`，同 run 的新 attempt、不同命令绑定或冲突返回复查错误。登记回执和连接丢失都保留 `execution_state=unknown`。先核对原进程和写入者、日志和原生 run-record，保留已生成产物。已有 journal 处于 `running` 时沿用原任务核对。只在旧执行已停止且依照原有授权可以独立复测时，使用新的唯一 run ID、输出与登记。通过 native gate 和 `agent_step finish` 核准业务结果。

多 Host、跨 Host rank/进程组、旧接口和其他评测沿用既有流程。单 Host 回执只覆盖注册的原生命令和观察位置，跨 Host 的总体拓扑及 rank 集合仍由原生证据逐端核对。
