# mx-60 环境隔离与无 profiler 基线（case 01）

日期：2026-11-23。执行：子 Agent mx60-env-runner（主 Agent 验收）。远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/`。

## 1. GPU 释放（用户批准范围内的唯一一次外部容器操作）

- mx-60 的 8×C550 原被容器 `hy4-1022` 的 8 个 `ray::RayWorkerProc` 占满（每卡 58.3/65.5 GB）。
- 用户 2026-11-23 明确批准停止该容器；`docker events` 显示停止动作实际发生在执行子 Agent 接手之前：
  13:23:39 SIGTERM → 13:23:49 SIGKILL → 13:23:52 die exitCode=137（TERM 后 10 s 未退）。
  子 Agent 的 `docker stop -t 60` 为空操作（19 ms）。容器**未删除**（Exited 137），数据未动。
- 释放后：8 卡均 858 MiB、`mx-smi` =`no process found`、无 10002–10009 监听。

## 2. 隔离门禁

| 项 | 结果 |
|---|---|
| 源容器 | `qwen3.8-flash`（e8628138…），镜像 sha256:23b18f40…，privileged / ipc=host / shm 64 GiB / host net / `/dev/dri`+`/dev/mxcd` / Binds `/public-flash:/public-flash`,`/data:/data` |
| 快照 | `docker commit` → `qwen3.8-flash-opt-snapshot:20261123` = sha256:75792e82…（Parent == 源镜像 id） |
| 优化容器 | `qwen3.8-flash-opt-20261123`（092f7984…），`.Image` == 快照 id → **image_lineage=verified** |
| mount parity | 仅两条 bind、无额外挂载；`scripts/verify-container-mounts.py` **严格模式 passed**（missing=0/extra=0/rc=0）；HostConfig 关键字段全部 same |
| 端口 | 服务 18080（容器 host network），未占用日常 8000 |

过程教训：用 `--mount type=bind,bind-propagation` 与源 `-v` 创建时 Docker 会额外写 `BindOptions/Mode`，严格比较不等；改用与源一致的纯 `-v` 创建后严格比较通过（未使用"语义等价"豁免）。

## 3. 服务身份（性能模式）

- 共享脚本未改（sha256 `d7c9b1a3…b37de7`）；本次启动命令留档 `commands/07_start_service.sh`。
- 端口 18080、容器内 pid 27、13:39:01 启动、`/health=200`（约 7.5 min 就绪）、max_model_len=65536、
  `enable_prefix_caching=False`、`Capturing CUDA graphs (FULL): 100%|7/7`、8 卡各 48 454 MiB。
- **模式注意**：关闭 prefix cache 时 `--mamba-cache-mode align` 被 vLLM 降级为 `none`（日志 WARNING），
  这是该模式固有行为，所有 baseline/candidate 必须保持同一前提。

## 4. 基线（无 profiler，bench serve，3 轮中位数）

| scene | workload | TTFT mean | TTFT med | TTFT p99 | TPOT mean | out tok/s | total tok/s | req/s |
|---|---|---|---|---|---|---|---|---|
| S1-prefill-heavy | 8192/8, c2, n4 | 8 863.76 ms | 8 079.40 | 13 401.70 | 441.12 | 1.34 | 1 368.69 | 0.17 |
| S2-prefill-mid | 4096/8, c8, n8 | 16 682.21 ms | 16 831.75 | 24 010.86 | 778.84 | 2.63 | 1 348.26 | 0.33 |
| S3-mixed | 1024/1024, c8, n8 | 5 341.13 ms | 5 460.85 | 6 389.51 | 44.87 | 159.68 | 319.35 | 0.16 |

- 全部 0 失败（4/0、8/0、8/0）；每轮明细见远端 `baseline/summary.md`。
- **波动警示**：S3 非协议补测 r4/r5 的 TTFT 为 9 194 / 6 884 ms（≈2× 抖动），TPOT 稳定（44.6–49.9 ms）。
  因此 A/B 必须交替多轮取中位数，不能以单轮 TTFT 判定 <10% 差异；判据以 S1/S2 TTFT 中位数与 S3 TPOT 守护为主。
- sanity：单条 chat「12*7+5」→ 200 且答案 89；8 并发短请求 8/8 200、答案正确。

## 5. 状态

基线时服务保持运行（18080），供后续算子实验；未改 `/opt/vllm`、未改共享脚本、未动其他容器。
