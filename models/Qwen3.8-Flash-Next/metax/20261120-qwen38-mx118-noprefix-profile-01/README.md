# Qwen3.8-Flash-Next / MetaX / mx-118：非 prefix cache 版本 profiling（第 1 轮）

状态：`diagnostic`（仅归因热点算子与 shape，不作性能/精度验收）。日期：2026-11-20。
`policy_version` 未在本记录冻结；`acceptance_scope=diagnostic`、`accuracy_status=not_run`、`performance_status=not_run`。

## 任务来源

用户指令（2026-11-20）：已在 mx-118 的 qwen3.8-flash 容器完成 Qwen3.8-Flash-Next 适配；
先读取适配记录，再对当前适配好的模型服务版本在**非 prefix cache** 条件下做一轮 profiling，
给出热点算子及对应算子 shape。

## 适配事实快照（只读，来源 /Users/baai/Documents/ChatGPT/新模型适配）

| 项 | 值 |
|---|---|
| Host | mx-118（bm-zksg-wx-zone1-d-mc550-64g-2-118） |
| 源适配容器 | `qwen3.8-flash`（cfd439dc8c49） |
| 镜像 | harbor.baai.ac.cn/flagrelease-public/metax-plugin-0.32.0:latest（sha256 1e73934a…） |
| 软件栈 | vLLM 0.32.0（/opt/vllm 5df63a72 clean）、vllm-plugin-FL 0.3.0rc2.post1+g154bded00（工作树含 012/013/014 适配补丁）、FlagGems 5.5.0.dev0+g63d484c8c、FlagGems-vllm 0.3.0.dev1+b434eafb、MACA 3.9.0.31、torch 2.10.0+metax3.9.0.8、8×C550 |
| 权重 | /public-flash/models/Qwen3.8-Flash-Next（Qwen4Exp，48 层 = 12×[GDN,GDN,GDN,QSA]，512 experts/top-10、hidden 2560、GDN 混合、PLE layer 2、ctx 262144、BF16） |
| 日常启动脚本 | /public-flash/jinghao/qwen3.8-flash/start-model.sh sha256 d7c9b1a3…b37de7（64K、TP8、FULL_DECODE_ONLY、KV 10GiB、prefix 开） |
| 已知限制 | 图模式实际为 FULL_DECODE_ONLY（GDN UNIFORM_BATCH 限制）；full/full-and-piecewise 不可用；100K/多模态/MTP/正式精度性能未验证 |

## 本轮做了什么

1. 只读核对适配记录与运行事实（服务 PID、启动参数、8 卡占用、镜像/源码 revision）。
2. 按容器隔离门禁：`docker commit` 源容器为快照镜像（含 writable layer 中的 Plugin 适配补丁），
   用相同镜像 + 相同 mounts（/public-flash、/data）新建独立采集容器，mount parity 留档；
   采集容器端口 18080（graph）/18081（eager），不占用日常 8000。
3. 由于显存不足以并行第二个 TP8 实例、且 vLLM 0.32 的 /start_profile 需启动时开启 profiler，
   经用户任务前提（服务由本任务独占）决策临时停源服务进程、采集后按原脚本恢复（新 PID 1100076、health 200、7/7 capture）。
4. 采集 3 个图模式窗口（mixed / prefill / decode）+ 1 个 eager 诊断窗口，各 9 个 trace（8 worker + 前端），
   在远端聚合为 kernel 表并纠偏"集合通信超长事件伪影"。

## 结果（详见 optimize/20261120-profiling-01.md）

- **Prefill 主瓶颈**：`_qsa_sparse_paged_gqa_splitk_kernel` median 33.5 ms/次、单 rank 11.35 s、占 prefill 剔除离群设备时间 **72.1%**；q `[2048 tok,24 head,256]` bf16、TOPK=2048、BLOCK_N=64、num_splits=1、grid `[2048,1,1]`、smem 40 960 B、256 reg、occupancy 6%。
- **Decode 主开销**：单 step 45.1 ms 中 `aten::linear` 520 次/step 13.9 ms（31%）、TP8 LL AllReduce 96 次/step 12.0 ms（27%）、MoE 96 次/step 4.9 ms（11%）。
- **Prefill 通信不是瓶颈**：剔除伪影后仅 2.9%；原 `*_kernels.json` 中 AllReduce 28–34% 为 2.4–4.3 s 超长伪影所致（区间内 GPU 无 kernel）。

## 证据位置

- 远端：`/public-flash/jinghao/qwen3.8-flash/08-profiling-noprefix-20261120/`（inspect/commands/logs/traces-*/requests/analysis/analysis-v2）
- 本地：本目录 `optimize/20261120-profiling-01.md`

## 结构化案例记录

按 docs/model-artifact-contract.md 与 AGENTS.md 第 11 节补建三阶段记录
（2026-11-23 补，此前只有 optimize/ 下的实验文档）：

- [baseline/state.yml](baseline/state.yml) - [baseline/README.md](baseline/README.md)
- [optimize/state.yml](optimize/state.yml) - [optimize/README.md](optimize/README.md)
- [acceptance/state.yml](acceptance/state.yml) - [acceptance/README.md](acceptance/README.md)
- 远端根 `/public-flash/jinghao/qwen3.8-flash`（`remote_work_root`），本案例目录 `/public-flash/jinghao/qwen3.8-flash/08-profiling-noprefix-20261120`（`remote_case_dir`）；2026-11-23 经 ssh 只读校验（mx Host，`/public-flash` 为共享 NFS）。
