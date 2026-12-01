# op-010：GPQA 198 正式精度开跑（prefix-on 服务 + 全量后台运行）

状态：**RUNNING（后台运行中，本记录不等结果）**。日期：2026-11-26。执行子 Agent：op-010。
远端产物：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-010/`（主文档 `gpqa-run-launch.md`，SHA `14ec2abe…803f`）。
上游准备（未改动）：`analysis/op-009/gpqa-prep/`（contract schema3/threshold 0.88、llm_config c2/max_gen_toks 62000 冻结）。

## 结论（5 行）

1. **prefix-on 服务身份 + preflight**：容器 `qwen3.8-flash-opt-20261123`/18080，宿主 pid **3731795**、start_ticks **860217326**；argv/env 与生产默认逐字相同，唯一差异 `--no-enable-prefix-caching` → `--enable-prefix-caching`；health=200、graph **11/11**、max_model_len **65536**、显式 flag=1、日志 ERROR=0；prefix-on 后 mamba cache mode `align` 实际生效（off 时的强制 `none` warning 不再出现）；`model_sha256=db8785e0…a685`（144 文件/360,000,192,888 B 全量实测，2m59s）；manifest SHA `87e091c3…265d`；`--preflight-only` **PASS**（EXIT=0，日志 SHA `1fe91a5d…832c`）。
2. **run UUID/目录与日志**：run UUID **`c45ac49f84f4499c87f45ede245cd058`**；目录 `analysis/op-009/gpqa-prep/runs/qwen38-mx60-gpqa198-full-c2/c45ac49f84f4499c87f45ede245cd058/`；日志 `analysis/op-010/logs/formal-run.log`；启动 **2026-11-26T11:03:58+08:00**；容器 `qwen38-gpqa-eval-prep`（image `sha256:1396e5d6…7ce3`），容器内 `formal_accuracy` pid 1221 / `lm_eval` pid 1385。
3. **当前进度与预计完成**：11:07:54 实测 **7/198** 完成（tqdm 6/198），进程存活、无 ERROR、服务 health=200、进度单调增长；正式档 c2/62000 预计 **10–16 h** → **2026-11-26 21:04 ~ 2026-11-27 03:04 (+08:00)**。
4. **监控命令**：①进度 `ssh mx-60 "grep -ao '[0-9]\{1,3\}/198' <log> | tail -1"`；②精确完成数 = 响应缓存 `responses.sqlite_rank0.db` 表 `unnamed` 的行数；③存活 `docker exec qwen38-gpqa-eval-prep pgrep -af 'lm_eval|formal_accuracy'`；④健康 `curl 127.0.0.1:18080/health`；⑤异常 `grep -nE 'ERROR|Traceback|FAIL:' <log>`。判成功标志：日志末出现 `Frozen score met or exceeded the threshold: .../run-record.json`。
5. **失败情况**：无。启动即成功（未重试）。**待办**：运行结束后核对 lm-eval 0.4.8 原生 results 结构 / `verify_result_provenance`（若因旧封装结构差异被拒，走 `--finalize-run`，不改分数/不伪造版本）→ `acceptance.py issue/check` 签发 gate → 记录分数与 threshold 0.88 对比并**披露生成预算缩减**（上游 96000 → 本地 62000，6/198 题触顶，token 量约降 5%）→ 回退 `commands/rollback-prefix-off.sh` 恢复生产默认 prefix-off。

## 关键证据（远端 analysis/op-010/）

| 内容 | 路径 / SHA-256 |
|---|---|
| 实测 manifest | `configs/service-manifest.json` `87e091c3b8a3a771b1e7028c61fbf64446b61815ea48f67886aea3393918265d` |
| 模型清单 | `evidence/model-manifest.json` `db8785e0355c71ce0dc1a322b7e2cf87eb3aa258265e911568dcf30005baa685` |
| 运行时身份 | `evidence/runtime-evidence.json` `6b182ade54dc16bbd48c28178ff7ddb72369f844885defed4053f5a6da55f75b` |
| 切换前状态 | `evidence/service-restart-before.json` `62fda94c22e47afffa3054a4ad8c41fcdaf7e663bd7f60c63b5cdd0b59c2b93e` |
| 启动记录 | `evidence/run-launch.json` `3df6678b15d7c6a09eeec6f566c034c02cca9d652d77ac7ee473caf7e2a1553d` |
| preflight 日志 | `logs/preflight-prefix-on.log` `1fe91a5d9f10fc05281adc2915083002d854b354d836ee4ca4d3a2b7a819832c` |
| 服务日志（live） | `logs/server-op010-gpqa-prefix-on.log` |
| 运行日志（live） | `logs/formal-run.log` |
| 切换/回退脚本 | `commands/launch-prefix-on.sh` `efce4f74…6288` / `commands/rollback-prefix-off.sh` `f79d3115…5675` |

## 备注

- 宿主 pid 与容器命名空间 pid 不同（日志中的 `pid=` 为容器口径）；manifest 记录宿主 /proc 口径。
- KV cache：778,855 tokens / 11.88x（prefix-off 为 797,290 / 12.17x，差异源于 mamba align 生效后的 page 对齐）。
- 本轮未改 `/opt/vllm`、未改共享脚本、未 stop 其他容器；服务重启仅 18080 实例，已记录旧/新 pid 与 start_ticks。
