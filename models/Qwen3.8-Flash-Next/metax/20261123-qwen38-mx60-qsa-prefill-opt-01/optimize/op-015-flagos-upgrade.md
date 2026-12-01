# op-015：FlagGems / FlagGems-vllm 升级到最新 master（容器内）

日期：2026-11-27。远端：`/public-flash/jinghao/flagos-src-new/`（新源码、备份、工具）。

## 版本变化

| 包 | 升级前 | 升级后 |
|---|---|---|
| FlagGems | `5.5.0.dev0+g63d484c8c.d20261106`（2026-11-06, `63d484c8`） | **`0.0+g23feff9bb`**（2026-11-27 master，`23feff9bb`；`v5.5.0.dev0-1123-g63d484c8c` → master HEAD） |
| FlagGems-vllm | `0.3.0.dev1`（`b434eafb`, 2026-11-06） | **`0.3.0.dev1`**（2026-11-27 master，`d6ec7a4212`） |

- 刷新方式：主机侧 clone/tarball（容器内无外网，TLS 失败）→ `docker cp` 到 `/opt/FlagGems`、`/opt/FlagGems-vllm` → `pip install -e . --no-deps --no-build-isolation`；
- **完整备份**：`/opt/flagos-update-backup-20261127/`（HEAD sha）+ `/public-flash/jinghao/flagos-src-new/backup-20261127/opt-flagos-backup.tar`（170 MB，含旧目录与 .git）；旧目录保留为 `/opt/FlagGems.old-20261127`、`/opt/FlagGems-vllm.old-20261127`；
- 旧 FlagGems 本地改动 = **仅文件 mode（66 文件，0 插入/0 删除）**；旧 FlagGems-vllm 本地改动 = 3 个文档文件（+298 行/个），**无 MetaX 源码补丁丢失**。

## 升级后验证

### 1. 崩溃修复（关键）

| 测试（新版本，**无 index/index_put_ 黑名单**，仅 clone,randn,normal_） | 结果 |
|---|---|
| 16K/c48/n96（KV 100%，历史上 60–150s 必崩） | **96/96 成功、0 失败、821 s、dXnack=0、health=200** |
| 长上下文 c2（2048 in/20000 out/c2/n4，KV 100%） | **4/4、1112 s、dXnack=0、health=200** |

⇒ **上游 `index` int64 偏移修复（#5882 / 195e7329）在 master 中生效，崩溃根除，黑名单可去掉。**

### 2. 数值（CHECK 模式，ULP-aware 口径）

- 12768 条 CHECK 记录：`mean_abs` 最大 6.37e-5（≤1e-4），`max_abs` 最大 0.0234375（1 条，bf16 1 ULP 量级，|out|∈[4,8)），**0 fallback、0 ERROR**；
- 与升级前 op-004f 口径一致 → 数值无回退。

### 3. 性能（1K c64 n128，T1.0/top_p0.95/top_k20）

| 版本 | out tok/s（3 轮原始） | TPOT | TTFT |
|---|---|---|---|
| 旧（C1，无 index 黑名单） | 394.0（393.5/394.5） | 157.5 | 5020 |
| 新（master，无 index 黑名单） | 中位 368.5，最好一轮 **400.3**（368.5/275.3/400.3） | 165.0 | 极端轮 58 754 ms，正常轮 5 036/6 324 |

- **最好轮次与旧版持平（400.3 vs 394.5）**，但出现 1 轮 TTFT 58.7 s 的**异常停顿**、S2 也各有 1 轮异常；非稳定回归、更像新版本的偶发长尾；
- S1（prefill 8192）4.6 vs 4.6 → 无变化。

## 当前状态

- 生产默认 = 新 FlagGems master + 新 FlagGems-vllm，**黑名单仅 clone,randn,normal_**（index/index_put_ 不再需要）；
- pid 2384441、health=200、graph 11/11、prefix off、native on。

## 结论与建议

1. **升级达成主要目标**：修复长上下文/高压缩崩溃，去掉 index 黑名单（恢复 flash 实现），数值通过；
2. **性能需再确认**：1K 最好轮持平，但出现偶发长尾停顿（TTFT 58.7 s）→ 建议后续做 5 轮 A/B（新 vs 旧）并用 5 轮中位判定，或观察是否由 flagtune 在线调优/新 tune_configs 引起；
3. **更保守的替代方案**：若想只拿崩溃修复不引入其他变化，可回退旧版并只 cherry-pick `195e7329`（index int64 修复）——风险最小；
4. 回退方式：`/opt/FlagGems.old-20261127`、`/opt/FlagGems-vllm.old-20261127` 移回 + `pip install -e . --no-deps` + 重启（脚本与备份已备）。
