# fc-004：首请求 autotune 崩溃修复（预调优 DB + 预热 + 超时兜底 + parser）

- experiment-id：`fc-004-first-touch-autotune-fix`
- 方向：framework / 运行时配置（对应评估包 `arex-ppu-eval-bundle-20261126` P0 问题 1）
- 日期：2026-11-26
- 环境：PPU-166（复现）→ **PPU-167 / 容器 `arex-2-opt-20261126`**（验证；镜像 `ppu-plugin32-base`
  同 ID `401ba13c…3236841`，`image_lineage=verified`、`mount_parity=passed`）

## 1. 复现（PPU-166）

| 实验 | 条件 | 结果 |
|---|---|---|
| 空调优库 + 默认 300s 超时 | 首个 4K 请求 | TTFT **116.7 s**（prompt 4136 tokens），未死 |
| 空调优库 + `VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS=60` | 同上（同一 deadline 缩短以定点复现） | 60 s 时 `TimeoutError: RPC call to sample_tokens timed out.` → `EngineDeadError`，health=000，进程退出（**与评估包日志同签名**） |
| 单形状冷调用（4096×5120×34816） | 全新 `FLAGGEMS_CACHE_DIR` | **90.58 s**（另一形状 32.45 s） |
| 同上 + `USE_FLAGTUNE=0` | 同上 | 32.60 / 21.28 s（合计 53.9 s）⇒ **该开关不足以消除 300s 崩溃** |
| 同形状二次调用（库命中） | 同上 | **0.03 / 0.01 s** |

机制：调优库单张 `mm_kernel_ppu` 表 13,338 行 / **145 个 shape key** / **每 key 平均 92、最多 114 个候选 config**；
每个新 shape 需真机实测约 100 个 Triton 配置；一条 4K 预填引入多个新 (M,N,K) 形状，累计数百秒，
越过 `VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS`（`vllm/envs.py`，默认 300，`multiproc_executor` 用作 RPC deadline）即被杀。

## 2. 修复（已落到 `/mnt/cpfs/baai-ea/flagos/jinghao/arex-2/`）

| 修复 | 实现 |
|---|---|
| 共享预调优库 | 启动脚本 `export FLAGGEMS_CACHE_DIR=/mnt/cpfs/…/arex-2/flaggems-cache`（DB 随脚本发布） |
| 启动预热 | `warmup-arex2.sh`：输入 128/512/1024/2048/4096/8192/16384/32768 + decode 并发 1/2/4/8/16/32/64 |
| 超时兜底 | `VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS=3600` |
| 思考内容分离 | `--reasoning-parser qwen3`（本构建把 CoT 放进 `message.reasoning`，`content` 干净） |
| 工具调用 | `--enable-auto-tool-choice --tool-call-parser qwen3_coder`（实测 `finish_reason=tool_calls`） |

## 3. 验证（PPU-167，TP2，fresh engine 每轮重启后第一发请求）

| 条件 | 首个 4K 请求 TTFT | 第二发 | 新增 autotune 行 | 是否崩溃 |
|---|---:|---:|---:|---|
| 空调优库（仅超时兜底生效） | **125.4 s** | 1.13 s | 1006 | 否（3600s 兜底） |
| Host 预热后共享库命中 | **22.7 s** | 1.13 s | **0** | 否 |
| 同引擎、新长度 5000 tokens | 22.0 s | 1.35 s | 0 | 否 |

结论：
- **崩溃消除**：autotune 命中，新增 autotune 行 = 0；即使未命中也有 3600s 兜底不会再杀引擎。
- **首请求 TTFT**：>300 s（死亡）→ 冷库 125 s → 预热库 22.7 s → 稳态 1.13 s。
- 剩余 22 s 是**每个新长度桶的一次性编译/图预热**（非 autotune），由 `warmup-arex2.sh` 在开流前吸收；
  预热后真实流量命中已预热长度即 1.1 s 级。

## 4. 重要修正：调优库是 per-host 的

把 PPU-166 预热得到的 DB 原样给 PPU-167 用**不命中**（167 上同一 4K 请求仍产生 1006 行 autotune、125 s）。
因此交付方式是：**在目标 Host 上跑一次 `warmup-arex2.sh` 生成该 Host 的 DB**（一次性，4K 档约 90–110 s/长度），
之后 DB 随 Host 固化复用；`warmup-arex2.sh` 同时兼作每次启动后的开流前预热。

## 5. 边界

- 调优库绑定 Triton 版本（表名 `triton_3_6`）、PPU 平台（`thead-zw810e`）与 Host；换镜像/换卡/换 Host 需重跑预热。
- 未覆盖 64K/128K 冷预填与真实 DAU 压测；eval 侧可用 `bench_arex2.py` 全量复核。
- `--reasoning-parser qwen3` 在该 vLLM 构建输出到 `message.reasoning`（不是 `reasoning_content`），客户端需按此字段取。
## 6. xgboost / FlagTune cost model 对照实验（2026-11-26 晚，回答"装 xgboost 能否解决"）

先前**没有**安装 xgboost（只验证过 wheel 可获取）。本轮在优化容器 `arex-2-opt-20261126` 内安装
`xgboost 3.4.1` 后做了对照（完成后已卸载、环境恢复原状）：

| 配置（均为空调优库、首个 4K 请求 4136 tokens） | TTFT | autotune 行数 | 说明 |
|---|---:|---:|---|
| 纯 autotune（无 xgboost，PPU-166） | 116.7 s | 大量（单形状 90.6 s） | 基准 |
| 纯 autotune（无 xgboost，PPU-167） | 125.4 s | 1006 | 有超时兜底，不崩 |
| `USE_FLAGTUNE=0`（离线单形状） | 2 形状 53.9 s | 仍实测 | 只减小配置空间 |
| **装 xgboost（cost model 生效）** | **210.9 s** | **217** | 仍接近 300 s 死亡线 |
| 预调优 DB 命中（本方案） | **22.7 s** | **0** | 稳态 1.13 s |

结论：
1. xgboost 是 cost model 的**必要依赖**：装上后 `thead-zw810e` 模型包（v1.1.0，从
   `baai-cp-web.ks3-cn-beijing` 自动下载）能成功加载，离线单形状探测里 autotune 行数从 1006 降到 **0**。
2. 但**不能解决 300 s 崩溃**：服务实测首个 4K 请求仍要 **210.9 s**（比纯 autotune 的 116.7–125.4 s 更慢），
   原因是：
   - cost model 只覆盖 `mm` 的部分 variant，服务里 `linear_kernel`/`mm_narrow_n`/`gemv`/`_index_*` 等仍走实测（217 行）；
   - 被选中的 config 仍需 Triton **编译**（每个新形状数十秒，离线测 66 s + 39 s）；
   - 每个 variant 的模型下载/加载额外增加启动时间（本实例启动 21:15→21:37，约 22 min，比缓存热的 8–10 min 明显变慢）；
   - 依赖到 KS3 桶的网络访问（本容器可达，隔离集群可能不可达）。
3. 因此交付方案仍是 **预调优 DB + per-host 预热 + RPC 超时兜底**；xgboost 仅在"能联网 + 接受编译开销 +
   覆盖 op 足够"时才是有益补充，不能作为 P0 修复。

卸载命令（如需恢复）：`pip uninstall -y xgboost`。
## 7. 决策：保持 xgboost 安装（用户 2026-11-26 决定）

按用户要求**保留** `xgboost 3.4.1` 安装（优化容器 `arex-2-opt-20261126`），并补充实测：

| 阶段 | 首个 4K 请求 TTFT | autotune 行数 | 启动耗时 |
|---|---:|---:|---:|
| 装 xgboost 后首次冷启（cost model 选型 → 新 config 需编译） | **173.8 s**（一次性） | 0 | ~22 min（含各 variant 模型下载/加载） |
| 同容器再次重启（编译缓存热） | **1.32 s** | 0 | ~2 min |
| 稳态 | 1.13 s | 0 | — |

结论：
- 保留 xgboost 后 **autotune 完全消失（0 行）**，崩溃风险从"实测上百 config"降为"编译/加载开销"，
  叠加 `VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS=3600` 后不再有 300s 死亡路径。
- 代价是 cost model 选中的 config 与调优库缓存不同 → 首次使用需重新编译（173.8 s/形状，一次性）；
  编译/模型缓存落盘后重启仅 ~2 min、首发 1.3 s。
- 部署要求：首次启动需能访问 `baai-cp-web.ks3-cn-beijing.ksyuncs.com` 下载 `thead-zw810e` 模型包
  （v1.1.0）；隔离集群需预置 `FLAGTUNE_MODEL_DIR`/`FLAGTUNE_LOCAL_MANIFEST` 或提前缓存。
- 推荐配套：每次启动后仍执行 `warmup-arex2.sh`，把"新长度桶的首次编译"也挪到开流前。

当前运行实例（2026-11-26 22:11 起）：PPU-167 / 容器 `arex-2-opt-20261126` / TP2 PPU4+PPU5 /
`127.0.0.1:18084`，health=200，xgboost 已安装生效。
## 8. 缓存目录改到容器内 + 镜像打包（2026-11-27，用户要求）

**变更**：`FLAGGEMS_CACHE_DIR` 不再指向宿主机 `/mnt/cpfs/…/flaggems-cache`，改为容器内路径，
以便后续把容器直接打包成镜像分发：

| 项 | 值 |
|---|---|
| 预调优库 | `/root/.flaggems/config_cache/TunedConfig_thead_triton_3_6.db`（13.6 MB，烘进镜像层） |
| FlagTune 模型包 | `/root/.flagtree/flagtune_models`（41 MB，烘进镜像层，离线可用） |
| 编译缓存 | `/root/.cache/vllm`、`/root/.triton`（烘进镜像层，启动加速） |
| 新增开关 | `USE_FLAGTUNE=0`：直接用预调优库，避免 cost model 选新 config 后逐形状重编译 |
| 打包脚本 | `/mnt/cpfs/…/arex-2/bake-caches-into-image.sh`（`docker commit` 生成新镜像） |
| 产出镜像 | `…/ppu-plugin32-base:arex2-opt-tp2-20261127`（ID `046b9074…`） |

**验证（用打包镜像新建容器 `arex-2-opt-final-20261127` 后实测）**：

| 场景 | 首个 4K TTFT | 第二发 | autotune 行数 | 崩溃 |
|---|---:|---:|---:|---|
| 打包镜像 cold start（约 3 min 就绪） | **1.27 s** | 1.13 s | 0 | 否 |
| 新长度 5000 tokens | **1.35 s** | 1.13 s | 0 | 否 |

对照：同样保留 xgboost 但**不设** `USE_FLAGTUNE=0`（cost model 生效）时，首个 4K 需 172.3 s、
每个新长度 172–190 s（config 换新 + 重新编译），可用但不可接受。因此交付脚本默认
`USE_FLAGTUNE=0`（xgboost 仍保留安装，需要 cost model 时去掉该行即可）。

**打包/分发注意**：
- 预调优库是 **per-host** 的；把镜像分发到别的 Host 后，该 Host 首次启动应跑一次
  `warmup-arex2.sh` 重新建库（编译缓存同理按 Host 复用）。
- 镜像体积 65.6 GB（基础镜像 63.9 GB + 缓存层）。
## 9. 镜像内缓存能否直接复用（2026-11-27 实测）

用打包镜像 `:arex2-opt-tp2-20261127` **再起第二个全新容器**（同 Host PPU-167，卡 PPU1+PPU2，端口 18085）：

| 观测项 | 结果 |
|---|---|
| 启动到 health=200 | **100 s**（对比：无缓存冷启动 17–22 min） |
| autotune 行数 | **0** |
| 首个 4K 请求 TTFT | **1.277 s** |
| 第二发 / 新长度 5000 | 1.125 s / **1.343 s** |

同时与第一个容器（PPU4+PPU5，18084）并存运行，互不影响 ⇒ 同一镜像可并行多实例、共享只读缓存层。

**可直接复用的条件**：

| 变化维度 | 是否可直接复用 | 依据 |
|---|---|---|
| 同 Host、同镜像、同卡型，新容器 | ✅ 直接复用 | 本实验：100 s 启动、1.28 s 首发、0 autotune |
| 换 Host（同镜像同卡型） | ❌ 预调优库不命中 | 166 的库在 167 上仍 1006 行 autotune / 125.4 s ⇒ 该 Host 首次需跑 `warmup-arex2.sh` |
| 换镜像 / 驱动 / Triton 版本 | ❌ 失效 | 调优库文件名含 Triton 版本（`triton_3_6`），Triton/AOT 缓存按编译器版本分键 |
| 换模型权重或结构 | ❌ 形状变化 | 调优/编译缓存都是按 shape+dtype 键 |
| 未预热的新长度桶 | ⚠️ 可用但不最快 | 已烘编译缓存下首次 ~1.3 s（未烘时 ~22 s） |

**运行时写入落点**：镜像层只读，服务/预热产生的新条目写入容器可写层（`docker diff` 可见
`/root/.cache/vllm/torch_compile_cache/...` 被 copy-up）。因此：想在别的 Host 复用就把该 Host 的
warmup 结果**再 bake 一次**（`bake-caches-into-image.sh`），否则新条目只留在该容器里。
## 10. 事故与修正：镜像内的预调优库损坏（2026-11-27，pai-245 warmup 崩溃）

**现象**：pai-245 用镜像 `…:arex2-opt-tp2-20261127` 起服务 + warmup，worker 报
`(sqlite3.DatabaseError) database disk image is malformed`（INSERT 到
`mm_narrow_n_kernel_ppu_…_benchmark_v2` 表）→ EngineDeadError。

**根因**：打包时把**正在被写入的 SQLite 文件**直接拷进镜像，且镜像里保留了更早一次运行的
`-wal`/`-shm`（与替换后的 `.db` 不匹配）→ 数据库树结构损坏。读已有条目可能正常（167 上
服务能跑、首发 1.27 s），但新形状 INSERT 即崩。`integrity_check` 报大量
`btreeInitPage() returns error code 11` / `2nd reference to page` / `row missing from index`。

**修复**：
1. 抢救可读表 → integrity=ok 的库（219 表 / 23,639 行；2 张 mm 大表不可读被跳过，会在使用中重建）；
2. bake 流程重写为 `bake-caches-into-image.sh` + `00-control/harden-db.py`：
   停服 → `VACUUM INTO` → **integrity_check 门禁（不 ok 直接中止）** → 替换 → **删除 -wal/-shm** →
   备份 → `docker commit` → 再用临时容器复验镜像内 DB；
3. 重打镜像：`…:arex2-opt-tp2-20261127`（ID `52747671901c`），镜像内 DB `integrity=ok`（219 表 / 8.1 MB）。

**验证**：
- 167：修复后镜像启动服务 health=200，首个 4K 仍 ~1.3 s 级（DB 命中、autotune 0）。
- pai-245：换成干净库后服务正常启动；首个大请求 133.7 s（该 Host 未预热，属预期首次 autotune），
  **无 malformed、不崩溃**；跑完 `warmup.sh` 后首个 4K 降到 **0.34 s**，DB 增长到 257 表 / 25,448 行、integrity=ok。

**教训**：不要拷正在写的 SQLite；打包必须删 `-wal/-shm` 并加 integrity 门禁。
