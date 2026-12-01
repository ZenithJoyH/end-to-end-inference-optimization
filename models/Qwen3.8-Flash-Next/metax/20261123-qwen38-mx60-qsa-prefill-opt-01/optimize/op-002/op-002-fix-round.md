# op-002 修复轮：bitmap 成员判定 + 非升序验证（2026-11-23 18:00）

## 1. 根因硬证据：真实 chunk2+ 选择串不是升序

抓取：probe 加 `VLLM_FL_QSA_PROBE_SKIP=12` 跳过 chunk1 的 12 层，S1（8192 token）→ 存下 3 个 chunk2 call（`tensors/qsa_call012..014_rank0.pt`，rows=2048，valid_count 2048–2051）。脚本 `mono_check.py`（CPU numpy）：

| 文件 | rows | valid_count | 非单调行占比 | 逆序对占比 | 示例 |
|---|---|---|---|---|---|
| qsa_call012 | 2048 | 2048–2051 | **2045/2048 = 99.85%** | 0.81% | row1024 前 20 token：0,1,2,3,**16,17,18,19,32,33,...**（块 0,4,8,12,16…） |
| qsa_call013 | 2048 | 2048–2051 | 99.85% | 0.78% | row1024 从 token 1024 起，块 256,272,292,308… |
| qsa_call014 | 2048 | 2048–2051 | 99.85% | 0.78% | 同上，起点不同 |

即 **chunk2+ 的选择串按 indexer 打分排名排列**（块号跳跃、非单调）；chunk1 因为选择集恰好是前缀才"看起来升序"。这解释了上一轮"chunk1 12/12 bit-exact、chunk2+ 全错"。

## 2. 修复：与顺序无关的块号 bitmap 成员判定

主 kernel、smem 预算、env 开关、decode 回落均未改动；只重写 prep kernel：
1. 逐行把自身块列表写入 per-row 块号位图 `row_bits[group, TG, NB_WORDS]`（`atomic_or`）；
2. 同一遍对共享 `seen` 位图做 `atomic_or`，**用返回旧值判断本 lane 是否首个置位** → 顺序无关的 union 追加（`atomic_add` 计数器 + `cumsum` 分槽），彻底去掉升序假设与二分；
3. 行间插 `tl.debug_barrier()`，保证第 q+1 行能看到第 q 行的位；
4. union 建好后，对每个 union 块用位图 **O(1) 查 TG 位** 生成成员掩码。

位图规模：`NB_WORDS = cdiv(PAGE_TABLE_WIDTH*PAGE_SIZE/4, 32) = cdiv(16800,32) = 525`；TG=8 时 scratch ≈ 4.3 MB（每调用 `torch.zeros`）+ seen 0.54 MB，memset ≈ 0.01 ms。

## 3. 验证（全部通过）

### 3.1 合成：升序 vs 非升序（score-ranked，打乱块序）

`verify_ranked.py`（ranked = 取 512 个可见块 → `randperm` 打散 → 每块展开 4 token → 追加因果尾 token）：

| 用例 | rows | 结果 max_abs |
|---|---|---|
| ranked, shuffle=True | 8 / 64 / 512 | **0.0** |
| ranked, shuffle=True | 1029 / 2048 | **3.05e-05** |
| ranked-multireq（4 请求混合） | 2048 | **3.05e-05** |
| ranked, shuffle=False（升序对照） | 8/64/512/1029/2048 + 多请求 | **0.0** |
| dense（chunk1 前缀） | 2048 | **0.0** |
| ascending block（满额 2051） | 2048 | **0.0** |

> 非升序时 union 顺序由原子操作决定，online-softmax 求和顺序随之改变 → 与 op-001 不再是逐位一致，而是 1–2 个 bf16 ulp（3.05e-5，输出量级 ~1e-3）。这是结构性改动的固有量级（op-001 自身 vs fp32 oracle 也是 3.05e-5），远小于 2e-2 门槛。

### 3.2 真实 chunk2 索引（rows=2048，单 call）

`dbg_fixed.py` 直接喂 `qsa_call012` 的真实 `logical_indices`（合成 q/KV，同一 host 契约）：


    {"tg":"8","max_abs":0.0001373291015625,"mean_abs":8.695e-07,"ref_mean":8.678e-04,"n_bad":0}

max_abs = 1.37e-4、mean_abs 8.7e-7，无一行超过 2e-2。

### 3.3 服务内逐层（真实权重，`VLLM_FL_QSA_PACKED_CHECK=1` + S1 + S2）

`check-service-fixed.log`，97 条记录：

| call 区间 | 对应 | max_abs | mean_abs |
|---|---|---|---|
| 0–11 | chunk1 的 12 个 QSA 层 | **0.000000e+00（12/12 bit-exact）** | 0 |
| 12 | chunk2 首层（真实 score-ranked 索引） | 1.95e-03 | 2.11e-06（mean/ref = 7.3e-5） |

全 97 条：max_abs ≤ 1.95e-3，max_mean_abs = 2.11e-6；无 call 超过 2e-2。

## 4. 性能（同一 microbench，与 8 卡服务共卡，仅同条件相对比较）

| 配置 | median | 相对 op-001 |
|---|---|---|
| op-001（BM16/BN16/warps2） | 6.217 ms | 1.00× |
| **packed TG=8/BN16/warps2（bitmap 版）** | **2.896 ms** | **2.15×** |

bitmap prep 没有拖慢（上一版二分 prep 3.514 ms / 1.77×）：去二分后 prep 更便宜。
## 5. 服务 A/B 尝试：**失败（engine 崩溃），已回退 op-001**

把 `VLLM_FL_QSA_PREFILL_PACKED=1`（TG=8/BN=16，其余与 op-001 完全一致）接进 18080 后：

| 项 | 结果 |
|---|---|
| 启动 | OK：patch 10 个进程全部 `QSA packed prefill installed`，graph FULL 7/7，显存 47 666 MiB，health=200 |
| S1 warmup（8192/8 c2 n4） | **completed=0 / failed=4**（engine 在首个 2048-token chunk2 步崩溃） |
| 崩溃信息 | `Worker_TP2 ... torch.AcceleratorError: CUDA error: an illegal memory access was encountered`（其余 rank 同步 terminate） |
| 崩溃位置 | `num_computed_tokens=2048`（chunk2 第一步），即 packed kernel 在真实服务批上出现越界访存 |

**与 CHECK 模式的差异**：CHECK 模式（`VLLM_FL_QSA_PACKED_CHECK=1`，同样 S1+S2）跑完且数值干净，但那次每个 worker 只记录到 13 次 packed 调用（chunk1 12 层 + chunk2 1 层），说明大部分 prefill 步**没有**进入 packed（被条件挡回或批型不同）。无 CHECK 的 A/B 触发了更多批型，才暴露越界。
因此这条崩溃**不是数值问题**，而是某类真实批型下的索引越界；候选项（按可能性排序）：
1. `union_blocks` 追加越界：`base + ranks` 若超过 `MAX_UNION = TG*(NB_MAX+1)` 会写到下一 group（最后一个 group 即越界）。理论上每行 ≤513 块 × 8 行 = 4104 = 上限，但**行内若出现重复块**（同一行 idx 重复）会使 union 计数偏大，需实测确认；
2. `_build_groups` 假设 `token_to_req` 按 run 连续；若某批里同请求行不连续，会产生 size 很小/交错的组，`gz/gs` 与真实行对不上；
3. 位图索引：block id 上界用 `PAGE_TABLE_WIDTH*PAGE_SIZE/4`，若真实 token 超过该上界（例如 block_table 宽 168 × 400 = 67200，但 mamba/压缩比路径下 token 上界不同）会写越界。

**下一步（建议，1–2 小时内可闭环）**：
1. 离线用 `enforce_eager` + `CUDA_LAUNCH_BLOCKING=1` 复现（避开 8 卡服务），先打印真实批型的 `rows / token_to_req 唯一值 / num_groups / union_len max`；
2. 在 prep 里加显式 clamp：`base = min(base, MAX_UNION-1)` 且 `store(mask=is_new & (dst < MAX_UNION))`，把越界变成可见的丢数据（同时打日志），确认是否为 1；
3. 统计真实批的「每行块数」是否 > 513（重复块）——若是，union 上界改为 `TG*(NB_MAX+1)` 不足，应改成 `TG*(NB_MAX+1)` 后仍不够则说明单行块数上界估计错误；
4. 复现通过后再跑 CHECK 全量（期望 8 rank × 96+ call）→ A/B。
## 6. chunk2+ 真实 union 重叠度（新增，推翻 Phase A 的乐观值）

用抓到 3 个 chunk2 call（score-ranked 选择）按块级统计：

| TG | union/自身（mean / median） | 掩码覆盖率 mean | 覆盖率 p10 |
|---|---|---|---|
| 2 | **1.174 / 1.175** | 0.856 | 0.780 |
| 4 | 1.321 / 1.330 | 0.769 | 0.656 |
| 8 | 1.420 / 1.430 | 0.722 | 0.586 |
| 16 | 1.475 / 1.474 | 0.700 | 0.550 |

对比 chunk1（Phase A）：TG=8 时 1.006。结论：**chunk2+ 的重叠度显著更差**，预冻结门槛（≤1.15 @ TG=8）在 chunk2 不满足；
按该门槛应选 **TG=2（1.174 仍略超）/ TG=4（1.321 超）** —— 严格说只有 TG=2 接近门槛。
这与实测性能并不矛盾：TG=8 仍有 2.15×（M 利用率 8× 提升 > union 1.42× 放大），但**最优 TG 需要重扫**（TG=2/4 很可能优于 8）。
同时这些数据也**排除**了 A/B 崩溃的"union 越界"假设：实测 TG=8 的组 union 最大仅 940，远小于 `MAX_UNION=4104`。

## 7. 当前状态（收尾）

- 服务 18080 已恢复 **op-001（BLOCK_N=16）**：health=200、graph FULL 7/7、每卡 47 666 MiB、单请求推理正常；
- 容器 patch 目录已恢复（`__init__.py.pre-op002.bak`），`qsa_prefill_packed.py` / `qsa_prefill_probe.py` 已从容器移除（副本在 `analysis/op-002/`）；
- 未进服务：packed 在 A/B 配置下 engine 崩溃（illegal memory access），需先闭环。
