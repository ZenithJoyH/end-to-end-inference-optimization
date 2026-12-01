# Qwen3.8-Flash-Next / MetaX / mx-60：QSA prefill 热点优化（case 01）

状态：in_progress（op-001/003/004b/004c/004d 已保留；op-004e 稳定复测收敛；formal 化进行中：门禁口径修订 + 生产 CHECK 重跑）。开始：2026-11-23。`acceptance_scope=performance_only`（正式精度 `not_run`）。

> 契约漂移说明（2026-11-25 修正）：§2 原表记录的是 **case 起点**配置（MBT2048/seqs32）。自 op-003 起实际服务已是 **MBT8192/seqs64**，自 op-004d 起叠加 native 路径 env；已在 §2 增加"当前运行契约"一栏，避免验收口径与运行事实不一致。

## 1. 任务与证据来源

承上一轮（`../20261120-qwen38-mx118-noprefix-profile-01/`）的 profiling 结论：
非 prefix cache、图模式（FULL_DECODE_ONLY）、TP8 下，**Prefill 的唯一主瓶颈**是
`_qsa_sparse_paged_gqa_splitk_kernel`（median 33.5 ms/次、占 prefill 剔除离群设备时间 72.1%、
grid `[2048,1,1]`、smem 40960 B、256 reg/thread、occupancy 6%、num_splits=1）。
本 case 在 mx-60 上继续做该热点的单变量优化。

环境变更：用户 2026-11-23 将环境迁到 mx-60 并启动相同容器 `qwen3.8-flash`
（镜像 `harbor.baai.ac.cn/flagos-inner-models-release/metax-plugin32-qwen3.8-flash:202611231300`）。
mx-60 的 8 卡原被 `hy4-1022`（其他任务）占满，经用户明确批准后停止该容器以释放 GPU（仅本次授权范围）。

## 2. 冻结契约（本轮）

| 项 | 值 |
|---|---|
| 主指标 | prefill-heavy 场景 `S1` 的 TTFT（mean）与 input-token 吞吐；其次 `S2` |
| 守护指标 | `S3` mixed 的 TTFT/TPOT/output 吞吐、decode TPOT、显存、正确性（同 prompt 输出一致性、logprob 差 ≤0.02 口径） |
| 场景 | S1: 8192 in / 8 out / c2 / n4；S2: 4096 in / 8 out / c8 / n8；S3: 1024 in / 1024 out / c8 / n8（/v1/completions，random dataset，ignore_eos，seed 1234，temperature 0） |
| 服务配置（**case 起点契约，历史对照用**） | TP8 BF16、max-model-len 65536、max-num-seqs 32、max-num-batched-tokens 2048、KV 10 GiB、`--mamba-cache-mode align`、FULL_DECODE_ONLY、**--no-enable-prefix-caching**、端口 18080 |
| 服务配置（**当前运行契约，2026-11-24 起**） | 自 op-003 起 **max-num-seqs 64、max-num-batched-tokens 8192**；自 op-004b/004c/004d 起 native 默认 env：`PREFILL_NATIVE=1 / FUSED_PREP=1 / COMPACT_KV=1 / CAP=4096 / BITMAP=bt / SPARSE_COPY=1 / COPY_FUSED=1 / FUSE_GATE=1 / MIN_ROWS=1280`；graph 11/11；其余（TP8、65536、KV 10 GiB、prefix off、无 async）不变 |
| 对照方式 | baseline / candidate 均在同一优化容器、同配置、同 workload、无 profiler；**性能判定用 3–5 轮中位数 + IQR/中位 ≤20% 的收敛检查**（2026-11-25 起） |
| 允许改动 | vllm-plugin-FL 任务私有副本（metax patches）、FlagGems/FlagGems-vllm（如需要）、FlagTree 私有构建；**vLLM 源码只读**（默认通过 Plugin 侧包装/替换 kernel launch 实现） |

## 3. 目录

- 环境与基线：`optimize/mx60-env-baseline.md`
- QSA 源码分析与实验设计：`optimize/qsa-prefill-analysis-01.md`
- 算子实验记录：`optimize/op-*.md`
- 远端：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/`

## 4. 当前进展（2026-11-23）

| 项 | 状态 |
|---|---|
| 环境隔离 | image_lineage=verified、mount_parity=passed（严格模式）；见 `optimize/mx60-env-baseline.md` |
| 无 profiler 基线 | S1/S2/S3 各 3 轮（S3 另有 5 轮）；见同上 |
| 热点源码分析 | `optimize/qsa-prefill-analysis-01.md`（更正 group=3、BLOCK_M=16、BN=32、TOPK=2051、block_size=400） |
| microbench | `optimize/microbench-run-01.md` + `optimize/quiet-rerun.md`：production 65.86 ms vs BN16 6.34 ms（**10.39×**，3×独立进程离散 0.11%）；oracle 3.05e-5 |
| op-001 候选 | `optimize/op-001-qsa-splitk-blockn16.md` / `optimize/op-bn16-impl.md`：plugin patch 默认 prefill BLOCK_N=16（decode 不变），`VLLM_FL_QSA_SPLITK_PREFILL_BN=32` 可回退；**已接受保留** |
| 端到端效果 | S2 TTFT −38.5%、total tok/s +68.5%；S3 TTFT −65.0%、TPOT −0.28%（守护通过）；S1 TTFT mean −16.3% / median −41.7% |
| 数值 | 3/3 固定 prompt 逐字节一致；kernel fp32 oracle max_abs 3.05e-5 |
| 当前服务 | 18080 运行候选（BLOCK_N=16、graph 7/7、prefix off）；回退见上 |

### 未关闭项

1. 上一轮 trace 33.5 ms 与 microbench 65.9 ms 的约 2× 口径差未定位（trace p95≈68 ms）；"72.1% 设备时间"仅作定性。
2. 候选/基线均有瞬态离群轮（S1-r2、S2-r3、S3-r3、基线 S3-r1），原因未定位（疑宿主共卡/邻容器活动）。
3. 正式精度未跑（本轮 `performance_only`）；64K 长上下文与 p4096/d1024 c64 n128 等正式场景未复测。
4. 结构性上限仍在：prefill 的 M 维利用率 3/16。

### 下一步候选（按证据）

1. op-002（`operator/improve`）：V4 结构级——prefill 按 token 组打包、共享 K/V tile、逐 query 掩码，目标 M 利用率 18.75%→75%。
2. op-003（`framework`）：decode 每层两次 TP8 AllReduce 合并（上一轮 decode 每 step 12 ms，占 27%）。
3. checkpoint：在正式场景（p4096/d1024 c64 n128）复测 op-001 组合收益，并补 64K 长上下文回归。

## 结构化案例记录

按 docs/model-artifact-contract.md 与 AGENTS.md 第 11 节补建三阶段记录
（2026-11-23 补，此前只有 optimize/ 下的实验文档）：

- [baseline/state.yml](baseline/state.yml) - [baseline/README.md](baseline/README.md)
- [optimize/state.yml](optimize/state.yml) - [optimize/README.md](optimize/README.md)
- [acceptance/state.yml](acceptance/state.yml) - [acceptance/README.md](acceptance/README.md)
- 远端根 `/public-flash/jinghao/qwen3.8-flash`（`remote_work_root`），本案例目录 `/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123`（`remote_case_dir`）；2026-11-23 经 ssh 只读校验（mx Host，`/public-flash` 为共享 NFS）。

## 5. 2026-11-23 晚：引入参考文档后的差距分析与配置对齐

参考文档（同一模型、vLLM 0.24 栈的已完成优化项目）：`/Users/baai/Downloads/Qwen3.8 Flash Next 优化文档.md`。
逐条映射与差距见：
- [refdoc-optimization-map-01.md](optimize/refdoc-optimization-map-01.md)（要点与本栈映射、优先级）
- [refdoc-gap-analysis-01.md](optimize/refdoc-gap-analysis-01.md)（逐条源码核对，166 行）

**结论：文档 7 组优化点里 4 组在 vLLM 0.32 上游已以不同实现具备**（QSA 元数据融合、索引展开融合、RoPE+store 融合、
HC 融合、PLE 哈希全 GPU 化、GPU 历史 token、GDN 元数据透传）；**真差距 4 处**：

| 差距 | 证据 | 文档收益 | 动作 |
|---|---|---|---|
| 采样尾部未融合（`exponential_`/`div_`/`argmax` 三趟全尺寸） | `topk_topp_sampler.py:539-552` | 3.36×该链 | 改 FlagGems-vllm |
| MoE 输出缓冲未 alias、`core_attn_out.zero_()` 预清零 | 无 `silu_and_mul_out`；`qwen_gdn_linear_attn.py:1327` | 每层 2 次回拷→0 | 改 plugin/FGV |
| QSA 主 attention 未接厂商 native paged attention | `nvidia/qsa.py:188-190` 注释明写不走 FA4 paged | 16K +41%、64K +69% | 先 30 min 单卡可行性探针 |
| 配置未到文档终态 | 现 65536/seqs32/MBT2048/无 async | async +42% 吞吐（同源码） | cfg-align 实验中 |

**配置对齐实验（cfg-align）**：E0（当前配置重启重测）已完成有效轮：S1 3489 ms / 1922 total tok/s、S2 11907 ms、
S3 1819 ms / TPOT 44.77 ms / 171.8 out tok/s、S4(1024/1024 c32) 13384 ms / TPOT 100.64 ms；
E1（MBT8192+seqs64）、E2（+async-scheduling）、E3（+gpu-mem-util 0.92）进行中，结果见 `optimize/cfg-align-01.md`。

> 说明：E0 第一轮曾因服务未就绪出现全 0 无效结果，已按"每轮先 /health 就绪 + completed/failed 断言"重测。

## 6. 2026-11-23 定稿状态（本轮结束时）

| 项 | 状态 |
|---|---|
| op-001（QSA prefill BLOCK_N=16） | **已保留**，服务以此运行（MBT2048/seqs32/无 async，18080，health=200、graph 7/7） |
| op-002（packed kernel V4） | **未进服务**：chunk1 12 层逐层 bit-exact、chunk2+ 稀疏单元素离群（最坏 max_abs 0.31），数值门禁未过；崩溃已修复；TG=4/BN16 单点 1.44× |
| 参考文档差距分析 | 文档 7 组优化点中 4 组在 vLLM 0.32 上游已具备；真差距 4 处 → [refdoc-optimization-map-01.md](optimize/refdoc-optimization-map-01.md) |
| 配置对齐（cfg-align） | E1（MBT8192/seqs64）S3 +4.1%、S4 +3.5% 未过 5%，S1/S2/S4 TTFT 变差；E2（async）c8 TTFT +762% → 回退 E0；机制发现 MBT8192 落入 `bp>2048` 分支 warps=1 → [cfg-align-01.md](optimize/cfg-align-01.md) |

### 下一轮计划（按证据排序）

1. **op-003（关联实验）**：prefill 强制 `num_warps=2` + MBT8192/seqs64 重测（microbench BN16/warps1 20.3 ms vs warps2 6.35 ms）。
2. **op-004 采样尾部融合**（FlagGems-vllm）：三趟全尺寸 → 分块融合；当前 718 µs/step。
3. **op-005 MoE out alias + 去 `core_attn_out.zero_()` 预清零**。
4. **op-002 收尾**：定位 chunk2+ 稀疏离群，修好后作为 native 路径参照。
5. **native paged attention 探针**（30 min）：C550 page_size=4 + per-row block_table 可行性。

## 7. 2026-11-23 22:10 native paged attention 可行性探针（已出结论：可行，2.35×）

单卡 40 分钟探针（服务 idle 时共用 GPU0，未 stop 任何容器）：详见
[native-paged-probe-01.md](optimize/native-paged-probe-01.md)。

| 结论 | 值 |
|---|---|
| API 能力 | `flash_attn.flash_attn_with_kvcache`（FA2 metax）**支持 page_size=4**、每行独立 compact 页表（`block_table` + `cache_seqlens` 变长）、页顺序任意；FA4 interface 亦支持 ps=1/2/4/16/64 |
| 视图无损 | `[nblk,400,1,256]` 以 stride `(102400,256,256,1)` reshape → `[nblk*100,4,1,256]`（stride `(1024,256,256,1)`），400%4==0 |
| 数值 | 合成数据（batch 2048、每行 2051 token、页表乱序/降序/散列）max_abs 2.9e-4～5.2e-4（bf16 量级） |
| 性能（2048-token chunk，HQ=3/KVH=1/D=256） | op-001 Triton 6.34 ms；FA2 ps=4 **2.52 ms**；页表准备 0.073–0.179 ms；**含准备合计 ≈2.70 ms = 2.35×**（纯 kernel 1.59 TB/s，接近 HBM 上限） |
| 不可行兜底路线 | 非对齐选择集的 sort+unique 4.79 ms、gather 成连续 K/V 15.7 ms → **只能走"选择集 4-token 块对齐"路线** |

**风险（必须进门禁）**：同进程连续跑多 batch 形状时曾出现 batch≥8 结果错误（mean_abs 3.5e-2），独立进程无法复现（疑 metax kernel 特化缓存）；
页表越界直接非法访存崩溃；CUDA graph 需预分配固定页表 buffer 并原地 copy_；fp8 KV + ps=4 未验证。

**建议**：值得做 1–2 天接入 PoC（保持 4-token 块对齐），预期 prefill QSA 再快 2.3×（叠加 op-001 后相对最初 production 约 24×），
长序列收益更大（文档同路线 16K +41%、64K +69%）。

## 8. 进行中：op-003（prefill 强制 num_warps=2 + MBT8192 关联实验）

针对 cfg-align 发现的机制：MBT>>2048 时 QSA 落 `bp>2048` 分支（`num_warps=1`）而 op-001 未同步改 warps。
op-003 加 `VLLM_FL_QSA_SPLITK_PREFILL_WARPS`（默认 0=不干预），对比 A0（MBT2048+warps2）与 A1（MBT8192/seqs64+warps2）。
记录将写入 `optimize/op-003-prefill-warps.md`。

## 9. 2026-11-23 23:30 op-003 保留：A1 配置（MBT8192/seqs64 + prefill warps=2）成为当前服务

**这是本 case 的第二个已保留优化点，也是目前最大的一次端到端收益。**

| 场景 | 相对 E0（output / TTFT / TPOT） |
|---|---|
| S1 8192/8 c2 n4 | **+114.0% / −52.0% / −40.9%** |
| S2 4096/8 c8 n8 | **+60.6% / −30.4% / −41.8%** |
| S3 1024/1024 c8 n8 | +2.8% / −27.4% / −1.7%（守护 PASS） |
| S4 1024/1024 c32 n32 | +8.3% / −36.6% / −2.1% |

- 机制：MBT8192 让 QSA `_select_config` 落 `bp>2048` 分支（warps=1）；新增 `VLLM_FL_QSA_SPLITK_PREFILL_WARPS`（默认 0，设为 2）后
  prefill 恢复 warps=2（microbench rows=8192：68.19→21.08 ms，3.23×；与 warps1 逐位一致）。
- 归因：A1 vs E1（唯一差异 warps 1→2）S1 output **+97.6%**、TTFT **−61.4%**；A0 vs E0 无漂移。
- 当前服务：A1（health=200、graph **11/11**、TP8、65536、seqs64、MBT8192、KV 10 GiB、prefix off、无 async），
  env `BN=16, WARPS=2`；pid 1002175；回退 unset `VLLM_FL_QSA_SPLITK_PREFILL_WARPS` 或恢复备份。
- 记录：[op-003-prefill-warps.md](optimize/op-003-prefill-warps.md)

### 更新后的下一步

1. **native paged attention PoC**（探针已证 2.35×）：保持选择集 4-token 块对齐，预分配固定页表 buffer 适配 graph；
   目标是 prefill QSA 相对最初 production 约 24×（op-001 10.4× × op-003 3.2× × native 2.35× 的乘积上限，需实测）。
2. 采样尾部融合（FlagGems-vllm，718 µs/step）。
3. MoE out alias + 去预清零。
4. op-002 packed 收尾（作为 native 的数值参照）。
5. 正式场景（文档 1K/4K/16K/64K、C64/N128）复测 + 64K 长上下文回归 + 正式精度（case 转 formal 前）。

## 10. 2026-11-24 op-004（native paged attention PoC）结论：可行但服务级未收益，已回退

| 阶段 | 结果 |
|---|---|
| Phase A（单卡） | **GO**：page_size=4 + 每行 compact 页表可用；数值 vs op-001 mean 1.4e-6 / max 6e-5；**2.20×**（5.99→2.72 ms，rows=2048） |
| Phase B CHECK（服务内 8 卡） | **PASS**：864 条（108 call×8 rank）0 超门禁；max 1.56e-2（1 bf16 ulp）、mean ≤4.77e-5；fallback=0、ERROR=0 |
| Phase B A/B（同日 control = A1 同参） | **失败**：S1 +4.6~125%、S2 +66~156%、S3 +25%（Run2 已移除 per-call sync）→ 未达 ≥10% 门槛，**回退** |
| 根因 | ① prep 随 rows 超线性（2k/4k/8k = 1.5/2.9/5.8 ms，8k 占 native ~60%）；② FA2 ps=4 在 rows=8192 时 KV 工作集 ~400 MB/层冷 HBM，页表间接寻址失去带宽优势 |

**当前服务**：A1（op-001 BN16 + op-003 warps2 + MBT8192/seqs64），health=200、graph 11/11、pid 1239848，native env 全部 unset。

**若继续 native 路线的前置条件**（本轮未做）：
1. 专用 prep Triton kernel（mask/gather/compact 单 kernel），rows=8192 目标 ≤0.3 ms；
2. 服务内 per-call GPU 计时（torch Event，不开 profiler）确认真实 KV 工作集下 native 的真实耗时（尤其 mixed 步）；
3. 通过后再做 A/B，否则不建议继续投入。

记录：[op-004-native-paged-poc.md](optimize/op-004-native-paged-poc.md)（含 Phase A/B 全表、检查、根因、回退方式）。

## 11. 2026-11-24 晚 op-004b：native 重新保留（prep 融合 + per-call 计时找到真瓶颈）

| 阶段 | 结果 |
|---|---|
| prep 单 Triton kernel | rows=8192 **0.2698 ms**（目标 ≤0.3；torch prep 5.79 ms → **21.5×**），与 torch prep 逐元素 0 diff（58 regs/0 spill/128 B smem） |
| per-call GPU 计时（无 profiler） | rows=8192 native **11.83 vs op-001 20.86 ms = 1.76×**；rows=4096 9.59 vs 9.15 = 0.95×。**真瓶颈是服务内 KV cache 非连续 → reshape 整 cache copy 842 MB/层 = 7.6 ms/层**；FA2 本体 **4.7–5.0×** 快于 op-001（推翻了 op-004 的"FA2 冷 HBM"归因） |
| 服务 A/B（同日 control，各 3 轮） | **PASS**：S1 TTFT **−11.1%**（output +11.3%）、S2 TTFT **−21.2%**（output +21.8%）、S3 TPOT **−1.65%**；固定 prompt 一致、invalid 0、ERROR 0、graph 11/11 |

**当前服务 = A1 同参 + native on**（`VLLM_FL_QSA_PREFILL_NATIVE=1`、`VLLM_FL_QSA_NATIVE_FUSED_PREP=1`），
启动脚本 `analysis/op-004b/launch_native_final.sh`；回退：unset 这两个 env。

**下一个明确收益点**：按页表只搬被引用的物理 block（S1 单请求 ≈21/2056 ≈1%），去掉 7.6 ms/层的整 cache copy，
预期 native QSA 11.8 → ~4.2 ms（对 op-001 ≈5×），S1/S2 余量拉大、S4 转正。

记录：[op-004b-native-prep-kernel.md](optimize/op-004b-native-prep-kernel.md)（含 prep 设计、per-call 计时、A/B 全表、A/B 报告）。

## 12. 2026-11-24 深夜 op-004c：unique-block KV 压缩 → native QSA 4.52×，已保留

| 项 | 结果 |
|---|---|
| 目标 | 去掉整 KV cache reshape copy（7.6 ms/层） |
| 实现 | 位图统计引用物理 block → 小前缀和得 compact_idx → 页表改写 `new_vpid=compact_idx[phys]*100+off` → 只搬引用 block 的 K/V（Triton copy kernel） |
| per-call rows=8192 | native **4.632 ms**（copy 0.217，n_unique 中位 43/2056）；op-001 20.924 ms → **4.52×** |
| per-call 4096 / mixed | 2.513 ms（3.64×）/ 2.368 ms（3.88×） |
| 数值 | CHECK 607 条 0 超门禁（max 1.5625e-2 = 1 bf16 ULP、mean ≤4.515e-5）；离线 compact vs 整 cache **max_abs=0** |
| 服务 A/B | **S2 TTFT 5933.2 → 2703.9 ms（−54.3%）、output +79%**；S1 双峰（最好轮 1392.9，−8.1%）待安静窗口复测 |

**两个关键坑（已修）**：服务内 `torch.index_select` 稳定 78 ms → 改 Triton copy kernel 0.15–0.32 ms；
`nu.item()` 每 forward 42 次设备同步 → 改 capacity 预分配 + nu 留 device（零 host 同步）。

**当前服务**：A1 同参 + native + fused prep + compact KV（pid 1673411、graph 11/11、health=200），
启动脚本 `analysis/op-004c/run_final.sh`；回退：`VLLM_FL_QSA_NATIVE_COMPACT_KV=0`（回整 cache copy）或全 unset（回 A1）。

**未关闭**：S1 双峰抖动；CHECK 607<900；S3 仅 2 轮 n=4；S4/fp8 未测。

记录：[op-004c-unique-block-kv.md](optimize/op-004c-unique-block-kv.md)

### 本 case 累计（截至 op-004c）

| 优化点 | 状态 | 关键收益 |
|---|---|---|
| op-001 BLOCK_N=16 | 保留 | QSA prefill kernel 65.86→6.34 ms/chunk（10.4×） |
| op-003 warps=2 + MBT8192/seqs64 | 保留 | S1 output +114%/TTFT −52%；S2 +61%/−30% |
| op-004b native paged + fused prep | 保留（被 004c 增强） | S1 TTFT −11.1%、S2 −21.2%、S3 TPOT −1.65% |
| op-004c unique-block KV 压缩 | 保留 | rows=8192 native 11.83→4.63 ms；S2 TTFT −54.3%（相对 004b） |

## 13. 2026-11-25 凌晨 op-004d：融合 + MIN_ROWS 门控 + S4 阈值验证（已保留）

| 项 | 结果 |
|---|---|
| sparse 物理索引 copy（省 map+remap） | map 0.051→0.012、remap 0.075→0.003 ms |
| fused output gate | torch 链 0.206 → **0.041 ms** |
| **rows=8192 native** | op-004c 4.627 → **4.471 ms（−3.4%）**；FA 地板 3.851，非 FA 0.619 |
| **MIN_ROWS 门控** | crossover 在 1024–1280 之间（1.06 @1024、0.76 @1280、0.44 @2048、0.21 @8192）→ 设 **1280**（原 512 会让 1024 行 chunk 白付 0.67 ms/层） |
| **S4 compact 安全** | nuniq min19/median22/**max109**（nblk 2056），CAP=4096 **0 回退**、越界 0、CHECK 2496 条 0 超门禁；S4 out tok/s **319.28 vs A1 303.88（+5.1%）**、TPOT 93.7 vs 98.5 |
| CAP 建议 | 保持 4096（≥nblk，永不回退）：sparse copy ≈0.14+0.0017·nuniq ms，盈亏平衡 nuniq≈4270>nblk，**回退永远更慢**；降 CAP 不省显存 |
| 无收益项（默认关） | remap 并入 prep（+0.05~0.07）、map 按 step 缓存（<0.05 ms 且风险高） |

**当前服务**：op-004c 基线 + op-004d 融合项，`MIN_ROWS=1280`、SPARSE_COPY/COPY_FUSED/FUSE_GATE=1，
`COMPACT_CAP=4096`、BITMAP=bt；health=200、graph **11/11**、fallback 0、ERROR 0、数值一致。
启动脚本 `analysis/op-004d/run_final.sh`；回退：`SPARSE_COPY=0`（→004c）、`COMPACT_KV=0`（→004b 整 cache copy）、`MIN_ROWS=512`。

未关闭：未达原 ≤4.4 ms（4.471，余量在 prep 0.240 + copy 0.252）；c64/n64 未跑；S4 TTFT 方差 5.6–11.2 s 属宿主/排队噪声。

记录：[op-004d-fuse-and-s4.md](optimize/op-004d-fuse-and-s4.md)

### 截至 op-004d 的 native 路径全貌（rows=8192，单 call）

| 版本 | native | 对 op-001（20.93） |
|---|---|---|
| op-004（torch prep + 整 cache copy） | ~11.8 ms | 1.76× |
| op-004b（fused prep） | 11.83 ms | 1.76× |
| op-004c（unique-block 压缩） | 4.627 ms | 4.52× |
| **op-004d（sparse copy + fused gate + 门控）** | **4.471 ms** | **4.68×**（FA 本体 5.4×） |
## 14. 2026-11-25 op-004e：干净窗口稳定复测（已收敛）

| 项 | 结果 |
|---|---|
| 窗口 | load 空闲基线 ≈8.2、95–97% idle、无外部 GPU 占用；测量期 load 12.8–36.1 全由被测服务自身抬高 |
| CHECK（compact 路径） | 1632 条、0 超门禁、fallback/ERROR 0 |
| CHECK（生产 sparse env） | 864 条：1 条 max_abs=3.125e-2（= 输出 |out|∈[4,8) 的 1 个 BF16 ULP，门禁 2e-2 < ULP）+ 1 条 mean-only NaN（未复现）；1728 条 CHECKX 复核 0 条超 2e-2、0 NaN ⇒ 按 ULP-aware 口径 0 真实缺陷 |
| S1（8192/8 c2 n4） | TTFT **2999.3 vs control 3933.6 ms（−23.8%）**、IQR 8.6%；out +28.7% |
| S2（4096/8 c8 n8） | TTFT **2680.7 vs 3157.2 ms（−15.1%）**、IQR 0.6%；out **+16.8%** |
| S3（1024/1024 c8 n8） | TPOT **43.39 vs 43.87 ms（−1.1%）**、IQR 1.4%；out +2.6% |
| S4（1024/1024 c32 n32） | TPOT **96.99 vs 97.43 ms（−0.5%）**；out **313.91 vs 308.00（+1.9%）** |
| 收敛结论 | 主/守护指标 IQR/中位 ≤8.6% → 已收敛；S3/S4 的 TTFT 仍有 34.6%/42.4% 排队尖峰（非吞吐问题） |
| 最终服务 | pid 2300325、health=200、graph 11/11、fallback 0、ERROR 0；生产 env 保持 |

**formal 前必须先做**：① 门禁口径改 ULP-aware（max_abs <= max(2e-2, 1 ULP of max|out|) 或相对误差 <=2^-8），mean 用 nanmean + 有效行掩码；
② 用新口径重跑生产 CHECK ≥900 条；③ 修正 README §2 契约漂移（case 起点 MBT2048/seqs32 vs 实际 MBT8192/seqs64）；
④ 补文档同口径四场景（1K/4K/16K/64K、C64/N128）与正式精度（GPQA 198）。

记录：[op-004e-stable-remeasure.md](optimize/op-004e-stable-remeasure.md)、[gate-exceed-analysis](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-historical-path-review-01/recovered/mx-60/host/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004e/gate-exceed-analysis.md>)（原路径：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004e/gate-exceed-analysis.md`；[HP06：副本已核验](../../../../docs/historical-artifact-path-review-20261201.md#hp06)）
## 15. 2026-11-25 op-004f：ULP-aware 门禁 + 生产 CHECK 重跑（formal 第 1–2 步完成）

| 项 | 结果 |
|---|---|
| 门禁规则 | 逐元素 `pass = |a-b| <= max(2e-2, ulp_bf16(min(|a|,|b|))) 或 |a-b|/max(|b|,eps) <= 2^-8`；`ulp_bf16(x)=2^-8·2^floor(log2 x)`；mean 用 nanmean + 有效行（csl>0 且 token_to_req>=0） |
| 依据 | attention 输出是 bf16（8 位尾数），旧门禁 2e-2 **小于** |out|∈[4,8) 的 1 ULP（3.125e-2）；历史 max_abs 全落在 bf16 格点 |
| CHECK 重跑 | 生产 env 下 4 次共 **5472 条**（主运行 **1824 条 ≥900**）、**2.95e10 元素**：旧门禁 fail **0**、ULP-aware fail **0**、|diff|>2e-2 **0**、fallback **0**、ERROR **0** |
| NaN | 仅 run B 出现 193/864 条：ref 与 res 位置一致 **99.9976%**、无 ref-only、res 仅多 2 个整行（1536=2×768）；整行级、8 rank 计数相同、nanmean 后 mean 2.08e-5 ⇒ **非 native 引入**（输入/未写行残留），间歇性，formal 用“有限元素门禁 + NaN 单独计数” |
| 近零诊断 | |ref|<2e-2 最坏 |diff| 2.44e-4；|ref|>=1 最坏相对误差 1.47e-2 ≤ 2^-6 ⇒ 2e-2 下限未藏错 |
| 插桩 | `qsa_prefill_native_check.py`（仅 `if check:` 分支，153 行 diff），CHECK=0 零开销；解析器 `gate_ulp_aware.py`（device 侧逐元素判定，退出码 0/2） |
| 结论 | **生产路径 0 条真实数值缺陷，不阻塞 formal** |
| 最终服务 | pid 2515998、health=200、graph 11/11、fallback 0、ERROR 0；CHECK/TIMING=0，native on（生产 env 不变） |

**formal 剩余**：文档同口径四场景（1K/4K/16K/64K、C64/N128）+ 正式精度（GPQA 198）。

记录：[op-004f-ulp-gate-check.md](optimize/op-004f-ulp-gate-check.md)、[gate-ulp-aware.md](../../../../analysis/op-004f/gate-ulp-aware.md)、[gate_ulp_aware.py](../../../../analysis/op-004f/gate_ulp_aware.py)（SHA256 `1ac4d4bbab86ab52e60af8dbff53c6f6dd06ce336addb3f5f70f021cd02dda5e`；[原归档副本](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/commit-batches-20261201-01/deferred-process-assets/analysis/op-004f/gate_ulp_aware.py>)保留，原相对路径不变）
## 16. 2026-11-25 op-005：formal 1K/4K + 64K 稳定性探针（完成）

口径：文档口径（输入 1024/4096、输出 1024、C64/N128、采样 T1.0/top_p0.95/top_k20、ignore_eos），生产默认服务，warmup1 + 正式 2 轮。

| 场景 | out tok/s | total tok/s | TTFT mean/med/p99 | TPOT mean/med/p99 | 文档参照（vLLM 0.24 栈，不可直接对比） |
|---|---|---|---|---|---|
| 1K（1024/1024 c64 n128） | **394.65** | 789.30 | 5406 / 4506 / 10943 ms | 156.9 / 157.4 / 159.5 ms | 1491.53 tok/s / 2000 ms（本栈 26.5% / 270%） |
| 4K（4096/1024 c64 n128） | **333.36** | 1666.79 | 10 434 / 4307 / 31 080 ms | 181.3 / 186.2 / 189.4 ms | 1144.36 tok/s / 5450 ms（本栈 29.1% / 191%） |

64K 稳定性探针（全部 200、0 失败、0 Preemption/OOM/ERROR）：
| 轮次 | 配置 | out tok/s | TTFT mean | TPOT mean |
|---|---|---|---|---|
| b1 单请求 | 60 000 in / 64 out / c1 | 3.00 | 19 719 ms | 25.1 ms |
| b2 32K 并发 | 32 000 in / 64 out / c8 n8 | 10.02 | 24 745 ms | 410.8 ms |
| **b3 64K** | **64 512 in / 1024 out / c8 n8（=65536 ctx）** | **61.31** | 35 761 ms | 95.7 ms |

- KV 797,290 tokens（65536 ctx 最大并发 12.17x）→ 64K 不能按文档 C64 跑，本轮按 **c8/n8 reduced-measurement** 记录；
  精确 65536 in + 1024 out 会超 max-model-len 65536（400，预期）。
- **关键发现：与文档的差距集中在 decode 高并发 TPOT（1K 156.9 vs 40.93 ms、4K 181.3 vs 50.40 ms，约 3.4–3.6×）**，
  不是 prefill（prefill 已被 op-001/003/004 系列优化）。下一步优化应转向 decode 侧：采样尾部融合、MoE out alias/去预清零、
  async-scheduling（c64 场景重评）、PLE/UVA。
- formal 剩余：**16K 场景**、**64K 正式（reduced c8 已有数据）**、**正式精度 GPQA 198**。

记录：[op-005-formal-1k-4k-64k.md](optimize/op-005-formal-1k-4k-64k.md)、远端 analysis/op-005/report.txt
## 17. 2026-11-25 晚：decode 侧三项候选的结论（op-006/007/008）

| 项 | 结论 | 关键数据 |
|---|---|---|
| **op-006 采样尾部融合** | **no-go，未接线** | 本栈 decode 不走三趟 `exponential_/div_/argmax`，而是 V2 runner 的 gumbel kernel（本身已融合）；生产 kernel+shape（B64, V248320）实测 **0.227 ms/step = TPOT 的 0.145%**；tuned 版可到 0.131–0.187（token 全一致）但只省 ≤0.06% |
| **op-007 decode 归因 + MoE alias** | **归因完成；MoE alias 暂缓** | 并发扫描 c1→c64：TPOT 24.68→154.52 ms；拟合 `TPOT≈25.7 + 2.14·c` ⇒ **c64 时固定开销仅 16%、随 batch 增长的计算占 84%**；MoE out alias/去预清零只利好 prefill（M 大的步），对 c64 decode 收益有限 |
| **op-008 async-scheduling（c64）** | **不保留** | 1K c64：out 404.79→393.69（**−2.74%**）、TPOT 153.07→157.33（+2.78%），判据未过；低并发反而改善（c8 TTFT −26.8%、S1 −17.9%、S2 −54.2%，历史 +762% 未重现）；token 逐位一致。文档 +42% 不可复现（该栈 decode 有 33 ms CPU 空隙，本栈已被 graph/既有优化压掉） |

**结论：decode 侧三个低风险候选全部不兑现** ⇒ 要拉近文档 decode 数字，只能做 decode 计算本身的效率优化（MoE 小 batch：M≈64、每专家 M≈10 的 GEMM/tile 与并行组织，可能涉及 EP/专家分组），属新阶段工程。

**当前服务**：pid 2979579、生产默认（native on，无 async，seqs 64 / MBT 8192 / KV 10 GiB / graph 11/11）、health=200、ERROR=0。

### 下一阶段建议（按预期收益）
1. **MoE decode 小 batch 效率**（新立项）：M=64 时 512 专家 / top-10 / TP8 → 每 rank 每专家约 10 行，GEMM 利用率极低；候选：专家分组 tile、top-k 融合、EP 布局。预期是 decode 的主要杠杆（84% 占比）。
2. **formal 收官**：用当前服务一次性跑 16K + 64K（reduced c8）+ GPQA 198，出最终四场景表与精度结论。
3. MoE out alias/去预清零：留待 prefill 场景（若后续有长 prefill 业务）再评估。

记录：[op-006 结论与 op-007 计划](optimize/op-006-and-op-007-plan.md)、[op-007 归因](optimize/op-007-decode-attribution.md)、[op-008](optimize/op-008-async-c64.md)、[op-006](optimize/op-006-sampling-tail-fusion.md)
## 18. 2026-11-26 formal 收官：四场景表 + 16K/64K + GPQA（进行中）

### 四场景（formal 口径；16K/64K 受 KV 限制为 reduced，已注明）

| 场景 | 并发/请求 | out tok/s | TPOT mean (ms) | TTFT mean (ms) | 说明 |
|---|---|---|---|---|---|
| 1K 1024/1024 | c64/n128 | **394.65** | 156.9 | 5 406 | op-005 |
| 4K 4096/1024 | c64/n128 | **333.36** | 181.3 | 10 434 | op-005 |
| 16K 16384/1024 | **c32/n64** | **200.81** | 139.85 | 19 427 | 本轮；KV 限制降并发（c32 KV 76.3%） |
| 64K 64512/1024 | **c8/n8** | **69.07** | 81.82 | 34 894 | 本轮复核；KV 限制降并发 |

文档参照（vLLM 0.24 栈，不可直接比）：1K 1491.53 / 4K 1144.36 / 16K 579.09 / 64K 153.18 out tok/s。

### 重要风险：c48/16K 越界导致引擎崩溃（已记录）

- 16K c48/n96（KV 需求 835 584 = 容量 104.8%）跑到 KV 84% 时 **CUDA illegal memory access** → Worker 死亡 → API server 退出；
  35/96 完成、61 失败；**非显存 OOM**（日志 OOM 文本 0 行）；服务已按生产默认恢复（pid 3052305、health=200、graph 11/11）。
- 结论：**16K 安全并发 = c32**、**64K = c8**；GPQA 用 c2 不受影响。
- 建议单开 op 定位：native paged-prefill/compact-KV 在高 block 压力/KV 驱逐边界下的越界。

### GPQA 198 正式精度（已开跑，后台）

- 契约：schema 3、metric `exact_match,strict-match`、**threshold=0.88**（冻结，来源上游 183/198=92.42%）；
- 配置：**c2 / max_gen_toks=62000**（max_model_len 65536 限制，上游 96000 不可用；已披露预算缩减）；
- 服务需切 **prefix caching ON**（精度模式），完成 manifest 实测 + preflight 后后台运行，预计 **10–16 h**；
- 详见 `optimize/op-010-gpqa-run.md` 与 `optimize/op-009-gpqa-prep.md`。

记录：[op-009-formal-16k-64k.md](optimize/op-009-formal-16k-64k.md)、[op-009-gpqa-prep.md](optimize/op-009-gpqa-prep.md)、远端 analysis/op-009/ 与 analysis/op-010/
### GPQA 运行事实（2026-11-26 11:04 启动）

- 精度模式服务：pid 3731795 / start_ticks 860217326，唯一差异 `--enable-prefix-caching`（其余 argv/env 逐项相同）；
  health=200、graph 11/11、max_model_len 65536、**mamba cache mode align 生效**、KV 778 855 tokens（11.88×）；
- `model_sha256=db8785e0…a685`（144 文件 / 360 000 192 888 B，8 路并行 NFS 哈希 2m59s）；manifest SHA `87e091c3…265d`；
  `--preflight-only` **PASS**；
- run UUID `c45ac49f84f4499c87f45ede245cd058`；日志 `analysis/op-010/logs/formal-run.log`；
  11:09:50 实测 **7/198**、进程存活、ERROR=0、prefix cache 通道在跑；预计 **11-26 21:04 ~ 11-27 03:04**（10–16 h）；
- 监控：`grep -ao '[0-9]\{1,3\}/198' formal-run.log | tail -1`；存活 `docker exec qwen38-gpqa-eval-prep pgrep -af 'lm_eval|formal_accuracy'`；
- 结束后：分数 + 签发 gate（acceptance.py issue/check）+ 披露预算缩减（96000→62000，6/198 触顶）+ `rollback-prefix-off.sh` 恢复生产默认。
## 19. 2026-11-26 op-011：长上下文高并发 illegal memory access 根因与修复（补丁就绪，待服务级验证）

### 根因（有现场证据）

- 第一个 CUDA error 是 **GPU shader trap**（非 Python 异常）：`10:07:02.141 mx_trapProcess ... Xnack(0x8) Error/ATU Fault`，
  `kernelName=_index_jit_function`（**FlagGems 为 `aten::index` 生成的 Triton kernel**，`/opt/FlagGems/src/flag_gems/ops/index.py`），commandIndex 5745650；
  rank0/2/3 的 `cudaErrorIllegalAddress`（NCCL watchdog）只是异步发现者；
- 因此**崩溃点不是我们的 FA2 paged / prep kernel**：页表越界会崩在 FA2，cmap 越界会崩在 prep；主嫌转为 **H5：`aten::index` 调用处的索引/存储失效**（在 KV 84%、run=37/wait=11、dPreempt=2 的压力点触发）；
- Python 首栈被日志截断（首行 `frame #54`），无法静态锁定唯一调用点；候选：`qsa_cache._logical_to_physical_qsa_slots`、indexer top-k、sampler `logits[...]`。

### 代码审查确证的真实缺陷（我们的 native 路径，已修，默认开）

| 编号 | 缺陷 | 修复 |
|---|---|---|
| F1 | `FUSE_REMAP` 时 `tl.load(cmap_ptr + phys, mask=ps)` 无 `phys<nblk` → 真实越界读 | 加 `phys<nblk` 掩码 |
| F3 | prep 只 clamp vpid、无 `0<=phys<nblk` → 越界页号被静默映射成别的合法页（sparse 语义漏洞） | 越界计数并映射 0 号页，违规整进程粘滞回落 op-001 |
| F4 | `rm` 位图固定 64 bit（`max_num_seqs>64` 越界写，latent） | 已登记，未修（当前 seqs=64 不触发） |
| F5 | 页表 buffer 按 rows 无界增长 | 页表缓存 LRU≤6 |

- 补丁：`analysis/op-011/patches/qsa_prefill_native.py`（`25324ecd…` → `0782f27f…`，diff 388 行）+ `install-bounds-guard.sh install|rollback|verify`；
- 开关 `VLLM_FL_QSA_NATIVE_BOUNDS_GUARD=1`（默认；`=0` 完全等价旧行为）、`MAX_PAGES=516`；
- **离线验证 15/15 PASS**：正常输入页表/csl 与修复前 `torch.equal` 逐位一致；`phys>=nblk` 旧代码静默错页、新代码 0 号页+计数；槽位复用旧残留 101、新全 0；sparse 全链路 FA2 收到页 id 全 `<nblk`；宽度超限回落；粘滞回落生效。
- **补丁未安装**（GPQA 在线，新进程才生效）；安装/回退脚本已备。

### 待 GPQA 结束后执行的服务级验证（A/B 归属 + 回归）

1. **A：native 关**（`VLLM_FL_QSA_PREFILL_NATIVE=0`）跑 16K/c48/n96（KV>100%）→ 崩 = 与本改动无关（vLLM/H5 上游）；不崩 = 继续 B；
2. **B：native 开 + BOUNDS_GUARD=1** 同轮 → 查 `BOUNDS GUARD tripped` 计数（>0 = 抓到越界页号）；
3. **C：数值回归** `VLLM_FL_QSA_NATIVE_CHECK=1`（mean ≤1e-4、max ≤2e-2）；
4. **D：抓真凶完整栈**：重启加 `CUDA_LAUNCH_BLOCKING=1` + 全量日志落盘（本次首栈被截断）。

记录：[op-011-illegal-access-root-cause.md](optimize/op-011-illegal-access-root-cause.md)、远端 `analysis/op-011/`
## 20. 2026-11-26 GPQA 事故与崩溃归属（重要：崩溃与我们的优化无关）

### GPQA run（无效）

- 13:37:24 服务在 **c2 长 decode（已生成 21,746 token）+ 新 prefill 同批**时崩溃：`_index_jit_function` Xnack/ATU fault → NCCL watchdog cudaErrorIllegalAddress → vllm 500 → 进程退出；
  崩溃瞬间 **KV 仅 3.26%、waiting=0、preempt=0、prefix hit=0** → 排除 KV 超售；
- 仅完成 **59/198**；真实 198 分母 **57/198 = 28.79% < 0.88** → **gate = failed / invalid**（不签发 passed）；
- 原生 strict-match 0.9661 = 57/59 是 lm-eval 0.4.8 **把 timeout 排除出分母**造成的虚高（139 题无输出：45×HTTP 500 + 93 连接拒绝 + 1 无响应），不可用；
- 59 条有效回答健康，最长 completion 56,939（0 题触顶 62000）。

### gate 工具口径漏洞已修（本地）

- `sample_validation.py` 增无效样本/timeout/http 错误统计；`acceptance.py` 增 `IncompleteRunError`、完整性校验、metric 分母重建、拒绝 timeout>0；
- 单测 **416 tests OK**、`validate-local --code` 全 PASS；本次 59/198 run 复核为 **incomplete / 拒绝签发**（`exit_code=2`）；
- 记录：`optimize/tooling-fix-gate-timeout.md`。

### 崩溃复现与归属（进行中，已有决定性证据）

| 臂 | 配置 | 结果 |
|---|---|---|
| R2 | **native off**（关掉我们全部 native 路径），16K/c48/n96 | **仍崩**，trap `_index_jit_function` |
| R3 | native off + FlagGems index 黑名单 | **仍崩**，trap 转移到 `_index_put_jit_function` |
| R4 | native off + 尝试 flaggems off | 仍崩，trap `_index_jit_function`（该开关可能未真正生效，待核验） |

→ **崩溃与 op-001/003/004 系列改动无关**（native 全关仍崩）；故障点在 **FlagGems 生成的 `aten::index`/`aten::index_put` Triton kernel 或其输入索引**。
正在做：同时黑名单 index+index_put（看是否消除）、`CUDA_LAUNCH_BLOCKING=1` 抓 Python 首栈、并发二分找临界。

**结论（当前）**：这是**适配栈（vLLM 0.32 + plugin + FlagGems）在长上下文/混合批下的预存在索引越界 bug**，不是本 case 优化引入；GPQA 重跑必须等它修好/有可靠规避。
## 21. 2026-11-27 op-013：崩溃最小规避已上线（index + index_put_），GPQA 重跑前置满足

### 崩溃归属与规避（op-012 → op-013）

- 崩溃 = FlagGems `aten::index`（`_index_jit_function`）/`index_put_`（`_index_put_jit_function`）生成 kernel 的 Xnack/ATU fault；
  **与我们的 native 优化无关**（native off 仍崩）、**也不是 vLLM 传越界索引**（索引实测在范围内）；
- **最小规避集 = `index,index_put_`**：
  - 只关 `index` 或只关 `index_put_` → 仍崩（35/96、KV 83%）；
  - `index,index_put_` → **不崩**（124/124、KV 99.9%）；**指数级更小的代价**（相比 R9 全集 42/96）；
- 命名坑：`index_put` **不**命中 `index_put_`/`_index_put_impl_`，必须精确写 `index_put_`。

### 验证

| 项 | 结果 |
|---|---|
| 高压缩 16K/c48/n96 | **不崩**（124/124、KV 99.9%、health 200） |
| 长上下文 c2（2048 in/20000 out/c2/n4） | **2 轮均 0 Xnack**、4/4、1181 s、context ~22K、health 200 |
| 性能（1K c64 n128） | out **394.0 → 405.0（+2.8%）**、TPOT **157.5 → 153.1 ms（−2.8%）**、TTFT +1.0% → **无退化** |
| S1/S2 | 基数小、双峰噪声，未见系统性退化 |

### 生产默认已切换

- 启动脚本 `analysis/op-013/launch_prod_min.sh`（生产 argv 逐字不变，仅 env 增加 `VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_`），sha256 `f91acaf6…12dda`；
- 当前服务 pid 1217247、health=200、graph 11/11、prefix off、native on。

### GPQA 重跑（op-014，已启动）

- 精度模式：prefix-on + 同一最小规避黑名单；新 run（不复用旧 cache）；c2 / max_gen_toks=62000；threshold=0.88；
- 预计 7–9 h；出分后按 ULP-aware/完整性口径复核并签发 gate。
## 22. 2026-11-27 13:20：GPQA 重跑按用户要求停止（run 无效）

- 停止时 **53/198**（10:57:47 起跑，约 2h23m）；全程 Xnack/ATU=0、ERROR=0（最小规避生效、未崩）；
- **无有效分数**，53/198 不满足 198 完整集 → gate **incomplete/invalid**；评测容器已 stop（保留），run 目录/缓存/日志保留；
- 服务已恢复生产默认：pid 1431086、health=200、prefix off、native on、`index,index_put_` 最小规避黑名单、graph capture 8/8 worker 完成；
- 记录：`optimize/op-014b-gpqa-stopped.md`。

### 精度状态（当前）

| run | 结果 |
|---|---|
| 2026-11-26 首轮 | 13:37 崩溃，59/198 → invalid（gate failed） |
| 2026-11-27 重跑 | 用户要求停止，53/198 → invalid |

**结论：正式精度仍未通过/未完成。** 后续路径：先做 FlagGems 升级验证（`index` int32 溢出修复 #5882 在 master 已有、本机 11-06 版本没有），去掉黑名单复测崩溃形态 + 数值/性能回归，再完整跑 198 题并签发 gate。
## 23. 2026-11-27 op-015：容器内 FlagGems / FlagGems-vllm 升级到最新 master

| 包 | 升级前 | 升级后 |
|---|---|---|
| FlagGems | `5.5.0.dev0+g63d484c8c.d20261106`（2026-11-06） | **`0.0+g23feff9bb`**（2026-11-27 master） |
| FlagGems-vllm | `0.3.0.dev1`（`b434eafb`, 2026-11-06） | **`0.3.0.dev1`**（2026-11-27 master `d6ec7a42`） |

- 容器内无外网（TLS 失败）→ 主机侧 clone/tarball + `docker cp` + `pip install -e . --no-deps`；
- 完整备份：`/opt/flagos-update-backup-20261127/`、`/public-flash/jinghao/flagos-src-new/backup-20261127/opt-flagos-backup.tar`（170 MB）；旧目录保留 `.old-20261127`；
- 旧版本本地改动 = FlagGems 仅 mode（0 行内容）+ FlagGems-vllm 3 个文档文件 → **无 MetaX 补丁丢失**。

### 升级验证

- **崩溃根除**（无 index/index_put_ 黑名单）：16K/c48/n96（KV 100%）**96/96 成功、821 s、0 Xnack**；长上下文 c2（2048/20000/c2/n4，KV 100%）**4/4、1112 s、0 Xnack**；
- **数值通过**：12768 条 CHECK，mean_abs 最大 6.37e-5、max_abs 最大 0.0234（1 条，bf16 1 ULP），0 fallback、0 ERROR；
- **性能**：1K c64 最好轮 **400.3 tok/s**（旧 394.5，持平），但出现 1 轮 TTFT 58.7 s 的偶发长尾；S1 prefill 4.6 vs 4.6 无变化 → 需 5 轮 A/B 再确认。

### 当前生产默认

- 新 FlagGems master + 新 FlagGems-vllm，黑名单仅 `clone,randn,normal_`（**index/index_put_ 已不需要**）；
- pid 2384441、health=200、graph 11/11、prefix off、native on。

记录：[op-015-flagos-upgrade.md](optimize/op-015-flagos-upgrade.md)
## 24. 2026-11-27 op-016：decode 再基线 + MoE 小 batch tile 调优（已生效，TPOT −3.1%）

### 新环境 decode 基线（1024/1024）

| c | 1 | 2 | 4 | 8 | 16 | 32 | 64 |
|---|---|---|---|---|---|---|---|
| TPOT (ms) | 21.2 | 30.7 | 32.9 | 40.0 | 63.3 | 97.6 | **155.5** |

1K c64 n128 正式基线：**out 391.7–393.0 tok/s、TPOT 157.9–158.3 ms、TTFT ~5.1 s**（旧环境 394.65/156.9，基本持平；低并发更好）。

### MoE tile 发现与应用

- 单层 MoE @M=64：默认 tile（bk=128）1.1466 ms；扫描 216 组合最优 **bk=64 → 0.8366 ms（1.37×）**，数值逐位一致；
- 根因：FlagGems-vllm 的 MoE 配置来自 embedded table，而 `_metax/utils/configs/` 原本**不存在** → 一直走 default heuristic；
- 已新增该配置表（MetaX_C550 段，M≤64 用 bk=64，M>64 保持默认 → prefill 不受影响）；
  安装脚本 `/public-flash/jinghao/flagos-src-new/install_metax_moe_tuned.sh`（sha256 `7484a58c…6776`），回退 = 删 `_metax/utils` 目录。

### A/B 结果（同日同 argv，唯一差异 MoE tile）

| 场景 | 基线 | 调优后 | Δ |
|---|---|---|---|
| **1K c64 n128** | out 391.7/393.0、TPOT 158.3/157.9 | out **402.2/404.9**、TPOT **153.2/153.2** | **out +2.8%、TPOT −3.1%** |
| S1 8192/8 c2n4 | out 4.6、TTFT 2868 | out 4.8、TTFT 2749 | 无退化 |
| S2 4096/8 c8n8 | out 2.2–9.1（噪声） | out 12.5、TTFT 3321 | 噪声内 |

- 理论校验：MoE 占 step ~11%，1.37× → −2.9% TPOT，实测 −3.1%，吻合；
- **MoE 剩余空间有限**（全去掉也只 ~8% TPOT）→ 下一步主杠杆：**dense GEMM（linear_kernel）+ TP8 AllReduce + attention**。

记录：[op-016-decode-moe.md](optimize/op-016-decode-moe.md)

## 2026-12-01 本地记录审计

本案例 30 个过程文件已按原目录层级归档至[本地归档副本](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/files/models/Qwen3.8-Flash-Next/metax/20261123-qwen38-mx60-qsa-prefill-opt-01>)，逐文件原路径、大小和 SHA-256 见[迁移清单](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/migration-manifest.json>)；另保留[原模型记录备份](</Users/baai/Documents/ChatGPT/端到端推理优化/.cache/model-record-archives/20261201-record-audit-01/before-models.zip>)。

原脚本、JSON、patch 与日志逐字节保存，历史命令和远端证据路径保留原文；旧相对路径通过清单映射到归档副本。未修改实验数值、保留/回退决定、契约内容或验收状态。归档位于本机 Git 忽略的 `.cache/`，不是远端长期备份；复现前先校验并恢复到新的检查目录，不直接执行历史脚本。
