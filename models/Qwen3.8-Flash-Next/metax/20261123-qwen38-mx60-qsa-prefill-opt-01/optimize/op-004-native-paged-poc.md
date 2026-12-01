# op-004：QSA prefill native paged attention PoC（Phase A + B）

状态：**Phase A GO；Phase B 服务 CHECK 数值通过，但 A/B 未达 TTFT 门槛 → 已回退，native 默认关闭，服务恢复 A1（health=200）**。
日期：2026-11-24，host mx-60，容器 qwen3.8-flash-opt-20261123。
远端产物：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-004/`
（phaseA.md、phaseB.md、qsa_native_poc.py、qsa_prefill_native.py、plugin-op004-init.diff、check-summary.txt、A/B json、日志、sha256.txt、final-service.txt）。

## Phase A（离线 PoC）— GO
- 页表语义：选择串 = 4-token 对齐连续块（页起点 `tok%4==0`）+ 末尾 ≤3 尾块；`vpid=block_table[req,tok//400]*100+(tok%400)//4`；csl=有效 token 数；真实 buffer 的 -1 与 >67200 垃圾按 kernel 同口径过滤。
- 数值（vs op-001）：真实 chunk2+ call012/13/14（rows=2048）mean 1.43e-6、max 3.05e-5~6.1e-5；合成 tail1/2/3、only-tail、满额 2051、非升序、4 请求分段全部 PASS（门禁 1e-4/2e-2）。
- 性能（microbench，64 页 L2-resident KV）：op-001 5.99ms vs native 2.72ms = 2.20×（rows=2048）；rows=4096/8192 时 6.3×/6.9×。
- 稳定性：同进程 rows 64→8192→2048，max 恒 3.05e-5，无 batch≥8 异常。

## Phase B（插件 + 服务）— CHECK 通过，A/B 失败，已回退
- 插件 `patches/qsa_prefill_native.py` + `_DEFERRED_PATCH_MODULES`；env 门控默认关；仅 prefill/rows≥512/splits==1/bf16 接管，异常/其余回落；页表/seqlen buffer 预分配复用；备份与 diff 已留。
- 服务 CHECK（native+CHECK=1，S1 8192 + S2 4096×8）：864 条记录（108 call×8 rank），**0 超门禁**；max_abs 1.5625e-2（1 bf16 ULP）、max mean 4.77e-5；fallback 0、ERROR 0、graph 11/11、health 200。
- A/B（同日 control 复测；历史 A1 与同日 control 漂移达 ~35%）：
  - Run1（含 per-call device sync）：S1 TTFT +4.6%、S2 TTFT +66%、S3 TPOT +0.39%（守护通过）。
  - 移除 sync 后 Run2：S1-r1 TTFT +125%、S2-r1 +156%、S3-r1 +25% → 仍显著退化。
  - 判定：S1/S2 TTFT 无改善反而退化，未达「≥10% 改善」；S3 TPOT 守护通过、固定 prompt 数值一致、无 OOM/ERROR → **回退**。
- 回退：unset `VLLM_FL_QSA_PREFILL_NATIVE` + 重启（13:03）；代码级回退 `cp __init__.py.pre-op004-native.bak __init__.py && rm qsa_prefill_native.py`。
- 最终服务：pid 1239848，A1 argv/env（BN16/warps=2、MBT8192/seqs64），health=200、graph 11/11、ERROR 0。

## 未关闭问题 / 下一轮
1. microbench 2.2–6.9× 在服务内未体现：疑因 KV 工作集从 13MB（L2）变为 ~400MB/层冷 HBM，FA2 ps=4 页表间接失去带宽优势；需服务内 per-call GPU 计时定位。
2. prep 随 rows 超线性（1.5/2.9/5.8ms @2k/4k/8k，8k 时占 native ~60%），需专用 prep kernel 或跨层缓存。
3. mixed 步、8 卡真实权重逐层（CHECK 已 12 层×chunk 覆盖，数值 OK）。
4. 任何后续 A/B 必须同日 A1/native 交错（本目录 control 流程可复用）。

## 7. Phase B 结果：native 接入服务后**未保留，已回退**（2026-11-24 13:00）

### 7.1 服务内数值 CHECK（PASS）
- S1（8192）+ S2（4096×8）共 **864 条**（108 call × 8 rank），**0 条超门禁**；
- max_abs **1.5625e-2**（单个 bf16 ULP 量级）、max mean_abs **4.77e-5**；
- fallback 次数 **0**、ERROR **0**、health=200、graph 11/11。

### 7.2 A/B（同日 control = A1 同参、native OFF）→ native 更慢
| 轮次 | 结果 |
|---|---|
| Run1 | S1 TTFT **+4.6%**、S2 TTFT **+66%**、S3 TPOT +0.39%（守护过） |
| Run2（已移除 per-call device-sync） | S1-r1 **+125%**、S2-r1 **+156%**、S3-r1 **+25%**，仍稳定更慢 |

→ 未达"≥10% 改善"门槛，按规则回退。注意历史 A1 与同日 control 漂移达 ~35%，**判定只使用同日 control**。

### 7.3 根因（两条，均有数据）
1. **prep 随 rows 超线性**：rows=2k/4k/8k 实测 **1.5 / 2.9 / 5.8 ms**；A1 的 MBT8192 下 prep 占 native 总时长约 **60%**。
   Phase A 的 2.20× 是 rows=2048 的测量，未覆盖 MBT8192。
2. **FA2 ps=4 在高 rows 下失去带宽优势**：KV 工作集从 rows=2048 的 ~13 MB（可驻 L2）变成 rows=8192 时约 ~400 MB/层（冷 HBM），
   页表间接寻址相对 op-001 的连续 block table 访问不再占优。microbench 的 2.2–6.9× 未在服务体现。

### 7.4 结论与下一步
- **PoC 结论：技术可行、数值通过、kernel 级更快，但当前实现的服务级收益为负 → 不保留。**
- 插件代码保留在私有容器（`qsa_prefill_native.py`，默认关闭），可以随时继续：
  `VLLM_FL_QSA_PREFILL_NATIVE=1` 启用；回退 `unset` 或恢复 `__init__.py.pre-op004-native.bak`。
- 若要继续，下一步必须先做两件事：
  1. **专用 prep kernel**（单个 Triton kernel 完成 mask/gather/compact，目标 rows=8192 ≤0.3 ms）；
  2. **服务内 per-call GPU 计时**（torch Event 包 QSA 层调用，不开 profiler），确认 native 在真实 KV 工作集下到底快/慢多少，
     再决定是否值得继续（尤其 mixed 步）。
- 未关闭：mixed 步（prefill+decode 同批）仅 CHECK 覆盖数值；8 卡真实逐层数值已覆盖；fp8 KV+ps4 未验证。

## 8. 当前服务状态（回退后）

A1 配置（op-001 BN16 + op-003 warps2 + MBT8192/seqs64，无 async、prefix off）：health=200、graph 11/11、pid 1239848；
native env 全部 unset；插件文件保留但默认关闭。
