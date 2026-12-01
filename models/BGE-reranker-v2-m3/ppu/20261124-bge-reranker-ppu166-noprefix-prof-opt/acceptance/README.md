# 20261124-bge-reranker-ppu166-noprefix-prof-opt / acceptance

**范围：`performance_only`（有界结论）。本模型只提供 `/rerank`、`/score`，没有 chat/completions
生成接口，项目正式精度/性能 runner 不适用于 chat 四场景；不签发 formal 验收。**

## 最终候选（op-005，A 方案，2026-11-25 定稿）

| 项 | 值 |
|---|---|
| 候选 | **op-005-aten-gemm-narrow：FlagGems ATen 层的 include 白名单路径** |
| 实现（原生化） | **plugin 原生平台配置**：`thead.yaml` 的 `flagos_whitelist` = 1812 个 `_FULL_CONFIG` 名（−8 个 GEMM 名）；worker 调用 `flag_gems.only_enable(include=whitelist)`，实际注册 **1085** 个 ATen 算子（native `enable` 注册 1809 个）。**无自定义环境变量、无代码补丁** |
| 语义（重要） | **不是“只排除 GEMM”**。op-006 审计证明：纯原生 blacklist（GEMM / index+to_copy / mapped G1–G8 / unmapped 357 op）上限约 **230 ms**，均无法达到本候选的 ~215 ms；收益来自 include 白名单注册集合及其对**运行时派发与编译图构成**的影响（R7b：编译产物 178→28 个 Triton kernel；R7c：缓存移植不迁移收益） |
| 配置产物 | `/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/thead-whitelist-20261125.yaml`（sha256 `b69910bc…cfbb8`，含 `flagos_whitelist` 的完整 thead.yaml；已应用到容器 `/opt` 唯一副本，原文件备份为 `03-opt/thead-original-backup.yaml`） |
| 启动脚本 | `/mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/start-model-opt-20261125.sh`（22 行，sha256 `a426932c…39f9`，硬编码端口 18080/卡 1，**不含任何自定义环境变量**） |
| 历史补丁 | `03-opt/narrow-aten-gemm.patch` 已废弃（原自定义 env + 代码补丁方案），仅留作历史证据 |
| 默认关闭回归 | 未设变量时 p50 236.4 ms / rps 206.1 / FlagTune 10 行，与 baseline 一致 |
| 容器/设备 | `bge-reranker-opt-20261124`（源容器复刻，image lineage verified / mount parity passed）；PPU1 |
| 服务 | vLLM 0.32.0 + vllm-plugin-FL，graph PIECEWISE，bf16，max-model-len 8192，prefix cache off，端口 18090 |

## 最终性能（R7d 稳态：warmup 2048 + 6 轮 × 128，取第 3–6 轮中位数）

| 指标 | native all-on（同轮对照） | **最终候选（include 路径）** | 变化 |
|---|---:|---:|---:|
| p50 | 247.1 ms（含 1 次 3.4 s stall；剔除后 ~242） | **214.8 ms** | **-13.1%** |
| p99 | 305.8 ms | **279.0 ms** | **-8.8%** |
| rps | 197.2 | **238.0** | **+20.7%** |
| 稳定性 | 6 轮中 1 次 3.4 s stall、1 次 258.6 ms | **6/6 轮 214.0–217.1 ms，无 stall** | — |

历史基线与早期候选口径对照：baseline 稳态 p50 237.2 / rps 205.8；候选在 warmup 512+5 轮口径为
216.3–218.3 ms，与 R7d 一致。

扩展 shape（warmup 96 + 3 × 64）：d1024 p50 **255.0 ms**（baseline 2081.1，-87.7%）；
d2048 p50 **573.0 ms**（baseline 1850.4，-69.0%）。

备选（superseded）：op-002 `USE_FLAGGEMS=0`，p50 209.8 / p99 274.6 / rps 243.8，单环境变量、
最简单，但注册面最广；保留作为回退/对照，不作为最终候选。

## 正确性与路径命中

- 正式精度 gate 不适用（无 chat/completions）；
- 候选数值（CPU FP32 transformers 参考，29 对冻结样本）：**max_abs_error 0.005952**（阈值 0.02），
  排序 **12/12** 一致；
- 路径命中：FlagGems oplist **11**、FlagTune mm 行 **0**、日志出现 `[FlagGems] ATen narrow exclusion active`；
- 默认关闭：未设变量时行为与 baseline 一致（见上表）。

## op-006 审计结论（支撑本候选语义）

1. native 反向排除的完整二分（mapped 367 op + unmapped 357 op，R1–R7d）**全部无法在 B2 的
   230 ms 之上继续下降**，纯原生 blacklist 上限 ~230 ms；
2. 两路径编译产物差异显著（178 vs 28 个 Triton kernel、24 vs 7.7 MB 缓存），但缓存移植
   （native+op005 cache 228.8、op005+native cache 215.9）**不能迁移收益**；
3. 因此 op-005 的收益是 include 白名单路径的运行时注册/派发 + 编译图构成效应，
   **不能再表述为“GEMM-only 排除”**。

## 未完成项与风险

1. 上游 patch 整理与**跨模型/平台验证**未做；补丁目前只在远端证据目录，未进入共享源码/PR。
2. `only_enable(include=...)` 依赖 `flag_gems._FULL_CONFIG`（补丁含 fallback：不可用时回退默认 enable，
   不会更差），需在 PR 前确认目标 FlagGems 版本的兼容范围。
3. 未覆盖：>512 batch、满 8192 上下文并发、fp16、多卡；默认关闭回归只在本 host/model 实测。
4. 与 op-002 相比仍有约 5 ms 差距；若上游不接受 include 白名单路径，可直接退回 op-002。

## 部署方式（2026-11-25 原生化后）

1. **配置**：`thead-whitelist-20261125.yaml` 已覆盖到容器内唯一插件副本
   `/opt/vllm-plugin-FL/vllm_fl/dispatch/config/thead.yaml`（1812 项原生 `flagos_whitelist`）；
   原文件备份在 `03-opt/thead-original-backup.yaml`。容器中不再保留第二份 plugin 副本。
2. **启动**（不需要任何自定义环境变量）：

```bash
docker exec -d bge-reranker-opt-20261124 bash /mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/start-model-opt-20261125.sh
```

脚本仅含 PPU 环境 source、`CUDA_VISIBLE_DEVICES` 与冻结的 `vllm serve` 参数
（pooling / classify / bf16 / max-model-len 8192 / PIECEWISE / --no-enable-prefix-caching），
端口/卡可用 `PORT`/`CARD` 覆盖。实测：`/health` 200、`/rerank` 200、oplist 11、FlagTune 0。

3. **回退**：恢复原 thead.yaml（删除 `flagos_whitelist`，保留 `flagos_blacklist: []`）并重启。

## 请求方式（2026-11-25 实测，服务端口 18080）

服务与宿主机共享网络（`network host`），宿主机上直接用 `127.0.0.1:18080`；外部访问用宿主机 IP
（本机 `10.12.0.166`，需网络可达）。模型名固定 `BGE-reranker-v2-m3`。

可用接口（`/openapi.json`）：`/rerank`、`/v1/rerank`、`/v2/rerank`、`/score`、`/v1/score`、
`/classify`、`/pooling`、`/tokenize`、`/detokenize`、`/v1/models`、`/health`、`/ping`、`/metrics`、`/version`。

```bash
# 1) 健康检查 / 模型列表
curl -s http://127.0.0.1:18080/health
curl -s http://127.0.0.1:18080/v1/models

# 2) 重排（最常用）：query + 多个文档，返回按分数降序的 top_n
curl -s http://127.0.0.1:18080/rerank -H 'Content-Type: application/json' -d '{
  "model": "BGE-reranker-v2-m3",
  "query": "What is BGE reranker?",
  "documents": ["BGE reranker is a cross-encoder reranking model.", "Weather is sunny today."],
  "top_n": 2
}'

# 3) 打分（单对）
curl -s http://127.0.0.1:18080/score -H 'Content-Type: application/json' -d '{
  "model": "BGE-reranker-v2-m3",
  "text_1": "What is BGE reranker?",
  "text_2": "BGE reranker is a cross-encoder reranking model."
}'

# 4) 打分（批量，两条列表长度需一致）
curl -s http://127.0.0.1:18080/score -H 'Content-Type: application/json' -d '{
  "model": "BGE-reranker-v2-m3",
  "text_1": ["q1", "q2"],
  "text_2": ["d1", "d2"]
}'
```

实测返回（节选）：`/rerank` → `{"results":[{"index":0,"document":{...},"relevance_score":0.9998}, ...]}`；
`/score` → `{"data":[{"index":0,"object":"score","score":0.9998}]}`；单条 `text_1/text_2` 与
批量列表两种写法都支持；`/v1/rerank`、`/v1/score` 与不带版本号的结果一致（OpenAI 风格别名）。
`/classify` 走 chat 风格入参（需要 `input`/`messages`），一般直接用 `/rerank` 或 `/score` 即可。

压测脚本（本案例工具，位于远端 `00-control/rerank_perf.py`）：

```bash
python3 /mnt/cpfs/baai-ea/flagos/jinghao/BGE-reranker/opt-20261124/00-control/rerank_perf.py \
  --base-url http://127.0.0.1:18080 --model BGE-reranker-v2-m3 \
  --query-tokens 64 --doc-tokens 512 --docs-per-request 1 \
  --concurrency 64 --num-requests 128 --warmup 1024 --rounds 3
```

## 回退入口

去掉启动环境变量 `VLLM_FL_FLAGOS_ATEN_EXCLUDE`（或回退该 patch）并重启即恢复 baseline 行为
（已实测：p50 236.4 / rps 206.1）；或改用 op-002 的单变量 `USE_FLAGGEMS=0`。
容器 `bge-reranker-opt-20261124` 可随时删除；源适配容器 `bge-reranker` 全程未修改。

## 已知无害日志（启动时）

启动日志中会出现约 **245 条** `Attempted to load weight ... torch.float32 into parameter
torch.bfloat16` 的 WARNING：

- 原因：模型 `config.json` 为 `torch_dtype: float32`、`model.safetensors` 全部为 F32（393 个张量），
  而服务以 `--dtype bfloat16` 启动；vLLM 在建好 bf16 参数后逐张量做 fp32→bf16 转换，并在
  `vllm/model_executor/models/utils.py:334` 对“收窄转换”打一条 warning（每个张量一条）。
- 性质：**无害**，转换只发生在加载阶段；服务计算是 bf16，且与本案例全部性能/精度测量的口径一致。
- 对照：2026-11-24 的 baseline 日志同样每次启动 245 条 → 与白名单候选无关。
- 若想消除：可先把 checkpoint 预转成 bf16 另存一份再服务（加载更快、无 warning）；不建议改用
  `--dtype float32`（显存翻倍、变慢）或压低日志级别（会掩盖真实告警）。

## 适用边界

- 仅适用于本案例 host/卡/端口/容器与已测 shape；跨平台或其他 pooling 模型需重新验证。
- 结论为延迟优先下的端到端服务测量，不等价于 chat 场景四场景 formal 验收。