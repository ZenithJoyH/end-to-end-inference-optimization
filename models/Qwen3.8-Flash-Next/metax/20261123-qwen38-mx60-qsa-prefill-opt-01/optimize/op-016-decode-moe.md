# op-016：新 FlagGems 环境下 decode 再基线 + MoE 小 batch tile 调优（已生效）

experiment-id: 20261127-op016-decode-moe；日期 2026-11-27。远端：analysis/op-016/、/public-flash/jinghao/flagos-src-new/。

## 环境

- FlagGems `0.0+g23feff9bb`（master 2026-11-27，含 index int64 修复）、FlagGems-vllm `0.3.0.dev1`（master）；
- 黑名单仅 `clone,randn,normal_`；生产 argv 不变（TP8/65536/seqs64/MBT8192/KV 10 GiB/prefix off/native on）。

## Phase A：新环境 decode 基线（1024 in / 1024 out）

| c | TPOT mean (ms) | out tok/s |
|---|---|---|
| 1 | 21.23 | 25.1 |
| 2 | 30.69 | 37.9 |
| 4 | 32.94 | 44.4 |
| 8 | 39.98 | 44.9 |
| 16 | 63.27 | 75.4 |
| 32 | 97.58 | 105.6 |
| 64 | **155.47** | 166.7 |

- 与旧环境（c1 24.68 / c8 43.36 / c32 96.22 / c64 154.52）相比：**低并发略好（c1 21.2 vs 24.7）、高并发持平**；
- 正式 1K c64 n128 基线（新环境）：**out 391.7 / 393.0、TPOT 157.9 / 158.3 ms、TTFT 5082 / 5163 ms**。

## Phase B：MoE 单层成本与 tile 扫描（离线 microbench）

- M=64（=1K c64 的 decode 批）单层 MoE：默认 tile（bm16/bn64/**bk128**/w4/s3）**1.1466 ms**；
- M 扫描（M=1/2/4/8/16/32/48/64）：0.4634 / 0.4613 / 0.4541 / 0.4749 / 0.7378 / 0.9283 / 1.1003 / 1.1551 ms；
- tile 扫描（216 组合，gemm1/gemm2）最优 = **BLOCK_SIZE_K 128→64**：**0.8366 ms（1.371×）**，数值逐位一致（maxerr=0）。
- 结论：M≤8 时 MoE 几乎是固定成本（~0.46 ms，受专家数/调度支配）；M=64 时 K tile 过大导致冗余加载 → **K=64 更优**。

## Phase C：应用调优（生产生效）

- FlagGems-vllm 的 MoE 配置来自 **embedded config table**（`_metax/utils/configs/fused_moe_config.yaml`，原来该路径不存在 → 一直走 default heuristic）；
- 新增该文件（基础表 + **MetaX_C550** 段），键 `E,N,None,0,0`（E=64/512、N=640/1280/2560）网格 M=1…16384：
  - **M≤64 → BLOCK_SIZE_K=64**（其余保持默认）；
  - M>64 → 默认值原样（prefill 不受影响）；
- 安装脚本：`/public-flash/jinghao/flagos-src-new/install_metax_moe_tuned.sh`（sha256 `7484a58c…6776`）、配置源 `metax_moe_sec.yaml`（sha256 `7673343a…2202`）；回退 = 删 `_metax/utils` 目录。

### A/B 结果（同日、同 argv，唯一差异 = MoE tile）

| 场景 | 基线（default tile） | 调优后（bk64 @M≤64） | Δ |
|---|---|---|---|
| **1K 1024/1024 c64 n128** | out **391.7 / 393.0**、TPOT **158.3 / 157.9** | out **402.2 / 404.9**、TPOT **153.2 / 153.2** | **out +2.8%、TPOT −3.1%** |
| S1 8192/8 c2 n4 | out 4.6、TTFT 2868 | out 4.8、TTFT 2749 | 无退化（+4% out / −4% TTFT） |
| S2 4096/8 c8 n8 | out 2.2–9.1（噪声大） | out 12.5、TTFT 3321 | 噪声区间内 |

- 一致性校验：MoE 约占 step 的 11%（旧 profiling 4.9/45.1 ms）→ 1.37× 理论 −2.9% TPOT，实测 **−3.1%**，与理论吻合。

## 结论与剩余空间

1. **MoE tile 调优收益已兑现（TPOT −3.1%、out +2.8%），且数值不变**，已作为生产默认（重启后生效）；
2. MoE 剩余空间有限：即便 MoE 降到 0 也只再省 ~8% TPOT；下一步主杠杆转移到 **dense GEMM（linear_kernel）+ TP8 AllReduce + attention**；
3. 复现/回退：安装脚本与配置源已固定；回退删目录并重启即可。

## 当前状态

- pid 2791137（宿主）、health=200、graph 11/11、prefix off、native on、黑名单 `clone,randn,normal_`、MoE tuned（bk64@M≤64）。
