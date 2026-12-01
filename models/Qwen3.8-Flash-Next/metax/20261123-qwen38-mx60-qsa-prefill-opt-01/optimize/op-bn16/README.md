# op-bn16 实施记录：QSA splitk prefill BLOCK_N=16（默认开启）

experiment-id: 20261123-op001-qsa-splitk-bn
归属：`operator/improve`（tile/共享内存 → occupancy；改动在 vllm-plugin-FL 的 MetaX patch，vLLM 源码只读）
容器：qwen3.8-flash-opt-20261123（私有 writable layer，`/opt/vllm-plugin-FL` 不在共享挂载内）

## 1. 改动文件与身份

| 项 | 值 |
|---|---|
| 文件（容器内） | `/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qwen4_exp_qsa_metax.py` |
| 改动前 sha256 | `4bd92cc6acabe28f69318fdbdd1853791a3477319297ff1d204d27a5f3a8e57d`（备份 `.py.pre-bn16.bak`） |
| 改动后 sha256 | `767dcbc24f794a74bdfc551edc2f503a86e06c9d05532acdbb33ab760b239e01` |
| 完整 diff | `analysis/op-bn16/plugin-bn16.diff`（95 行） |
| plugin 仓库 | git HEAD 154bded；该文件为 untracked 新增文件（不是 git 修改），所以用 diff -u 对备份取证 |
| 共享脚本 | `/public-flash/jinghao/qwen3.8-flash/start-model.sh` 未改，sha256 `d7c9b1a3…b37de7` |

## 2. 改动摘要

在 `_PadBlockMKernel._patched()`（launch 与 JIT warmup 两条路径共用的 kwargs 变换）里：

1. 新增环境变量 `VLLM_FL_QSA_SPLITK_PREFILL_BN`：
   - 未设 / 空 / 非法 → **16**（默认，候选生效）；
   - `16` → 16；`32` → 32（回退到改动前行为）；
   - 非 16/32 的合法整数会按默认 16 处理并打 WARNING（避免误设成 8/64 之类的未验证值）。
2. `NUM_SPLITS == 1`（prefill / verify 单 split 路径）→ `new_bn = min(_prefill_block_n(), block_n)`；
   `NUM_SPLITS > 1`（decode，如 splits=64）→ 保持 `min(32, block_n)`。
3. 保留 `BLOCK_M = max(16, …)`、`num_stages = 1`。
4. `NUM_TILES` 仍按**实际 BLOCK_N** 重算（`cdiv(PAGE_TABLE_WIDTH*PAGE_SIZE, new_bn)`）：
   BN16 → 4200（168×400/16），BN32 → 2100。launch 与 warmup 走同一 `_patched`，天然一致。
5. 文件头注释写明默认值与回退方式；`apply()` 的启动日志新增 prefill BLOCK_N 一行，便于服务侧取证。

回退方式（二选一，均无需改代码）：
- 重启服务时加环境变量 `VLLM_FL_QSA_SPLITK_PREFILL_BN=32`；
- 或恢复备份文件 `qwen4_exp_qsa_metax.py.pre-bn16.bak`（sha256 4bd92cc6…）后重启。

## 3. 离线编译与元数据验证（单进程，GPU0）

脚本：`analysis/op-bn16/validate_offline.py`；日志：`validate-offline-default.log`、`validate-offline-bn32.log`。

| env | 路径 | 输入 (BN/BM/splits) | 有效 BN | BM | stages | NUM_TILES | smem | blocks/AP | Triton 编译产物 shared |
|---|---|---|---|---|---|---|---|---|---|
| 未设 | prefill | 64/4/**1** | **16** | 16 | 1 | **4200** | **24576 B** | **2** | **24576 B / num_warps=2** |
| 未设 | decode | 32/4/**64** | 32 | 16 | 1 | 2100 | 40960 B | 1 | 40960 B / num_warps=2 |
| =32 | prefill | 64/4/1 | 32 | 16 | 1 | 2100 | 40960 B | 1 | 40960 B / num_warps=2 |

- `ensure_patches() errs: {}`；启动日志确认 `splitk prefill BLOCK_N=16 …`。
- wrapper 实际 launch grid = (2048, 1, 1)，路径无异常。
- oracle（fp32 gather）：BN16 `max_abs=3.0518e-05 mean=1.04e-06`；BN32 `max_abs=3.0518e-05 mean=1.04e-06`。
- 运行时 kwargs 抓取（`capture_kwargs.py`，cf. `capture-kwargs.log`）：
  prefill `{BN:16, NUM_TILES:4200, NUM_SPLITS:1}`；decode `{BN:32, NUM_TILES:2100, NUM_SPLITS:64}`。

编译耗时（冷 Triton cache，独立进程，`compile_time.py` / `compile-time.log`）：

| 配置 | 首次 launch（含 JIT） | 稳态 median |
|---|---|---|
| BN16 warps2 | 1.76 s | 6.342 ms |
| BN16 warps4 | 1.66 s | 6.998 ms |
| BN32 warps2 | 2.02 s | 65.960 ms |
| BN32 warps4 | 2.15 s | 55.912 ms |

## 4. 服务内 A/B

见 `ab-bn16.md`（同目录）。结论：S1 TTFT mean −16.3%（median −41.7%）、S3 TPOT −0.28%、
3/3 固定 prompt 逐字节一致 → **保留候选**，服务当前运行 BLOCK_N=16。

## 5. 产物清单（本目录）

| 文件 | 说明 |
|---|---|
| `plugin-bn16.diff` | plugin 改动完整 unified diff |
| `plugin-sha256.txt` | plugin/脚本/microbench 的 sha256 |
| `apply_patch.py` | 打补丁脚本（含备份逻辑） |
| `validate_offline.py` / `validate-offline-*.log` | 离线元数据 + oracle 验证 |
| `capture_kwargs.py` / `capture-kwargs.log` | 运行时 prefill/decode kwargs 抓取 |
| `compile_time.py` / `compile-time.log` | 冷 cache 编译耗时 |
| `numeric_probe.py` | 固定 3 prompt 数值一致性 probe |
| `20_start_service.sh` / `start-generated-*.sh` | 服务启动包装（复用 baseline 命令，仅加 env 与日志名） |
| `21_ab_run.sh` / `23_supp_rounds.sh` | 交替 A/B driver / 补充轮 driver |
| `22_identity.sh` / `service-identity-bn16.txt` | 服务身份核验 |
| `summarize_ab.py` / `ab-summary-bn16.md` | A/B 汇总表 |
| `ab-bn16-driver.log` / `ab-bn16-supp.log` | A/B 执行时间线 |
