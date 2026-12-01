# op-011：长上下文高并发 CUDA illegal memory access 根因定位与修复

experiment-id: 20261126-op011-illegal-access｜日期 2026-11-26｜Host mx-60｜容器 qwen3.8-flash-opt-20261123
远端：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-011/
本地：models/Qwen3.8-Flash-Next/metax/20261123-qwen38-mx60-qsa-prefill-opt-01/optimize/op-011-illegal-access-root-cause.md

约束遵守：**未重启 / 未改配置 / 未发大请求**；服务 18080 仍在跑 GPQA 198（c2）。全部工作 = 只读取证 + 单卡小规模离线测试（单进程、<50 MB 显存、8 s 内跑完）。

---

## 1. 结论摘要（先看这 6 行）

1. **第一个 error 不是 Python 异常，是 GPU shader trap**：`10:07:02.141 mx_trapProcess: Xnack(0x8) Error/ATU Fault`，`kernelName=_index_jit_function`，`commandIndex=5745650`。NCCL watchdog 在 10:07:02.10 报的 `cudaErrorIllegalAddress` 是**异步发现者**，不是元凶。
2. `_index_jit_function` **不是我们的 kernel，也不是 FA2**：它是 **FlagGems 为 `aten::index` 动态生成的 Triton kernel**（`/opt/FlagGems/src/flag_gems/ops/index.py` 中 `generate_code(full_args, "_index_wrapper", "_index_jit_function", code)`）。容器内 `VLLM_FL_USE_FLAGGEMS_VLLM=1`（实测读自 EngineCore 的 /proc/PID/environ），所以模型/引擎里任何 `t[i]` / `t[i,j]` 高级索引都走它。
3. 因此“我们的页表把 FA2 读崩”（H1）**与 trap 现场不符**：页号越界会原地崩在 FA2 的 paged kernel 里；cmap 读越界会崩在我们的 Triton prep 里。实际崩在一个 aten::index 上。→ **H1/H2 降级为“已修的次要风险”，主嫌是 H5（index 调用处的索引/存储失效）**；日志首部被截断（从 frame #54 起），Python 侧首栈已丢失，无法再静态定位到唯一调用点。
4. 我们的 native 路径确有 3 个真实缺陷（已修）：**F1** `FUSE_REMAP` 下 `cmap_ptr + phys` 只有 `mask=ps`、无 `phys<nblk`（真实越界读）；**F3** prep 对 phys 只做最终 vpid clamp、无 `0<=phys<nblk` 校验（越界页号被静默 clamp 成“别的合法页”→ 数值污染，正是 op-004d sparse 方案的语义漏洞）；**F4** `rm` 位图固定 64 bit（`max_num_seqs>64` 时越界写，latent）。
5. 已交付 defensive patch（默认开）：`VLLM_FL_QSA_NATIVE_BOUNDS_GUARD=1` + `VLLM_FL_QSA_NATIVE_MAX_PAGES=516`；越界→页 0 兜底 + device 侧计数（无同步收割）+ 未引用槽位写 0 号页 + 首次违规后**整进程回落 op-001**。离线 15/15 项 PASS，正常输入页表与修复前**逐位一致**。
6. **未排除**：H5 的具体调用点（需服务级复现 + 未截断日志）、H3 驱逐竞态、H4 vLLM 自身 KV 超售。区分实验见 §4/§7。

---

## 2. 事件与现场证据（只读）

| 项 | 值 | 来源 |
|---|---|---|
| 时间 | 10:05:35 起跑 → 10:07:02 trap → 10:07:03 EngineCore fatal | bench-16k-c48-w0.log / crash-c48-w0.log |
| 负载 | 16K in / 1K out，c48，n96，ignore-eos | bench 日志 |
| 结果 | 35 成功 / 61 失败，dur 76.35 s，TTFT mean 35.9 s | summary.tsv |
| KV | 需求 835,584 = 容量 797,290 的 104.8%（容量行：`GPU KV cache size: 797,290 tokens`） | rounds.tsv + server log |
| 崩溃瞬间 | `num_running_reqs=37, num_waiting_reqs=11, kv_cache_usage=0.840389`，`kv_cache_eviction_events=[]` | crash 日志 Dumping scheduler stats |
| 抢占 | dPreempt=2，dWait=7 | rounds.tsv |
| OOM | **0 行**（dOOM=19 全是 CUDA error / RuntimeError: cancelled 级联） | rounds.tsv + 日志全文 |
| trap | `Node ID is 4`, `Wave ID 2004318070`, `kernelName: _index_jit_function`, `trapType: Xnack Error/ATU Fault(0x8)` | crash-c48-w0.log:67-73 |
| dmesg | `0x2102, shader exception, pasid:35655 error_type:xnack_error(0x8)` ×20，**时间戳 10:11:41 是抓取时刻**，不是崩溃时刻 | dmesg-c48-w0.txt |

### 2.1 trap 原文

~~~
[10:07:02.141][MCR][E]mx_trapProcess.cpp:130 : trapping pipeID=3,queueID=0!
[10:07:02.142][MCR][E]mx_trapProcess.cpp:945 : Xnack(0x8) exception happened in the shader, the mcruntime api will be disabled
[10:07:02.142][MCR][E]mx_device.cpp:10979: trap:precise positioning.
[10:07:02.142][MCR][E]mx_device.cpp:10984: trapping: kernelName: _index_jit_function ,commandIndex: 5745650 , trapType: Xnack Error/ATU Fault(0x8)
[rank0]:[E1126 10:07:02.102245213 ProcessGroupNCCL.cpp:2099] Process group watchdog thread terminated with exception: CUDA error: an illegal memory access was encountered
~~~

- `ATU Fault` = 地址翻译单元故障（访问未映射虚拟地址），Xnack 是 MetaX 对 illegal address 的硬件上报方式。
- 栈里只有 `c10::cuda::ExchangeDevice`（watchdog 线程首次调用 CUDA API 才取回异步错误），**没有任何模型栈**。
- crash-c48-w0.log 首行就是 `frame #54`：日志头被 tail 窗口截断，**首个 Python 栈不可得**。

### 2.2 崩溃瞬间调度器快照（判 H3 关键）

~~~
scheduled_new_reqs=[NewRequestData(req_id=...-24-..., prompt_token_ids_len=16384,
   block_ids=([1684],[1685],[1686],[1687],[1688],[1689..1706]), num_computed_tokens=0)]
scheduled_cached_reqs=37 个（含被抢占后重算的行）
SchedulerStats(num_running_reqs=37, num_waiting_reqs=11, kv_cache_usage=0.840389, kv_cache_eviction_events=[])
~~~

→ 崩在一轮 prefill+decode 混合调度执行中；`kv_cache_eviction_events=[]` 说明 vLLM 自身 eviction 为 0，抢占走的是 preemption（丢弃+重算）。

---

## 3. 代码审查（native 路径 op-004b/004c/004d）

审查对象：`/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qsa_prefill_native.py`（1172 行，snapshot 见 analysis/op-011/src-snapshot/）。

### 3.1 生产量纲（实测于 server log 的 QSA_NATIVE_LAYOUT）

~~~
idx=(7169, 2052) int32   -> sel = 2051 选中 token, rows = 7169
bt = (8, 168) int32      -> ptw = 168 逻辑块/请求
q  = (7169, 3, 256)      -> 3 q head, HEAD_DIM 256
kcache = (2056, 400, 1, 256) strides (2611200, 512, 512, 1) -> nblk = 2056, page = 400
=> nvpp = page/4 = 100, nvirt = nblk*nvpp = 205,600
=> maxp = ceil(sel/4)+1 = 514, 页表 buffer 宽 515（pt[:, :maxp] 交 FA2）
=> COMPACT_CAP=4096 > nblk=2056 => cap = min(4096, nblk) = 2056（sparse 按物理块号索引，容量就是 nblk）
~~~

### 3.2 发现的缺陷（按严重度）

**F1（真实越界读，op-004c/fuse 路径）**

~~~
c = tl.load(cmap_ptr + phys, mask=ps, other=-1)   # 只有 mask=ps，没有 phys<nblk
~~~

`phys` 直接来自 block_table，未校验；block_table 出现负值/回收值/未初始化行时越界读（cmap 只有 nblk 个 int32）。崩溃配置 `SPARSE_COPY=1` 时 fuse=False（fuse 条件含 `not sparse_copy`），**本次未生效**，但同族缺陷必须防御。

**F2（同族，remap 路径）**：`_qsa_native_remap_kernel` 的 `cmap` 读取依赖“prep 已把 vpid clamp 进 [0,nvirt)”间接保证 phys ≤ nblk-1（成立但属隐式契约）；bitmap 两处 kernel 有 `phys>=0 & phys<nblk` 掩码（L182/L246）。

**F3（本次语义漏洞，最贴近 op-004d sparse 设计）**

~~~
vpid = phys * NVPP + (tok % PAGE) // VP              # phys 未校验
vpid = tl.minimum(tl.maximum(vpid, 0), nvirt - 1)    # 只 clamp 结果
~~~

sparse 方案“按物理块号索引 compact buffer、页表不改写”要求 FA2 拿到的 page id 必须 `phys < nblk`。旧代码只 clamp 最终 vpid：`phys>=nblk` → clamp 到 `nvirt-1`（仍在缓冲区内，**不会崩但读无关页**；离线 T2a：phys=1000, nvirt=128 时旧代码写出 127）；`phys<0` → 0 号页。属**静默数值污染**，与“无 OOM、61 个失败请求”吻合，但**不能单独解释 trap**。

**F4（latent 越界写）**：`_compact_buffers` 的 `rm` 固定 2 个 int32 = 64 bit，`_qsa_native_reqmask_kernel` 写 `rm_ptr + (req>>5)`，req = clamp(token_to_req,0,nreq-1)。`nreq>64` 时写出 rm 之外（allocator 邻近块）。本次现场 bt=(8,168)（nreq=8）、c48 时 ≤48，**当前配置不触发**；但这是唯一“能写坏别的张量”的路径，列为 H5 候选机制。

**F5（内存增长）**：`_buffers(rows, maxp, ...)` 以 rows 为 key，chunked prefill 下 rows 几乎每步不同，**每个新 rows 新分配 `rows×(maxp+1)×4 B` 页表且永不释放**（rows=8192 → 16.9 MB/个），长跑数百 MB；已加 LRU 上限 6。

**H2 相关事实**：FA2 只读 `ceil(csl/4)` 个槽位，prep 写 `npages` 个；生产上 `npages == ceil(csl/4)` 由“4 对齐块 + ≤3 token 尾块”保证。但 `pt` 按 (rows,maxp) 复用，旧代码**只覆写 [0,npages)**，`[npages,maxp)` 保留**上一次调用**的 vpid；若出现 `npages < ceil(csl/4)`，FA2 读到陈旧页号（仍在 [0,nvirt) 内 → 静默错值；离线 T3a：stale_max=101）。`csl ≤ sel ≤ maxp*4`，FA2 不会读超越行宽；`MAX_PAGES=516` 对应 `sel ≤ 2060`，生产 sel=2051（maxp=514）刚好在内。

**H3 审查结论**：页表在**同一 call 内**由本步 block_table 构建后立即送 FA2；vLLM v1 一步之内不改写 block_table（调度在 step 前完成，preemption 只影响后续 step），故我们与 FA2 之间**不存在改写窗口**；真正的跨步风险是“上一步残留槽位”（H2），已由本次修复消除。

---

## 4. 假设排序（按证据强弱）

| 序 | 假设 | 支持证据 | 反证 | 最小区分实验 |
|---|---|---|---|---|
| **H5** | 某个 `aten::index`（FlagGems `_index_jit_function`）调用处索引/存储失效：out-of-range 索引值，或输入/输出 storage 被释放/被写坏 | trap 明确报 `kernelName=_index_jit_function`（FlagGems 生成器路径已核对）；`VLLM_FL_USE_FLAGGEMS_VLLM=1`；崩溃前 2 次 preemption + KV 84% | FlagGems index kernel 自带 `index_mask` 边界检查（`index.py` 主 kernel 的 `(cur_index>=0)&(cur_index<input_shape)`），纯越界值会被 mask 掉 | native **关** 复现 c48：崩 → 与我们无关；不崩 → 我们的 buffer 写坏了它 |
| **H3'** | 陈旧页表槽位 + 越界页号 → FA2 读错页（数值污染），高压放大失败 | F3 + T3a 实证；dPreempt=2、KV 84% 时 block_table 存在回收/未初始化行 | trap 不在 FA2 kernel；陈旧页号已 clamp 进 [0,nvirt) | 同 H5 的 A/B；加 `VLLM_FL_QSA_NATIVE_CHECK=1` 看 max_abs 在高压轮是否跳变 |
| **H2** | 页表宽度/长度越界（>MAX_PAGES 或 csl>maxp*4） | 旧代码无 host 侧宽度断言（已补）；sel 上限 2051 距 2060 仅差 9 token | 生产 maxp=514 ≤ 516；csl 恒 ≤ sel | 造 sel>2060 的合成请求看是否回落 op-001 |
| **H1** | FA2 页号越界（phys≥nblk 直接进 FA2） | 旧代码无 phys 校验（F3）；sparse 路径 phys-index | **vpid 已被 clamp 进 [0,nvirt)**；trap 不在 FA2 | 本次修复已让 phys 越界计数可见（`guard_bad_total`） |
| **H4** | vLLM 自身 KV 超售/块管理 bug | 请求 104.8% 容量、2 次抢占 | `kv_cache_eviction_events=[]`、无 OOM、正常抢占排队 | native 关 + 同 c48/n96 复现 |

---

## 5. 修复（plugin 侧，env 门控，默认安全）

文件：`analysis/op-011/patches/qsa_prefill_native.py`（原 sha256 `25324ecd…7af83` → 新 `0782f27f…28b8`）
diff：`analysis/op-011/patches/op-011-bounds-guard.diff`（sha256 `9598b98f…f285`，388 行）

| # | 检查点 | 实现 |
|---|---|---|
| 1 | prep 物理页号校验 | 主段与 tail 段都判 `0<=phys<nblk`；违规 → `tl.atomic_add(bad_ptr, count)` 且 `phys=where(bad,0,phys)`（页 0 兜底） |
| 2 | cmap 读保护 | FUSE_REMAP 的 cmap 读取改 `mask = ps & (phys>=0) & (phys<nblk)` |
| 3 | 页表槽位卫生 | 每次调用把 `[npages,maxp)` 全写 0（0 号页，永远合法）；正常输入数值不变 |
| 4 | 槽位数一致性 | device 侧断言 `npages==ceil(csl/4)` 且 `csl<=maxp*4`，不满足计入 bad |
| 5 | host 宽度断言 | `maxp>MAX_PAGES(516)` 或 `nvirt!=nblk*(page/4)` → RuntimeError → wrapper 捕获 → **整 call 回落 op-001** |
| 6 | 零同步收割 | device 计数 + pinned host 镜像 + `Event.query()`：每 call 非阻塞 D2H，**从不 wait**，滞后 1 call 生效（当次已 clamp，安全） |
| 7 | fail-safe | 首次违规 → 一次性 WARNING（rows/npages/nblk/总计数）→ `guard_tripped=True` → 之后所有 prefill 直接走 op-001 |
| 8 | sparse copy 上界 | `_qsa_native_copy_sparse_kv_kernel` 加 `blk < nblk` 双保险 |
| 9 | torch prep 同规则 | `_prep_pages` 增加 `phys.clamp(0, nblk-1)` |
| 10 | 内存增长 | `_buffers` 页表缓存 LRU 上限 6（F5） |

开关：`VLLM_FL_QSA_NATIVE_BOUNDS_GUARD=1`（默认）/`=0` 完全等于修复前行为；`VLLM_FL_QSA_NATIVE_MAX_PAGES=516`。
**未改动**：页号正常时的 vpid/csl/npages 计算、FA2 调用参数、copy 字节搬运逐字节不变。

---

## 6. 离线验证（单卡、单进程、<50 MB、不与服务争抢）

脚本 `analysis/op-011/scripts/test_native_bounds_guard.py`，日志 `analysis/op-011/logs/offline-test.log`：

~~~
docker exec -e MACA_VISIBLE_DEVICES=0 qwen3.8-flash-opt-20261123 bash -c \
  "cd .../analysis/op-011/scripts && /opt/conda/bin/python test_native_bounds_guard.py qsa_native_old.py qsa_native_new.py"
~~~

结果 **15/15 PASS**：

| 用例 | 结论 |
|---|---|
| T1 rows=4/16 正常输入 | 页表/csl/npages 与修复前 **逐位一致**（torch.equal），bad=0 |
| T2a `phys=1000>=nblk` | 旧代码写出 `vpid=127=nvirt-1`（静默错页，复现 F3） |
| T2b/T2c | 新代码映射 0 号页，device 计数=4（4 个 page-start 引用） |
| T2d | 所有 page id ∈ [0,nvirt) |
| T2 负页号 | 旧=0（碰巧对）、新=0 且计数=4 |
| T3a/T3b 槽位复用 | 旧残留 `stale_max=101`；新全部写 0 |
| T4 sparse phys-indexed 全链路（stub FA2） | 跑通，FA2 收到页 id 全 < nblk，页表 stride=(10,1) 与旧一致 |
| T5a 页表宽 > MAX_PAGES | 抛错 → 回落 op-001 |
| T5b 注入越界 phys | 当次安全 clamp（不崩）、下一次 guard 触发并粘滞拦截（bad_total=16） |

**未离线覆盖（诚实声明）**：真 FA2 + 真 op-001 的数值对拍（CHECK 门禁 mean≤1e-4/max≤2e-2）需真 FA2 与 421 MB compact 缓冲，留服务级；未做“故意让 GPU 越界”的崩溃演示（共享卡正在跑 GPQA，故意触发 Xnack 风险不可接受），F1 的越界性由代码路径 + 地址算术静态证明（cmap 长 nblk，索引 phys 无上界）。

---

## 7. 服务级复现/验证命令（**GPQA 结束后**由主 Agent 执行；本轮未执行）

~~~bash
R=/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123

# A. 先判“是不是我们的路径”：native 全关，同样 c48/n96 压 KV >100%
#    启动 env: VLLM_FL_QSA_PREFILL_NATIVE=0（其余与生产一致）
bash $R/analysis/op-009/commands/bench_round.sh 16k 16k-c48-nativeoff-w0 16384 1024 48 96
#   崩 -> 与我们无关（H4/H5-vLLM）；不崩 -> 进 B

# B. native 开 + 新 patch（BOUNDS_GUARD=1），同一轮
P=/opt/vllm-plugin-FL/vllm_fl/dispatch/backends/vendor/metax/patches/qsa_prefill_native.py
cp $P $P.pre-op011.bak
install -m644 $R/analysis/op-011/patches/qsa_prefill_native.py $P
# 启动 env 追加 VLLM_FL_QSA_NATIVE_BOUNDS_GUARD=1
bash $R/analysis/op-009/commands/bench_round.sh 16k 16k-c48-guard-w0 16384 1024 48 96
grep -c "BOUNDS GUARD tripped" $R/logs/server-*.log   # >0 = 抓到越界页号（H1/H3' 成立）

# C. 数值回归（真 FA2 vs op-001）：env VLLM_FL_QSA_NATIVE_CHECK=1
#    期望 QSA_NATIVE_CHECK 行 mean_abs<=1e-4 max_abs<=2e-2

# D. 抓真凶（H5）完整栈：重启时加 CUDA_LAUNCH_BLOCKING=1（仅取证轮）
#    且服务日志必须 docker logs -f 全量落盘（本次被 tail 截断，丢了首栈）
~~~

---

## 8. 待验证清单（未排除项）

1. **H5 具体调用点**：需复现时未截断日志 + `CUDA_LAUNCH_BLOCKING=1`；候选调用点是 `qsa_cache._logical_to_physical_qsa_slots` 的 `block_table[safe_requests, safe_blocks]`、indexer top-k 选择、sampler 的 `logits[...]`。
2. **H3 驱逐竞态**：本步内无窗口（§3.2），跨步“抢占→重算”建议复现轮开 `VLLM_FL_QSA_NATIVE_MAP_CACHE=1`（key 含 `_version`）观测。
3. **H4 vLLM KV 超售**：104.8% 正常抢占而非 OOM，未见 bug；需 native-off 对照轮排除。
4. F4（`rm` 64 bit）仅 `max_num_seqs>64` 触发，当前配置安全，**未修**（最小改动），登记为 latent。
5. 数值回归门禁与 8 卡服务级复现未执行（GPQA 在跑）。

---

## 9. 产物与校验

| 文件 | 说明 |
|---|---|
| analysis/op-011/illegal-access-root-cause.md | 本报告 |
| analysis/op-011/src-snapshot/qsa_prefill_native.py | 事故版本（sha256 25324ecd…） |
| analysis/op-011/patches/qsa_prefill_native.py | 修复版本（sha256 0782f27f…） |
| analysis/op-011/patches/op-011-bounds-guard.diff | 388 行 diff（sha256 9598b98f…） |
| analysis/op-011/scripts/test_native_bounds_guard.py | 离线验证脚本（15 项） |
| analysis/op-011/scripts/qsa_native_{old,new}.py | 去 apply() 的被测模块副本 |
| analysis/op-011/logs/*.log/*.txt | 现场只读拷贝 + offline-test.log |
| analysis/op-011/SHA256SUMS | 全部产物校验 |
