# op-006-aten-small-ops 追剩余非 GEMM 小算子收益（排查计划，未执行）

- 状态：**completed（2026-11-25 收口，见文末总结）**
- 分类：operator/replace（ATen 层排除列表扩展）+ 诊断（dispatch/autotune 开销）
- 目标场景：rerank-q64-d512-c64-n128（扩展 d1024/d2048 守护）
- 目标阶段：mixed
- 依赖：op-005 窄方案候选（FlagGems ATen 层已排除 8 个 GEMM 算子；p50 218.3 ms）
- 对照：op-002 全量 `USE_FLAGGEMS=0`（p50 209.8 ms）

## 1. 要回答的问题与目标

op-005（ATen 仅排除 GEMM）与 op-002（ATen 全关）之间还剩 **p50 约 8.5 ms（218.3 → 209.8）**。
这 8.5 ms 到底来自哪些 FlagGems ATen 算子？能否在**不新增代码**（只扩展 op-005 已有的
`VLLM_FL_FLAGOS_ATEN_EXCLUDE` 列表）的前提下拿回大部分？

完成标准（预冻结）：
- **主目标**：p50 至少再降 2 ms（≥ 8.5 ms 中的约 1/4），且 p99 不劣化超过 3 ms；
- **理想**：再降 5 ms 以上（回到 213 ms 以内）；
- **停止条件**：连续 2 个候选无明显收益（<0.8 ms）或出现数值/排序回归，则停止并向“dispatch/autotune
  开销”或“非算子层（调度/CPU）”方向收敛，不无限堆算子。
- 每个保留项必须满足：29 对分数 max_abs_error ≤0.02、排序 12/12 一致、默认关闭路径无变化。

## 追加排查（2026-11-24 下午）：纠正 "blacklist 没关掉 ATen 算子" 的误判

用户质疑 "Plugin 架构下 `VLLM_FL_FLAGOS_BLACKLIST` 应该能关 FlagGems ATen 算子，为什么没关"。
做了逐层取证，结论是 **enable(unused=...) 其实是能关的，之前的判断错了**：

### 证据 1：注册表层面（独立进程，dispatch_dump）

| 操作 | `aten::mm` / `addmm` / `linear` / `bmm` 的 FlagGems 注册 | FlagGems 注册算子总数 |
|---|---|---|
| `enable()` 全开 | 1 / 1 / 1 / 1 | 1820 |
| `enable(unused=[8 个 GEMM 名])` | **0 / 0 / 0 / 0** | **1809**（正好去掉 11 个 GEMM overload） |
| `only_enable(include=_FULL_CONFIG 名 - GEMM)` | 0 / 0 / 0 / 0 | **1085** |

→ `enable(unused=...)` 对配置的 GEMM 算子确实生效；服务内探针也记录到
`before_enable mm_regs=0 → after_enable mm_regs=0`（服务进程里 `aten::mm` 无 FlagGems 注册）。

### 证据 2：原生 blacklist 服务实测（私有副本只改 thead.yaml，不改代码）

| 配置 | FlagTune mm 行 | oplist | p50 | rps |
|---|---:|---:|---:|---:|
| 原生 `flagos_blacklist=[GEMM×8]` | 10 | 19 | 240.4 ms | 202.7 |
| `VLLM_FL_FLAGOS_ATEN_EXCLUDE`（op-005 `only_enable` 路径） | 0 | 11 | **219.4 ms** | **233.6** |
| 原生 `flagos_blacklist=[index,to_copy]` | 10 | 16 | 238.1 ms | 206.6 |
| 原生 `flagos_blacklist=[index]` | 10 | 17 | 246.9 ms | 162.8 |
| 原生 `flagos_blacklist=[to_copy]` | 10 | 17 | 241.3 ms | 202.2 |
| 原始全开（对照） | 10 | 19 | 237–239 ms | 203–206 |

→ 关 GEMM 本身几乎不提速（240 vs 237）；关 index/to_copy 也不提速。**提速只出现在 op-005 的
`only_enable(include=...)` 路径**，而它的注册集合是 1085 个算子（比原生 blacklist 的 1809 少 724 个）。

### 证据 3：名称匹配根因（为什么两个路径注册集合差 724）

- FlagGems 的 include/exclude 列表匹配的是**内部算子名**（如 `index`、`to_copy`），不是 ATen schema 名
  （`index.Tensor`、`_to_copy`）。实测：`enable(unused=["to_copy","index"])` 能去掉
  `aten::_to_copy` 与 `aten::index.Tensor`；而 `enable(unused=["_to_copy","index.Tensor"])` 去不掉。
- op-005 的 include 列表来自 `flag_gems._FULL_CONFIG` 的条目名，含 schema 式名字，因此 include
  匹配时**额外漏掉 724 个算子**（1085 vs 1809）。即 op-005 的实际语义不是“仅排除 GEMM”，
  而是“排除 GEMM + 约 724 个命名不匹配的算子”。

### 证据 4：FlagTune 不是原因

`USE_FLAGTUNE=0`（保留全部 FlagGems 算子、FlagTune 行 0）：p50 236.2 ms、rps 204.5 → 无收益。
`USE_FLAGTUNE_COST_MODEL=0` 启动异常，未纳入。

### 当前未解问题与下一步（op-006 继续）

1085 算子（219 ms）vs 1809 算子（238 ms）的 19 ms 差，用模型实际使用的 32 个 cpu_op 逐项比对，
只有 `aten::index.Tensor` / `aten::_to_copy` 两个 op 不同；但原生排除这两个只得到 238 ms。
说明：
1. 差异可能来自这 724 个“被漏掉”的算子中某个间接影响（如 inductor 分解/融合选择、隐式 op）；
2. 或 `only_enable` 与 `enable` 两条注册路径对 torch.compile 的可见行为不同（需对比编译产物）。

**下一步（op-006 Step 2）改为**：
1. 取 full 注册集合差集（1809 − 1085 = 724 个 op 名），与 baseline trace 的 cpu_op/GPU kernel 名单
   求交，定位所有“模型可能用到但被 only_enable 漏掉”的 op；
2. 用原生 `enable(unused=[候选内部名...])` 逐轮排除（不再用 only_enable），确认能否复现 219 ms；
3. 若仍不能，转向对比两条注册路径下 torch.compile 的编译产物/图差异（同一请求、同一 shape），
   判断是否属 compiler 行为差异而非算子集合；
4. 结论落地：若收益不可由原生 blacklist 复现，则 op-005 的“窄方案”需重新评估（它依赖私有补丁
   且机制与标签不符），候选状态应回到“待复核”，不能直接作为 PR 基础。

## R7d 执行结果（2026-11-24 23:05）：高精度稳态复核 + 小组合收窄

### Part 1：高精度稳态复核（warmup 2048 + 6 轮 × 128，取第 3–6 轮）

| 配置 | 6 轮 p50（ms） | 第 3–6 轮中位数 | rps（6 轮） | oplist/FlagTune |
|---|---|---:|---|---|
| native all-on | 238.1 / 231.9 / 235.7 / 233.2 / **3411.0(stall)** / 258.6 | **247.2**（含 stall；剔除 stall 轮后 ~241.9） | 192.9 / 215.4 / 208.9 / 206.1 / 18.5 / 188.2 | 18 / 10 |
| **op-005 include 路径** | 214.0 / 217.1 / 215.0 / 212.2 / 216.8 / 214.6 | **214.7** | 237.2 / 237.1 / 238.5 / 238.1 / 237.8 / 237.9 | 11 / 0 |

**结论**：op-005 路径在 6 轮内完全稳定（214.0–217.1 ms、rps 237–238，无 stall）；native 路径
仍有偶发 3.4 s 级 stall（6 轮中 1 次，rps 掉到 18.5）和 258.6 ms 的高轮，第 3–6 轮中位数
~242–247 ms。稳态差距 **~25–30 ms**，且 native 的长尾显著更差。

### Part 2：小组合收窄（B2 基础 + 单/双组，≤113 名字）

| 组合 | 排除名字数 | 4 轮 p50（ms） | 中位数 | 对比 B2（230.4） |
|---|---:|---|---:|---|
| B2 + G3 | 61 | 234.2 / 241.5 / 232.0 / 233.2 | 233.6 | +3.2（无收益） |
| B2 + G4 | 61 | 231.5 / 239.8 / 234.2 / 229.1 | 231.7 | +1.3（无收益） |
| B2 + G8 | 61 | 240.6 / 237.0 / 232.3 / 230.7 | 231.5 | +1.1（无收益） |
| B2 + G3 + G4 | 113 | 230.5 / 229.9 / 232.1 / 236.4 | 230.5 | +0.1（无收益） |

**结论**：小组合的最优结果（B2+G3+G4）为 230.5 ms，与 B2 的 230.4 ms 持平；没有任何组合
接近 op-005 的 214.7 ms。**纯原生 blacklist 路径的上限就是 ~230 ms**，已确认无法通过调整
排除名单继续向下。

### 最终判断（op-006 可以收口）

1. **op-005 的 include 路径是目前唯一能稳定达到 ~214–217 ms 的方案**，6 轮稳定、无 stall、
   数值 max_abs_error 0.005952 / 排序 12/12 不变；其本质是“用 `only_enable` 白名单注册 1085 个
   ATen 算子”，而不是“排除 GEMM”。
2. **纯原生 blacklist（B2 系）上限 ~230 ms**，与 native all-on 的稳态 ~235 ms 只有约 5 ms 差距；
   无法达到 include 路径效果，不建议作为最终候选。
3. 剩余可选方案：
   - **A. 保留 op-005（include 路径）**：214.7 ms，稳定；代价是私有 Plugin 补丁 + 语义需在 PR 中
     说明为“include 白名单策略”；
   - **B. 退回 op-002（`USE_FLAGGEMS=0`）**：209.8 ms，最简单（单环境变量）、但注册面最广；
   - 不建议再继续调排除名单（已证上限）。
4. 记录：`01-baseline/op006-R7d-P1-native|P1-op005|P2-G3|P2-G4|P2-G8|P2-G3-G4/measure.json`。

## R7c 执行结果（2026-11-24 22:40）：缓存移植**不能迁移收益**；稳态复核确认差异来自运行时注册路径

方法：四格，全部 warmup 2048 + 4 轮 × 128（判据取稳态轮，避开第 3 轮偶发 stall）：

| 配置 | 缓存根 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 | 稳态（2/4 轮） | oplist/FlagTune |
|---|---|---:|---:|---:|---:|---:|---|
| native-native | vc_native | 236.6 | 231.1 | 347.6(stall) | 232.2 | **231.6** | 18 / 10 |
| native + op-005 缓存 | vc_mix_n2o | 227.7 | 228.2 | 352.7(stall) | 229.4 | **228.8** | 18 / 10 |
| op-005-op-005 | vc_op005 | 216.2 | 212.0 | 215.7 | 210.0 | **211.2** | **11 / 0** |
| op-005 + native 缓存 | vc_mix_o2n | 218.1 | 218.2 | 217.5 | 213.6 | **215.9** | 11 / 0 |

### 结论

1. **缓存移植不迁移收益**：native 配上 op-005 的编译缓存后仍为 228.8 ms（仅比 231.6 好约 3 ms），
   远达不到 op-005 的 211.2 ms；反向 op-005 配 native 缓存仍是 215.9 ms（仍快）。
   → 编译缓存不是主因；两路径的性能差异**由运行时注册路径决定**，缓存只是结果。
   （可能原因：缓存 key/guard 与配置绑定，跨配置复制后大量条目未被复用或触发重编译。）
2. 稳态复核确认差距约 **16–20 ms**（native 229–232 vs op-005 211–216）；两路径的 oplist/FlagTune
   差异（18/10 vs 11/0）与性能差异稳定共存。
3. 第 3 轮在 native/native+cache 两格出现 347–353 ms 的偶发 stall（op-005 两格没有），
   说明 native 路径（FlagGems 全量注册）还存在周期性长尾，与 op-005 的稳定低延迟形成对比。
4. 结合 R7b（编译 kernel 178 vs 28）与 R7c（缓存不可移植），可确定：**收益来自“运行时注册集合
   决定的内核选择/派发路径”，且该路径还会改写编译图的组成**；不是单纯缓存或单一算子快慢。

### R7d 计划（收尾方向）

1. **高精度稳态复核**（去掉第 3 轮 stall 干扰）：每格 warmup 2048 + 6 轮，取第 3–6 轮中位数，
   固定 `VLLM_CACHE_ROOT` 预热后再测，给最终对照一个干净数字（预期 native ~231、op-005 ~214）。
2. **组合收窄尝试**：B2（230.4）+ 小批“有贡献嫌疑”的组（如 G3/G4/G8 各 ~60 名字，单次 ≤120 名字），
   做 2–3 次小组合，看能否到 ~222–226；若不能，接受“只有 include 路径能稳定达到 ~214–217”。
3. 结论落地：把 op-005 的语义从“排除 GEMM”改为“**include 白名单路径**（注册 1085 个算子）”，
   在 PR 中作为显式策略讨论；默认关闭、非目标模型不变。若上游不接受，则退回 `USE_FLAGGEMS=0`
   （op-002，209.8 ms）作为更简单的候选。
4. 记录：`01-baseline/op006-R7c-*/measure.json`（native-native `8e292abb…731a`、native-op005cache
   `ab0e0d41…f099`、op005-op005 `415e0e9a…4121`、op005-nativecache `9905c702…45c2`）。

## R7b 执行结果（2026-11-24 22:25）：编译产物对比——**两条路径的编译产物结构差异巨大**

方法：用独立缓存根（`VLLM_CACHE_ROOT=/root/vc_<tag>`、`TORCHINDUCTOR_CACHE_DIR=/root/ic_<tag>`）
分别启动 native（`/opt` 原装）与 op-005（私有副本 + `VLLM_FL_FLAGOS_ATEN_EXCLUDE`）两格，
跑 warmup 1024 后统计缓存条目与 kernel 模式。

| 指标 | native（`enable` 全量） | op-005（`only_enable` 1085） | 差异 |
|---|---:|---:|---|
| `torch_compile_cache` 体积 | 24 MB | 7.7 MB | **-68%** |
| 缓存文件数 | 1297 | 226 | **-83%** |
| Triton kernel 三元组（ttir/llir/hgbin/source 各计数） | **178** | **28** | **-84%** |
| `index_linearized` 出现次数（kernel 名/源码） | 1223 | **0** | **完全消失** |
| `mm_kernel` | 43 | **0** | 完全消失（GEMM 走 vendor） |
| `index` 出现次数 | 1888 | 161 | -91% |
| `addmm` | 32 | 40 | 相近 |
| `triton_poi_fused` / `triton_per_fused` | 28 / 38 | 28 / 38 | 相同 |
| `layer_norm` / `embedding` / `gelu` / `sigmoid` / `zeros` | 873/154/168/45/30 | 873/154/168/45/30 | 相同 |

示例 kernel 名对比（两格都有）：`triton_per_fused_add_native_layer_norm_0`、
`triton_poi_fused_gelu_1`、`randn_kernel`；native 额外有 `_index_linearized_jit_function`、
`mm_kernel_ppu` 等 **150 个** op-005 根本不编译的 Triton kernel。

（注：为隔离缓存，两格均为冷缓存启动；当轮 warmup 1024 不足以完全进入稳态，
native p50 776 ms / op-005 268 ms 不作为性能结论，只用于产物采样。）

### 结论（R7b）

1. **两条路径的编译产物确实不同**：op-005 路径少编译约 **150 个 Triton kernel**（178→28）、
   缓存体积小 68%。差异集中在 `index_linearized`（embedding/索引类，1223→0）与
   `mm_kernel`（43→0，GEMM 已走 vendor）等在 `_FULL_CONFIG` 中“名字不匹配”的算子。
2. 这解释了为什么 R3–R7a 用“排除算子”无法复现：这些 kernel 在 native 路径由 **FlagGems 的
   ATen 替换**在 trace 期被调用并编译；op-005 的 include 列表漏掉它们后，**它们根本不进入
   编译图**，于是热路径上少了约 150 个 kernel 的启动/派发开销 —— 这是“编译可见性/图构成”
   效应，而不是“某个算子比另一个快”。
3. 与前序 CPU profile 一致：native 的 `aten::index`（单次 3352 µs）与 `_to_copy`/`copy_` 族
   在 op-005 路径下不再以 FlagGems kernel 形式出现。

### R7c 计划（决定性因果验证）

1. **缓存移植实验**：保持服务配置为 native，但把 op-005 的编译缓存目录内容复制到 native 的
   缓存根（或反之），观察 p50 是否随之改变：
   - 若 native + op-005 缓存 → 217 ms，则证明“编译产物”是主因；
   - 若仍 236 ms，则说明运行时注册仍决定内核选择，缓存只是结果。
2. **更稳的稳态复核**：用隔离缓存但“先编译后测量”（warmup 2048 + 仅取第 3–4 轮），
   确认两路径在各自冷/热缓存下的稳态 p50，排除本轮冷缓存的干扰。
3. 若确认编译产物为主因，则最终候选的表述改为“**必须走 `only_enable` 路径以保持编译图一致**”
   （而非“排除 GEMM”），并把 `VLLM_FL_FLAGOS_ATEN_EXCLUDE` 的语义明确为“include 模式”，
   或在 PR 中改为显式 `only_enable` 白名单策略。
4. 记录：`01-baseline/op006-R7b-native/{summary.txt,warm.json}`、
   `01-baseline/op006-R7b2-native|op005/{summary.txt,warm.json}`；原始缓存保留在容器
   `/root/vc_native`、`/root/vc_op005`（各 24 MB / 7.7 MB，可随时复查）。

## R7a 执行结果（2026-11-24 22:10）：158 个不可映射 base 分 4 批，**四批均无收益**

同一口径（warmup 1024、4 轮 × 128、判据第 2–3 轮）；基准 B2 = native `[GEMM,index,to_copy]`
（判据 230.4 ms / rps 215.0）。每批在 B2 基础上叠加一个不可映射批次（batch 文件：
`03-opt/op006-r7-batches.json`，4 批各 ~39–40 base / 89–90 ATen op / 47–52 排除名）。

| 配置 | 4 轮 p50（ms） | 判据（2–3 轮） | 与 B2 差 | overall p50 | rps | oplist/FlagTune |
|---|---|---:|---:|---:|---:|---|
| B2（参照） | 229.9 / 230.9 / 231.6 | 230.4 | — | 230.9 | 215.0 | 17 / 10 |
| B2 + 不可映射批 1 | 239.7 / 237.6 / 232.4 / 231.7 | **238.7** | +8.3 | 235.3 | 209.7 | 17 / 10 |
| B2 + 不可映射批 2 | 234.2 / 241.0 / 233.4 / 232.5 | **237.2** | +6.8 | 234.2 | 210.5 | 17 / 10 |
| B2 + 不可映射批 3 | 228.8 / 237.4 / 236.9 / 236.6 | **237.2** | +6.8 | 235.6 | 211.2 | 17 / 10 |
| B2 + 不可映射批 4 | 237.2 / 245.6 / 230.7 / 233.9 | **238.2** | +7.8 | 237.0 | 209.6 | 17 / 10 |

### 结论（R7a 否定“算子集合”假设）

1. 4 批不可映射 op 叠加后判据 237.2–238.7 ms，**全部比 B2（230.4）更差**，无一命中；
   且 oplist 全程 17、FlagTune 10 不变 → 这些 op 本来就不在 FlagGems 注册集合里，
   排除它们只是在改变排除名单规模（R2 式的轻微开销），不改变注册/执行路径。
2. 至此**native 反向排除的二分已穷尽**：mapped 367 op（R3/R4/R6）+ unmapped 357 op（R7a）
   全部测过，均无法在 B2（230.4）之上继续逼近 op-005（217.6）。
3. 因此剩余 ~13 ms 的差异**不是“多排除/少排除某几个 ATen 算子”**能解释的；
   结合两路径的可观测差异（oplist 17 vs 11、FlagTune 10 vs 0、注册总数 1780 vs 1085），
   最可能是 **`only_enable(include=...)` 与 `enable(unused=...)` 在 torch.compile 可见性/算子导入
   时序上的差异导致的编译期融合不同**（或 compile cache key 命中不同缓存），属于编译期效应。

### R7b 计划（转向编译期证据）

1. 固定同一服务/同一请求 shape（q64/d512、C64、32 请求），分别用 **op-005 路径** 与
   **B2/native 路径** 启动，设置 `TORCH_LOGS=output_code`（或 `torch._inductor` 的 debug 输出）
   采集编译产物；对比：生成的 kernel 数、融合组、`extern_kernels` 调用（尤其 `_to_copy`/`copy_`
   是否被融合掉）、以及每个 graph 包含的 op 列表。
2. 对比 `/root/.cache/vllm/torch_compile_cache` 下两路径生成的缓存条目（大小/数量/hash），
   检查是否命中不同编译缓存（这能解释“注册集合不同 → 编译产物不同 → 13 ms”）。
3. 若确认是编译期融合差异：把结论写成“须保证 `only_enable` 路径的编译可见性”作为候选边界，
   并评估是否可用 `TORCHINDUCTOR_CACHE_DIR` 隔离/预热来固化更优编译产物。
4. 记录：`01-baseline/op006-R7-B1..B4/measure.json`（B1 sha256 `4fa4f98e…bdc1`）。

## R6 执行结果（2026-11-24 21:55）：B2 + 单组逐个叠加，**八组均无叠加收益**

同一口径（warmup 1024、4 轮 × 128、判据第 2–3 轮）；基准 B2 = native `[GEMM,index,to_copy]`
（R5b：判据 230.4 ms / rps 215.0）。每格在 B2 基础上只叠加一个 mapped 组（~46 ATen op /
~60 名字）。oplist 全程 17、FlagTune 10（说明叠加的组几乎不改变注册数）。

| 配置 | 4 轮 p50（ms） | 判据（2–3 轮） | 与 B2 差 | overall p50 | rps |
|---|---|---:|---:|---:|---:|
| B2（参照） | 229.9 / 230.9 / 231.6 | 230.4 | — | 230.9 | 215.0 |
| B2 + G1 | 232.4 / 231.7 / 230.7（第 1 轮 235.9） | 231.2 | +0.8 | 231.8 | 212.8 |
| B2 + G2 | 234.5 / 234.2 / 233.3（第 1 轮 233.2） | 234.4 | +4.0 | 233.7 | 211.1 |
| B2 + G3 | 231.6 / 231.2 / 233.4（第 1 轮 231.4） | 231.4 | +1.0 | 232.2 | 212.4 |
| B2 + G4 | 236.6 / 231.8 / 230.4（第 1 轮 233.8） | 234.2 | +3.8 | 232.3 | 212.2 |
| B2 + G5 | 242.0 / 233.3 / 230.5（第 1 轮 227.2） | 237.7 | +7.3 | 232.9 | 212.1 |
| B2 + G6 | 229.5 / 232.2 / 237.8（第 1 轮 231.1） | 230.9 | +0.5 | 233.0 | 212.4 |
| B2 + G7 | 234.7 / 231.3 / 233.3（第 1 轮 231.2） | 233.0 | +2.6 | 232.0 | 211.7 |
| B2 + G8 | 235.4 / 233.0 / 232.1（第 1 轮 228.8） | 234.2 | +3.8 | 232.4 | 211.9 |

### 结论

1. **没有任何 mapped 组在 B2 之上带来收益**：八格判据 230.9–237.7 ms，全部 ≥ B2 的 230.4 ms；
   rps 也全部低于 B2（211–213 vs 215）→ 收益不是“分布式相加”，而是集中在 B2 已有的
   `index`/`to_copy` 与 op-005 路径的**其它差异**上。
2. B2（230.4）与 op-005（217.6）之间仍差 **~13 ms**，且无法用 mapped 367 op 的解释；
   结合 R3/R4（单组无命中）与 R6（叠加无收益），可以确定：**mapped 组整体不是来源**。
3. 剩余两条可能路径：
   - (a) 那 **158 个不可映射 base（357 op）** 中仍有贡献者（含 `_foreach_*`、位运算、
     量化/稀疏、`biased_dropout` 等）；
   - (b) op-005 的 `only_enable` 路径与 native `enable` 在 **torch.compile 可见性/融合**上不同
     （FlagTune 10 vs 0 也提示两条路径的算子导入/注册时序不同），这属于编译期效应，
     无法通过“多排除几个算子”复现。

### R7 计划

1. 先做 (a)：把 357 个不可映射 op 按其 base 名分 4 批（每批 ~90 op、控制名字数 ≤ ~120），
   在 **B2 基础**上逐批叠加排除；命中批再二分到单名。预计 4–6 轮、~20 min。
2. 若 (a) 全无收益，转 (b)：同请求同 shape 下对比两路径的编译产物：
   `TORCH_LOGS=output_code` / `torch._inductor` 缓存 diff，或对比 `aot` graph 的 op 列表与融合
   数量；并检查 compile cache key 是否因注册集合不同而命中不同缓存。
3. 记录：`01-baseline/op006-R6-G1..G8/measure.json`（G5 sha256 `0c5586db…59bc`、
   G6 `73729573…c3`、G7 `f6e4c332…d815`、G8 `461939b8…939a`）。

## R5b 执行结果（2026-11-24 21:25）：B1/B2 同口径对照，**部分复现（约 6 ms），未完全复现**

同一口径（warmup 1024、4 轮 × 128、判据第 2–3 轮）；两格均只改私有副本 `thead.yaml` 的
`flagos_blacklist`（native `enable(unused=...)`），无代码改动。

| 配置 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 | 判据（2–3 轮均值） | overall p50 / rps | oplist / FlagTune |
|---|---:|---:|---:|---:|---:|---:|---|
| 参照：native all-on（R5a） | 282.9 | 238.7 | 232.7 | 237.6 | 235.7 | 235.7 / 204.9 | 18 / 10 |
| 参照：op-005 only_enable（R5a） | 266.0 | 219.0 | 216.2 | 215.2 | **217.6** | 216.3 / 238.2 | 11 / 0 |
| **B1：native `[GEMM]`** | 289.9 | 235.7 | 237.1 | 233.2 | **236.4** | 234.0 / 207.6 | 19 / 10 |
| **B2：native `[GEMM,index,to_copy]`** | 286.4 | 229.9 | 230.9 | 231.6 | **230.4** | 230.9 / 215.0 | **17 / 10** |

### 结论

1. **B1 与 native all-on 持平（236.4 vs 235.7）**：再次确认关 GEMM 本身无收益；
2. **B2 比 B1 快约 6 ms（230.4 vs 236.4）、rps +7.4**：`index`/`to_copy` 确实是真实贡献者之一，
   但只解释了 19 ms 差距的约 1/3，**距 op-005 的 217.6 ms 还差约 13 ms**；
3. B2 的 oplist 17（B1 19）说明这两个排除确实生效；FlagTune 仍 10（区别于 op-005 的 0，
   后者是 `only_enable` 路径不触发全量 op 导入所致）；
4. 因此“纯原生 blacklist = GEMM+index+to_copy”**还不能替代 op-005 路径**；剩余 ~13 ms 需继续定位。

### R6 计划（小步组合，避免 R2 式大列表塌陷）

1. 以 B2 为基础，**每次只叠加一个 mapped 组**（G1…G8，单个 ~55–60 名字），看 p50 是否从 230.4
   继续下降；若有多个组各贡献 1–3 ms，则说明收益是**分布式相加**的（这也解释了为什么单组都
   不命中 219）；
2. 组内命中后再二分到单名，最终争取用纯原生 blacklist 组合达到 ~218；
3. 若叠加所有组仍停在 ~226+，则剩余差异转 compile 期注册可见性验证（op-005 与 native 的
   编译图/融合差异），不再继续堆排除项。
4. 记录：`01-baseline/op006-R5b-B1-gemm-only/measure.json`（sha256 `0008b325…57ed`）、
   `01-baseline/op006-R5b-B2-gemm-index-tocopy/measure.json`（sha256 `d3f4674a…9912`）。

## R5a 执行结果（2026-11-24 20:50）：**219 ms 可复现**（同一口径复测）

同一口径（warmup 1024、4 轮 × 128、判据第 2–3 轮）顺序测两格：

| 配置 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 | 判据（2–3 轮均值） | overall p50 / rps | oplist / FlagTune |
|---|---:|---:|---:|---:|---:|---:|---|
| native all-on（原始 /opt） | 282.9 | 238.7 | 232.7 | 237.6 | **235.7** | 235.7 / 204.9 | 18 / 10 |
| **op-005 only_enable 路径** | 266.0 | 219.0 | 216.2 | 215.2 | **217.6** | **216.3 / 238.2** | **11 / 0** |

**结论：219 ms 不是历史偶然，当前环境可稳定复现（216–219 ms）；同口径 native 基线 235.7 ms，差距 ~18–19 ms 真实存在。** 第 1 测量轮仍有 266–283 ms 的预热残差，判据用 2–3 轮是合理的。

### 关键推论

1. 之前“native 关 GEMM = 240 ms”与本轮 native all-on 235.7 ms 一致（差在噪声内），再次说明**关 GEMM 本身不提速**；
2. op-005 路径相对 native 的 18–19 ms 收益必须来自它**少注册/不同注册**的部分。模型用到的 46 个 cpu_op 中，两路径注册差异已知只有 `aten::_to_copy` 与 `aten::index.Tensor`；但早前“native 排除 index/to_copy”只用 warmup 512/3 轮测得 238 ms，未在 R5a 口径下复测过，**不能排除是当时口径/抖动导致**。
3. 因此 R5b 首先做两格对照（同 R5a 口径）：
   - B1：native `enable(unused=[GEMM])`（expect ≈236）
   - B2：native `enable(unused=[GEMM, index, to_copy])`（若 ≈217 则原因锁定为 index/_to_copy，最终候选可做成纯原生 blacklist；若仍 ≈236 则不是这两个 op，转 compile 期注册可见性验证）
4. 记录：`01-baseline/op006-R5a-native-all/measure.json`、`01-baseline/op006-R5a-op005/measure.json`（sha256 `adb51a84…8ab33e`）。

## R4 执行结果（2026-11-24 18:15）：G5–G8 单组，warmup 1024，判据第 2–3 轮，**四组均未命中**

配置同 R3（native 反向排除 = GEMM + 单组 base 名），warmup 1024、4 轮 × 128（C64，q64/d512）；
判定按第 2–3 轮 p50（目标 ≤230 ms）。oplist 18–19、FlagTune 10（单组排除对注册数几乎无影响）。

| 组 | 名字数 | 第 2 轮 p50 | 第 3 轮 p50 | 判据（2–3 轮均值） | 第 4 轮 p50 | overall p50 / rps | 判定 |
|---|---:|---:|---:|---:|---:|---:|---|
| G5 | 56 | 247.0 | 234.9 | **241.0** | 231.5 | 246.0 / 166.7 | 未命中 |
| G6 | 60 | 235.7 | 240.2 | **238.0** | 325.9（stall） | 242.4 / 185.5 | 未命中 |
| G7 | 59 | 237.1 | 232.6 | **234.8** | 238.7 | 236.0 / 183.4 | 未命中 |
| G8 | 59 | 233.7 | 231.3 | **232.5** | 236.0 | 235.0 / 209.3 | 未命中（最接近） |

对照：native 基线 240.4 ms / rps ~203；op-005 目标 219.4 ms。

### 解读

1. **8 个 mapped 组（G1–G8）单组全部未命中**：最好的 G8 判据 232.5 ms，距 219.4 仍差 13 ms；
   G5–G8 的稳态 p50 集中在 231–241，G1–G4 在 233–240，彼此差异在波动范围内。
2. **收敛趋势仍在**：每组第 1 个测量轮都 ~285 ms，第 2–4 轮逐步下降（G5 247→235→232、G8 234→231→236），
   说明即使 warmup 1024 也仍有残差；但即使取最有利的第 3–4 轮，也没有任何组到 219。
3. 结论：**mapped 的 304 个内部名（367 op）整体不构成 219 ms 的来源**。下一步只剩
   **158 个不可映射 base（357 op）**（`index`、`_foreach_*`、位运算、量化/稀疏等），
   它们只能通过 native 反向排除覆盖；另外需复核“219 ms 是否真的可稳定复现”
   （op-005 的 219.4 在多次独立运行中是否成立，需用同样的 warmup 1024/判据重测一次 op-005 路径）。

### R5 计划（按优先级）

1. **R5a：复核 op-005 基线**——用 warmup 1024 + 第 2–3 轮判据重测 `only_enable` 路径（op-005），
   确认 219 ms 在当前环境仍可复现；若复现不了，则此前 219 vs 240 的差异可能是环境/缓存效应，
   应停止算子二分，转 compile 可见性验证。
2. **R5b：不可映射 357 op 二分**——按 base 分成 2 组（各 ~180 op）先粗分，命中再细分；
   注意单组排除规模要控制在 ~60–90 个名字，避免 R2 式大列表塌陷。
3. 若 R5a 复核失败或 R5b 全无命中 → 方向转为 compile 期注册可见性 / 缓存键验证。

## R3 执行结果（2026-11-24 18:10）：G1–G4 单组各一轮，**四组均未命中**

配置：native 反向排除 `flagos_blacklist = GEMM 8 名 + <单组 base 名>`，每组仅列该组 ATen op 的
base 名（含去下划线变体）；仅改私有副本 `thead.yaml`，无代码改动。每组：重启 → warmup 512 →
3 轮 × 128（C64，q64/d512，超时 900 s）。oplist 均为 19、FlagTune 均为 10（说明单组排除对
注册数几乎无影响，行为与 native 基线同族）。

| 组 | 排除名字数 | 3 轮 p50（ms） | overall p50 | overall rps | 判定 |
|---|---:|---|---:|---:|---|
| G1 | 57 | 302.9 / 324.6 / 237.9 | 250.4 | 178.0 | **未命中**（前两轮仍有预热/抖动，第 3 轮 237.9 回到基线） |
| G2 | 55 | 289.1 / 237.0 / 240.2 | 239.1 | 180.1 | **未命中**（稳态 237.0/240.2） |
| G3 | 60 | 290.4 / 236.1 / 233.4 | 237.7 | 205.7 | **未命中**（稳态 233–236，最接近但仍 >230） |
| G4 | 59 | 290.2 / 241.9 / 234.3 | 236.3 | 207.5 | **未命中**（稳态 234–242） |

对照：native 基线（GEMM 排除）p50 240.4 ms / rps ~203；op-005 目标 219.4 ms。

### 解读

1. G1–G4 单组都不含 219 ms 来源；G3/G4 稳态 233–236 ms 略低于基线但在波动范围内
   （多次基线测量 237–240）。
2. R2 的 527 ms 塌陷在单组下**完全不复现** → R2 是“200+ 名字一次性排除”的规模/交互效应，
   不是某个单组引起；说明 `flagos_blacklist` 在大规模配置下会走异常路径。
3. 四组的第一测量轮均 ~290 ms，之后收敛到 234–241，说明当前 warmup 512 仍略不足；
   后续统一改为 warmup 1024 + 只取第 2–3 轮稳态判定，避免把预热残差当效果。

### R4 计划

- 继续单组 G5、G6、G7、G8（R1 已测 G7 组合，G7 单独未测）——约 16 min；
- 若 8 组单组均无命中，则二分 158 个不可映射 base（357 op，含 `index`、`_foreach_*`、位运算）；
- 若仍无命中，转向 compile 期注册可见性验证（`TORCH_LOGS=output_code`/aot graph 对比）；
- R2 的大列表塌陷阈值另立小项排查（不作为主二分路径）。

## R2 执行结果（2026-11-24 17:55）：**未命中，且出现明显负优化**

- 配置：native 反向排除，`flagos_blacklist = GEMM 8 名 + G1–G4 的 base 名`（含大小写与去下划线变体），
  共 **207** 个名字；覆盖 G1–G4 的 184 个 ATen op。仅改私有副本的 `thead.yaml`，无代码改动。
- 路径命中：oplist 仍为 **19**（与 baseline 相同，说明这 184 个 op 大多本来就不是 FlagGems 注册项，
  或名字未匹配到内部注册键）；FlagTune 10 行。
- 结果（384/384 成功）：

| 指标 | native 基线 | **R2** | 目标 |
|---|---:|---:|---:|
| p50 | 240.4 ms | **527.3 ms** | 219.4 ms |
| 稳态三轮 p50 | 239–241 | **534.8 / 648.7 / 493.2** | 213–221 |
| rps | ~203 | **76.4**（77.9 / 65.6 / 89.3） | ~234 |
| p99 | ~300 | 1054.2 ms | ~280 |

**判定：未命中（且显著退化，p50 约为 baseline 的 2.2×）。**

### 解读

1. 这不是“命中了但变慢”，而是**大规模排除把部分落在热路径上的算子赶到了更慢的实现**
   （或触发了 FlagGems 的 fallback/参考实现路径），导致整体吞吐塌陷；oplist 仍 19 说明
   “注册数”没有明显下降，性能却下降 2 倍，更像是**实现路径改变**而非注册数量变化。
2. 因此**按大组一次性排除的二分方式不可用**：大黑名单会混合“去掉了多少算子”和
   “把热路径算子换成慢实现”两种效应，无法解释 219 ms 的来源。
3. 下一步应改为**单组/单算子小步排除**，并且每组都要检查是否出现这种塌陷：
   - R3：仅 G1、仅 G2、仅 G3、仅 G4 各测一次（4 轮，约 12–15 min），先定位是哪一组造成
     R2 的 527 ms 塌陷（排除该组后其余组再用于找 219 ms）；
   - 若单组都不塌陷，则 R2 的塌陷可能来自“200+ 名字的配置规模”本身（例如触发 FlagGems
     全局 fallback 或不稳定注册顺序），需要用二分缩小到具体触发阈值；
   - 219 ms 的目标若始终不出现，则回到“compile 期注册可见性影响融合”的验证方向。
4. 记录：`01-baseline/op006-R2/measure.json`（sha256 `cef30800…128e6`）。

## R1 执行结果（2026-11-24 17:45）：**未命中**（p50 240.1 ms）

### 前置发现：原计划“加回 G7”是 no-op

- G7 的 39 个内部名 **全部已在 `_FULL_CONFIG` 中**，而 include 列表本来就是
  “`_FULL_CONFIG` 全量 − GEMM 名”，所以“把 G7 加回 include 列表”不会改变任何注册
  → include-additive 二分在操作层面不可行（名字已在集合里，却仍未被注册，说明是
  `only_enable` 的匹配/注册行为差异，不是列表缺失）。
- 因此 R1 改用**等价有效方向**：native 反向排除（`enable(unused = GEMM + G7 bases)`），
  从 240 ms 的 native 基线往下压，若压到 ~219 说明 G7 含目标 op。

### R1 配置与结果

- 配置：private plugin 副本仅改 `thead.yaml` 的 `flagos_blacklist`；列表 = GEMM 8 名 +
  G7 的 39 个 base 名（含 `_to_copy`/`to_copy`、`addmm` 系、`zero`、`addcmul`、`mean`、`cat`…），
  共 59 个名字；无代码改动。
- 路径命中：oplist 18（native 基线 19），FlagTune 10 行；服务正常启动、384/384 成功。
- 稳态三轮 p50：**244.2 / 239.7 / 239.0 ms**；overall p50 **240.1 ms**、rps 174.6
  （第 2 轮有 0.55 s stall，第 3 轮 rps 208.5）。

| 指标 | native 基线（GEMM 排除） | R1（GEMM+G7 排除） | op-005 目标（219 ms） |
|---|---:|---:|---:|
| p50 | 240.4 ms | **240.1 ms** | 219.4 ms |
| rps（稳态轮） | ~203 | ~208 | ~234 |

**判定：未命中**（p50 与 native 基线持平，未进入 ≤230 ms 的命中区间）。

### 结论与 R2 调整

1. G7（含 `_to_copy`、`addmm` 残系、`zero` 等）不是 219 ms 的来源；
2. include-additive 方向改为 **native 反向排除二分**（这是当前唯一可操作且能覆盖
   不可映射 357 op 的方向）；
3. R2 起按“大组二分”：先排除 G1–G4（mapped 前半）与 G5–G8（mapped 后半），
   再对命中半区细分；若 8 组全部排除仍无收益，则二分那 158 个不可映射 base（357 op，
   含 `index`/`_foreach_*`/位运算等）。
4. 记录：本结果 `01-baseline/op006-R1/measure.json`（sha256 `5bf5281f…5dc96`）。

## Step 2A 分组清单（2026-11-24 17:35）：724 个算子的 base 名归类

数据来源：`/tmp/reg_unused.json`（1809，native `enable(unused=GEMM)`）与
`/tmp/reg_only.json`（1085，`only_enable(include=_FULL_CONFIG−GEMM)`）差集。
完整机读清单：`03-opt/op006-groups.json`（sha256 `3c1bcde8ee407465735966bd82eb16dbd66381d4b04ed65097f364b799ea0efd`）。

- 差集 **724** 个 ATen 算子，按 base 名（去 `aten::` 与 overload 后缀）归为 **462** 个 base；
- 其中 **304 个** base 能映射回 `flag_gems._FULL_CONFIG` 内部名（覆盖 **367** 个 ATen 算子）→
  可加入 include 列表做“加法二分”；
- 剩余 **158** 个 base（**357** 个 ATen 算子）在 `_FULL_CONFIG` 中没有对应内部名（`index`、`to_copy`、
  `_foreach_*`、位运算、量化/稀疏/卷积类），**无法通过 include 加回**，只能用原生
  `enable(unused=[名字])` 从 native 侧反向排除来二分（已验证 `to_copy`/`index` 这类名字能被 exclude 匹配）。

### 8 个加法二分分组（按 ATen 算子数均衡，约 38 内部名 / 46 ATen op 每组）

| 组 | 内部名数 | ATen op 数 | 成员（内部名） |
|---|---:|---:|---|
| G1 | 37 | 46 | _adaptive_avg_pool2d,_cast_Float,_conj_copy,_cudnn_rnn,_fw_primal_copy,_mixed_dtypes_linear,_scaled_grouped_mm,_softmax,_sparse_bsr_tensor_unsafe,_spdiags,_trilinear,_weight_int8pack_mm,alias_copy,all,bernoulli,ceil,convolution_backward_overrideable,cudnn_convolution_relu,exp,gcd,hypot,linalg_cond,linalg_lu_factor,linalg_matrix_norm,linalg_matrix_rank,linalg_tensorinv,logcumsumexp,mkldnn_reorder_conv2d_weight,native_dropout,prod,reflection_pad1d,segment_reduce,sort,special_gammaln,special_modified_bessel_i1,sspaddmm,upsample_bicubic2d_backward |
| G2 | 37 | 46 | _cast_Half,_conj_physical,_cudnn_rnn_backward,_grouped_mm,_neg_view_copy,_segment_reduce_backward,_softmax_backward_data,_sparse_csc_tensor_unsafe,_spsolve,_unsafe_index_put,_weight_norm_differentiable_backward,any,arccosh,binary_cross_entropy,cholesky_solve,convolution_overrideable,cudnn_grid_sampler,expm1,ger,i0,linalg_cross,linalg_lu_factor_ex,linalg_pinv,linalg_vecdot,logit,mm,native_group_norm_backward,put,reflection_pad2d,sgn,sparse_mask,special_i0,special_modified_bessel_k0,special_zeta,stft,sum,upsample_bilinear2d_backward |
| G3 | 38 | 46 | _batch_norm_impl_index,_cast_Long,_convert_indices_from_coo_to_csr,_efficient_attention_backward,_histogramdd_from_bin_cts,_nested_compute_contiguous_strides_offsets,_scaled_mm,_shape_as_tensor,_sparse_csr_tensor_unsafe,_sparse_sum,_standard_gamma,_upsample_lanczos2d_aa_backward,_upsample_nearest_exact1d_backward,_weight_norm_interface,arcsinh,binomial,clamp,cosh,cudnn_grid_sampler_backward,eye,hardshrink,igammac,kaiser_window,linalg_det,linalg_matrix_exp,linalg_vector_norm,lu_solve,msort,native_layer_norm_backward,quantize_per_channel,replication_pad1d,sign,sparse_sampled_addmm,special_i0e,special_modified_bessel_k1,std_mean,t_copy,upsample_nearest1d_backward |
| G4 | 38 | 46 | _cast_Short,_convert_indices_from_csr_to_coo,_ctc_loss,_efficientzerotensor,_histogramdd_from_bin_tensors,_native_batch_norm_legit,_nested_tensor_storage_offsets,_sobol_engine_draw,_sparse_coo_tensor_with_dims,_sparse_log_softmax_backward_data,_standard_gamma_grad,_upsample_nearest_exact2d,_weight_norm_interface_backward,arange,arctanh,blackman_window,clamp_,cross,cumsum,fake_quantize_per_channel_affine_cachemask,hardshrink_backward,index_reduce,linalg_eigvals,linalg_matrix_power,log10,lu_unpack,median,multi_margin_loss,new_zeros,quantize_per_tensor,replication_pad2d,signbit,special_airy_ai,special_i1,special_psi,squeeze_,take,upsample_nearest2d_backward |
| G5 | 38 | 46 | _choose_qparams_per_tensor,_copy_from_and_resize,_cudnn_rnn_flatten_weight,_empty_affine_quantized,_indices_copy,_scaled_dot_product_cudnn_attention_backward,_sparse_addmm,_sparse_coo_tensor_with_dims_and_tensors,_sparse_csr_prod,_sparse_mask_projection,_thnn_fused_gru_cell,_upsample_nearest_exact3d_backward,adaptive_avg_pool3d,as_strided_copy,atleast_1d,bmm,col_indices_copy,cudnn_affine_grid_generator,deg2rad,fake_quantize_per_tensor_affine_cachemask,hardsigmoid,indices_copy,linalg_eigvalsh,linalg_multi_dot,log1p,matrix_power,multi_margin_loss_backward,nanmedian,nonzero_static,quantized_batch_norm,replication_pad2d_backward,slow_conv_dilated2d,special_chebyshev_polynomial_t,special_i1e,special_round,take_along_dim,upsample_nearest3d_backward,var |
| G6 | 39 | 46 | _adaptive_avg_pool3d,_cast_Byte,_chunk_cat,_ctc_loss_backward,_flash_attention_backward,_log_softmax,_logcumsumexp,_scaled_dot_product_efficient_attention_backward,_sparse_broadcast_to,_sparse_csr_sum,_sparse_log_softmax,_sparse_softmax_backward_data,_thnn_fused_gru_cell_backward,_values_copy,addcdiv,asinh,atleast_3d,cartesian_prod,column_stack,cudnn_affine_grid_generator_backward,diagflat,floor,hardswish,isneginf,linalg_ldl_factor,linalg_polar,log_sigmoid_backward,max,nanmean,nanquantile,orgqr,quantized_max_pool1d,round,slow_conv_dilated3d,special_chebyshev_polynomial_w,special_log1p,special_scaled_modified_bessel_k0,tensordot,values_copy |
| G7 | 39 | 46 | _addmm_activation,_cast_Char,_coalesce,_cudnn_attention_backward,_fused_adamw_,_log_softmax_backward_data,_make_dual_copy,_scaled_dot_product_flash_attention_backward,_sparse_broadcast_to_copy,_sparse_softmax,_sparse_sparse_matmul,_to_copy,_version,addcmul,addmm,atan2,cat,chain_matmul,conv_tbc,cudnn_batch_norm,dstack,fmax,hardtanh,leaky_relu,linalg_ldl_factor_ex,linalg_qr,logaddexp,mean,nansum,pixel_unshuffle,quantized_max_pool2d,row_indices_copy,set_,smooth_l1_loss,special_erfinv,special_logit,special_scaled_modified_bessel_k1,triangular_solve,zero |
| G8 | 38 | 45 | _aminmax,_cast_Double,_compute_linear_combination,_cudnn_attention_forward,_fused_sgd_,_make_per_tensor_quantized_tensor,_nnpack_spatial_convolution,_scaled_dot_product_fused_attention_overrideable_backward,_sparse_bsc_tensor_unsafe,_sparse_sum_backward,_to_sparse_semi_structured,_upsample_lanczos2d_aa,_weight_int4pack_mm,addmv,baddbmm,ccol_indices_copy,convolution_backward,cudnn_convolution_add_relu,elu_backward,floor_divide,fmin,hamming_window,huber_loss,lift,linalg_lu,linalg_solve_triangular,logaddexp2,min,native_batch_norm_backward,polygamma,quantized_max_pool3d,row_stack,softshrink,special_gammaincc,special_laguerre_polynomial_l,special_modified_bessel_i0,square,tril |

### 关键观察（决定二分顺序）

1. **G7 优先级最高**：包含 `_to_copy`、`addmm`（原生侧残留的 `addmm.dtype/.out` overload）、`zero`、
   `_addmm_activation`、`_make_dual_copy` 等与模型可能相关的算子；其中 `_to_copy` 已单独验证
   （原生排除不产生收益），但 `addmm` 残留 overload 未单独验证。
2. **G3/G5/G6 的 copy 家族**（`t_copy`、`as_strided_copy`、`indices_copy`、`values_copy`、
   `_indices_copy`）与 dtype/拷贝路径相关，第二优先。
3. 其余大量为 conv/rnn/sparse/quantized/特殊函数，本模型不太可能直接使用，放在二分后段。
4. **不可映射的 158 个 base（357 op）** 包括 `index`、`to_copy`、`_foreach_*`、位运算等：
   include 模式天然不含它们，无法“加回”；若二分到 mapped 组全部加回仍不复现 219 ms，
   则必须改用 **native 反向排除** 这 357 个 op 来定位。

### 下一轮二分排程（每次服务测量约 3 min，预算 ~30 min）

| 轮次 | 配置（在 include 1085 基础上加回） | 判定 |
|---|---|---|
| R1 | G7 | 若 p50→~240，目标在 G7，进入 R1a/R1b 二分 |
| R2 | G7 + G3 | 若仍 219，目标在 G3（或后续组） |
| R3 | 前半（G1–G4） | 判断目标是否落在大组前半 |
| R4 | 后半（G5–G8） | 同上 |
| R5–R9 | 大组内二分（每组 4 轮） | 锁定 1–2 个内部名 |
| R10 | 原生 `enable(unused=[GEMM + 锁定名])` 验证 | 能复现→改纯原生 blacklist，无需补丁 |

每组测量统一判据：**清 compile cache 不强制**（避免长预热），但固定 warmup 512、取第 2–3 轮稳态；
p50 从 219 升到 ≥235 视为“命中组”。若 R1–R4 全部加回（G1–G8 全加回）仍为 219，则执行
“不可映射 357 op 的 native 反向二分”。

## Step 2 尝试（2026-11-24 17:20–17:30）：二分前提被证伪，改为“include 集合加法二分”

按要求先跑“原生 `enable(unused=[内部名])` 逐轮二分那 724 个算子”，但核对后结论是：
**该二分轴不可行**，原因如下（均为实测）：

1. 模型实际用到的 46 个 cpu_op 在两个注册路径下逐个查 `dispatch_dump`：
   - 只有 `aten::_to_copy` 与 `aten::index.Tensor` 两处注册状态不同（native=1 / include 模式=0）；
   - 其余 44 个（as_strided/view/expand/slice/broadcast_to/empty/zero_/copy_/to/arange/zeros/
     fill_/linear/addmm/sigmoid/tanh/sub/unbind/max/sum/equal…）**完全相同**。
2. 原生排除这两个 op（`thead.yaml flagos_blacklist=[index,to_copy]`，内部名匹配正确）实测
   238.1 ms / rps 206.6 —— 无法复现 219 ms。
3. 单算子 kernel 变体探针（同一进程分别用两种注册方式，跑 zero_/copy_/expand/sigmoid/tanh/sub/
   index_select/to）：除 `to` 的实现不同（include 模式落到 vendor `vectorized_elementwise_kernel`，
   对应 `_to_copy` 未注册）外，其余 kernel 名与耗时一致 —— 排除“同名不同实现”的大范围差异。
4. 冷/热 compile cache 对照实验受重编译与稳态等待干扰，未得到干净结论（清 cache 后需要更长
   预热才能进稳态），本项留待下一轮用更长 warmup 重测。

因此：**在 1809 个算子的 native 集合上二分“再加哪些排除”无法解释 219 vs 240**——因为模型用到的
算子注册状态已一致。真正能解释 219 ms 的机制只能来自 include 模式**少注册**的那 724 个算子之一
（间接影响编译/融合/隐式 op），而不是“多排除 GEMM”。

### 修正后的二分方案（下一轮直接执行）

以 **include 集合加法二分** 为轴（保持能产出 219 ms 的 only_enable 机制）：

1. 在 collector 进程里分别拿到两份注册清单：`enable(unused=GEMM)` → 1809（已存
   `/tmp/reg_unused.json`）、`only_enable(include=_FULL_CONFIG−GEMM)` → 1085（已存
   `/tmp/reg_only.json`）；差集 724 个 ATen 名。
2. 将差集按“base 名”（去掉 `aten::` 与 overload 后缀）归类，得到约 300 个候选 base 名；
   把 base 名映射回 FlagGems 内部名（规则：base 与 `_FULL_CONFIG` 名相同或去掉前缀 `_`）。
3. 在 include 列表基础上**成组加回**（先加 1/2，再加 1/4…），每组跑一次服务（约 3 min/轮）：
   - 若加回某组后 p50 从 219 升到 ~240，则目标 op 在该组，继续二分；
   - log2(300) ≈ 8–9 轮，预算约 30 min。
4. 锁定 1–2 个 op 后，用**原生** `enable(unused=[内部名])` 验证能否单独复现收益；能复现则
   最终候选改为纯原生 blacklist（无需私有补丁）。
5. 若加回全部 724 后仍为 219（即与集合无关），则转向“compile 期间 FlagGems 注册可见性改变了
   inductor 融合选择”的验证：同一请求下对比两种注册方式的编译产物（`TORCH_LOGS=output_code` /
   aot graph），并在清除 compile cache + 足够 warmup 的条件下复测。

### 当前候选状态

- op-005（only_enable 路径）**保持 pending-review**；本轮未产生新的可提交候选。
- 原生 blacklist 关 GEMM/index/to_copy 均无可复现收益，暂不作为候选。

## Step 0 执行结果（2026-11-24，三配置 trace 对比）

采集：同一协议（profiler 版服务，warmup 512 → `/start_profile` → 32 请求 / C32 → `/stop_profile`，
record_shapes、gzip）。三配置：A=FlagGems 全开；B=op-005 窄方案（ATen 排除 8 个 GEMM 算子）；
C=op-002 全关（`USE_FLAGGEMS=0`）。路径命中：A FlagTune mm 10 行 / oplist 18；B 0 行 / oplist 11；
C 0 行。

**窗口总量（4 个 step，32 请求；profiler 放大 CPU，但同一口径可横向比较）**：

| 配置 | Self CPU | Self CUDA | 说明 |
|---|---:|---:|---|
| A baseline | 1187.2 ms | 153.7 ms | GEMM 仍在 FlagGems，含一次 `aten::index` autotune 238 ms |
| B narrow | 182.2 ms | 123.0 ms | GEMM 走 vendor |
| C full-off | 160.3 ms | 122.7 ms | 全部 ATen 回 vendor |

**B − C 差值（4 step 窗口）≈ CPU +21.9 ms、CUDA +0.35 ms** → 剩余差距几乎全在 CPU 侧，
GPU kernel 已基本一致（B 的 vendor GEMM 23.8 ms/step vs C 20.1+3.25+0.38=23.8 ms/step，
A 的 `mm_kernel_ppu` 24.67 ms/step；差异主要在 CPU dispatch 与算子实现）。

**按 cpu_op 的 B−C 每 step 差值（正 = 窄方案多花；profiler 口径，含归因噪声）**：

| op | Δ ms/step | 判读 |
|---|---:|---|
| `vllm::unified_attention_with_output` | +5.93 | **疑似噪声/间接**：两配置同走 vendor attention，不应有 6 ms 差；Step 2 用排除实验证伪 |
| `flash_attn_3::fwd` | +2.33 | 同上，疑似窗口噪声 |
| **`aten::expand`** | **+3.39** | 真实候选（FlagGems expand，B 仍启用） |
| **`aten::zero_`** | **+1.97** | 真实候选 |
| `aten::copy_` / `to` / `_to_copy` | +0.77 / +0.71 / +0.70 | 拷贝/dtype 族候选（合计 ≈2.2） |
| `aten::addmm` | +0.54 | 残余（B 3.97 vs C 3.43），说明大部分 addmm 已拒绝但仍有少量路径 |
| **`aten::index`** | **+0.47** | 单次仍贵；A 窗口曾出现 238 ms 的 autotune 峰值 → stall 风险仍在 |
| `aten::sigmoid` / `tanh` / `arange` / `unbind` | +0.42 / +0.16 / ~0 / ~0 | 尾部队列 |
| `aten::view` / `slice` / `empty` | +0.05 / +0.05 / +0.06 | 框架内部，不作为候选 |

CUDA 侧 B−C 差值 <0.1 ms/step（仅 vendor GEMM tile 选择与 `zeros_kernel` 的微小差异）→
**这轮要追的是 CPU dispatch/小算子实现，不是 GPU kernel**。

### Step 0/1 结论

1. 剩余 8.5 ms 的量级与 **B−C 的 CPU 差值（21.9 ms / 4 step ≈ 5.5 ms/step）** 同阶，
   GPU 侧已无空间；与“CPU 侧 dispatch / 小算子”假设一致。
2. 候选按证据强度重排（Step 2 顺序随之调整）：
   1) `expand`（Δ 最大且确定在 B 中仍为 FlagGems）
   2) `zero_`
   3) `copy_,to,_to_copy` 族
   4) `index`（同时观察 autotune stall）
   5) `sigmoid,tanh,sub,arange,unbind` 尾部队列
   6) attention/flash 的 Δ 先不作为候选（与配置无关，需先证伪）
3. 归因噪声说明：单 op Δ 相加大于总量（17.3 vs 21.9 的窗口级差值），因 CPU op 跨 step 归属与 profiler
   放大；Step 2 的判定仍只用 no-profiler 端到端 p50/rps，不按 `cpu_op` Δ 下结论。

### Step 2 调整后的轮次（单变量，每轮 4–6 min）

| 轮次 | 在 op-005 列表上追加排除 | 假设 |
|---|---|---|
| A | `expand` | 最大单项 CPU dispatch 收益 |
| B | A + `zero_` | 初始化类 |
| C | B + `copy_,to,_to_copy` | dtype/拷贝族 |
| D | C + `index` | embedding 查表 + autotune stall |
| E | D + `sigmoid,tanh,sub,arange,unbind` | 尾部收尾 |
| F | 保留列表不变，验证 autotune/stall（关闭 FlagTune cost model 或预热调优 DB） | p99/长尾主导假设 |

判定不变：p50 改善 ≥2 ms/轮才保留；p99 劣化 >3 ms 的项不计入；每轮核对 FlagTune 行数与 oplist 行数；
最终组合跑数值+排序与默认关闭回归。

## 2. 现有证据能指向什么（来自 baseline steady trace，FlagGems 全开）

注意：GPU 侧小 kernel 合计 <0.2 ms/step（`prepare_varlen` 0.196 ms、`zeros_kernel` 0.110 ms、
`linear_gemv` 0.085+0.033 ms、`_apply_write` 0.028 ms），**GPU kernel 时间不足以解释 8.5 ms**。
因此第一优先级是 **CPU 侧 dispatch / 每个 op 的 Python 开销**，第二是 autotune/编译 stall。

同一 trace 的 `cpu_op` self 时间（4 个 step、32 请求窗口；含 profiler 放大，仅用于排序）：

| cpu_op | self 总 ms | 次数 | 均值 µs/次 | 备注 |
|---|---:|---:|---:|---|
| `aten::addmm` | 80.6 | 384 | 209.8 | op-005 已排除 |
| `vllm::unified_attention_with_output` | 34.5 | 96 | 359.2 | Plugin vendor attention，不在本实验范围 |
| `aten::expand` | 25.0 | 672 | 37.3 | **候选 1**（FlagGems expand） |
| `flash_attn_3::fwd` | 15.5 | 96 | 161.2 | vendor，不在范围 |
| `aten::index` | 13.4 | 4 | **3352.1** | **候选 2（单次最贵）**：embedding 查表 |
| `aten::broadcast_to` | 13.1 | 384 | 34.1 | **候选 3** |
| `aten::zero_` | 10.8 | 128 | 84.1 | **候选 4** |
| `aten::to / copy_ / _to_copy` | 2.9+2.9+2.8 | 76+108+56 | 38/26/50 | 候选 5（同族合并） |
| `aten::sigmoid` | 1.77 | 4 | 441.4 | 候选 6（打分头） |
| `aten::fill_` | 1.33 | 20 | 66.5 | 候选 7 |
| `aten::sub / tanh / arange / unbind` | 0.87/0.69/0.40/0.37 | 4/4/4/8 | — | 候选 8（低优先） |
| `aten::empty / slice / as_strided / view` | 2.4/1.3/0.7/0.4 | 348/588/1328/688 | 单次很便宜 | 不作为候选（框架内部） |

对应假设：

## op-006 收口（2026-11-25 定稿）

- **状态：completed**。本实验的目标（追 op-005 与 op-002 之间剩余 ~8.5–13 ms）已给出确定结论：
  **无法通过“再排除某些 ATen 算子”实现**。
- 关键证据链：R1/R2（大列表与方法学问题）→ R3/R4/R6（mapped 单组与叠加均无收益）→
  R7a（unmapped 357 op 分批无收益）→ R5a/R5b（同口径复核：op-005 稳定 217.6 vs native 235.7；
  B2 230.4 为纯原生上限）→ R7b（编译产物 178→28 kernel）→ R7c（缓存移植不迁移收益）→
  R7d（最终稳态：include 路径 214.8 / native 247.1，且 native 有 3.4 s stall）。
- 最终结论：op-005 的收益来自 **FlagGems ATen include 白名单路径（注册 1085 个算子）** 及其对
  运行时派发与编译图构成的影响，不是单一/少数算子快慢；**纯原生 blacklist 上限 ~230 ms**。
- 对候选的影响：op-005 定稿为最终候选（语义已更正）；op-002（`USE_FLAGGEMS=0`，209.8 ms）
  保留为 superseded 回退；不再建议在算子排除方向继续投入。
