# op-014：GPQA 198 重跑（带最小规避）— 已启动

experiment-id: 20261127-op014-gpqa-rerun；日期 2026-11-27。远端：analysis/op-014/。

## 启动事实（已核验）

- 精度模式服务：prefix on + 最小规避 `VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_` + native；
  宿主 pid 1302454 / start_ticks 868868747；argv 26 项与生产实例仅差 `--no-enable-prefix-caching`→`--enable-prefix-caching`，env 17 项 diff 为空；
  health=200、graph 11/11、max_model_len 65536、mamba align 生效、ERROR=0、KV 778,855 tokens（11.88×）；
- manifest 重建 SHA `ee8a018a…42afb`（model_sha256 `db8785e0…`，144 文件/360,023,341,998 B 复核一致后复用）；**preflight PASS**；
- run UUID `c3ca6d113b18406882882c96a92eab27`，新缓存命名空间（未复用旧 cache），启动 10:57:47；
- 11:10 进度 9/198，两进程存活、Xnack 0 增量；预计 **21:00 ~ 次日 03:00** 完成。

## 为什么这次不会复现 13:37 崩溃

- 崩溃根因（op-012）：FlagGems `aten::index`/`index_put_` 生成 kernel 在长上下文/高压缩运行时上下文 Xnack；
- 最小规避（op-013）：16K/c48（KV 99.9%）不崩 + 长上下文 c2 两轮 0 Xnack + 主场景性能无退化；本轮 GPQA 服务已带该黑名单。

## 出分与 gate 口径（op-014b 执行中）

- 分数必须按 **198 分母**（timeout 计入错误），并披露 max_gen_toks=62000 vs 上游 96000 的预算缩减与触顶题数；
- gate 用已修复的 acceptance 工具（timeout/无效样本 → incomplete 拒绝，分母从 samples 重建），不得复现上轮 57/59 虚高；
- 完成后恢复生产默认（prefix off + native + 最小规避黑名单）并停评测容器。
