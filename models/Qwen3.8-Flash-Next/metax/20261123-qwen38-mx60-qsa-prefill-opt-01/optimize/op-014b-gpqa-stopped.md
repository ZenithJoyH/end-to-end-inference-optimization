# op-014b：GPQA 重跑按用户要求停止（run 无效）

时间：2026-11-27 13:20:36 (+08:00)，用户要求停止。

## 停止时状态

| 项 | 值 |
|---|---|
| run UUID | c3ca6d113b18406882882c96a92eab27（新缓存命名空间） |
| 进度 | **53/198**（约 26.8%） |
| 已跑时长 | 10:57:47 → 13:20:36，约 2h23m |
| 崩溃指标 | 服务日志 Xnack/ATU = 0、ERROR/Traceback = 0（最小规避生效，全程未崩） |
| 停止方式 | SIGTERM → SIGKILL lm_eval（formal_accuracy 先停；残留 zombie 随容器停止回收）；评测容器 `qwen38-gpqa-eval-prep` 已 stop（Exited 137，保留） |
| 分数/gate | **无有效分数**；53/198 < 198 完整集 → **gate 不可签发（incomplete/invalid）** |

## 产物保留

- 远端 `analysis/op-014/logs/formal-run.log`（停止时进度 53/198）、`analysis/op-014b/STOP.txt`（停止时间与原因）；
- run 目录 `analysis/op-009/gpqa-prep/runs/qwen38-mx60-gpqa198-full-c2-r2/c3ca6d11…/`（effective_config.json、frozen-inputs.json、部分 samples）；
- 响应缓存 `…/cache/…/c3ca6d11…/responses.sqlite_rank0.db`（部分完成，未复用旧 cache）。

## 服务已恢复生产默认

- pid 1431086、health=200、`--no-enable-prefix-caching`、native on、`VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_`；
- 8 个 worker 均完成 graph capture（日志 8 条 `Graph capturing finished`，进度 100%）；
- 评测容器已停止（保留容器与产物）。

## 当前精度状态

- **正式精度仍未通过/未完成**：上一轮 59/198 因崩溃 invalid；本轮 53/198 按用户要求停止，同样 invalid；
- 后续若继续：建议先完成 FlagGems 升级验证（`index` int32 溢出修复 #5882，master 已有；我们 11-06 版本没有），
  去掉黑名单复测崩溃形态 + 数值/性能回归后，再完整跑 198 题并签发 gate。
