# MLA 案例驱动优化地图

本文件把实际案例转化为可执行决策。先匹配 live dispatch、stage 和每 rank shape，再使用对应条目；未匹配的维度视为未知。完整性能数字和 patch 见 [case-index.md](case-index.md)。

## 已验证的限域路径

### Sparse Prefill：SQ grid 已充足时不要默认增加 Split-K

- 证据等级：`reproduced`，限 Hy4-preview/PPU/BF16/TP16/H4/DQK576/
  DV512/topk2048/SQ2048。
- 触发信号：目标 sparse MLA 已沿 SQ 产生大量 program，继续优化时考虑额外
  sequence split。
- 第一检查：先计算当前单 kernel grid 与设备并行规模，并确认精确 head tile 和
  K tile 已经单变量扫描；不要只因 H4 较小就推断整体 low-grid。
- 首个实验：从 2-way split 开始，计入 stage1、merge、partial output/LSE
  workspace 分配和同步，比较完整调用而不是只比较 stage1 kernel。
- 停止条件：2-way 完整调用不快于原路径，或 workspace/merge 已形成明显固定成本；
  此时不继续增加 split 数。
- 已知反例：Hy4-preview 的最佳 SQ2048 Split-K 原型只有原路径的 0.901x，且使用
  约 32.125 MiB workspace；4-way 更差。保留的仍是非 Split-K 的精确
  `BK32/BH4/4 warps/1 stage` 路径。
- 来源：[Hy4-preview/PPU case card](case-index.md#case20260914-hy4-preview-ppu-e2e)。


### Sparse Prefill：精确 HQ4 特化也要先与当前 native 比完整调用

- 匹配键：PPU/BF16、SQ2048/HQ4/DQK576/DV512/topk2048、FP32 sink/int32 length，native versus FGV THead公开HQ4路径，不能混同历史generic基线。
- 信号/首查：native稀疏MLA为关联Prefill/Mixed热点时，从实际模型config、absorbedQ/KV和outer custom-op签名区分indices与output buffer，再证明公开library实际helper命中；不因支持shape就先切全backend。
- 首个实验：包含分配/group分类在内完整公开调用，分别覆盖selected打散、full-prefix/mixed indices，保留sink/topk_length/invalid语义；对称预冻warm与全部measure，数值/输入不改/freshgraph先行。
- 停止条件：未达预冻净收益则不集成、不反复扫描同label。Hy4 op008 exactHQ4路径虽数值/graph通过，K16K/32K selected仍慢8.8–9.5%，mixed也无一致优势；保持native。不能以旧generic比较或活动累计占比预测当前E2E收益。
- 证据等级reproduced仅限该完整调用微基准；模型E2E未运行此候选，索引分布迁移未证。来源：[HY4-testing op008卡](case-index.md#case20261027-hy4-ppu03-e2e)。

### Sparse Prefill：辅助索引转换局部提速但端到端无收益

- 证据等级：`reproduced`，限 GLM5.3-Flash/PPU/BF16/TP16/H4/DQK512/
  DV512/topk2048、token 4096/12401/16384。
- 触发信号：主 sparse MLA 前存在可独立识别的 logical-to-physical index
  转换 kernel，且 trace 累计时间看似可观。
- 第一检查：把辅助 kernel 的累计时间换算为完整请求关键路径中的绝对上限；
  同时确认它是否与主 kernel、通信或其他 rank 等待重叠。
- 首个实验：保持主 sparse MLA、top-k 语义、layout 和服务配置不变，只调整
  转换 tile；先做 exact output/valid-count、代表 shape、eager/graph，再做
  无 profiler baseline/candidate/revert。
- 停止条件：即使微基准超过 3x，只要冻结服务场景的主指标不改善，就回退并
  停止继续优化外围分配/tile，不以 profiler 累计时间宣称收益。
- 已知反例：GLM5.3 案例中 `BLOCK_N 128→1024` 在三个 shape 达到
  3.547x–4.542x，但两场景输出吞吐为 -0.041%/-0.005%。
- 来源：[GLM5.3/PPU case card](case-index.md#case20260911-glm53-flash-ppu-e2e)。

### Sparse Prefill：PPU H4/DQK512 先保留 thead vendor，不切通用 Triton

- 证据等级：`reproduced`，限 GLM5.3-Flash/PPU/BF16/TP16/H4/DQK512/
  DV512/topk2048/SQ16384/SKV65536。
- 触发信号：thead vendor Sparse MLA 是 Prefill/Mixed 热点，考虑用已有通用
  Triton 实现替换；FlagGems-vllm TLE 路径当前明确禁用于 thead。
- 第一检查：确认运行时真正命中 `TheadMLASparseImpl -> flash_mla` 预编译实现，
  并查看替代实现最小 BH。当前通用 Triton 最小 BH16，对 per-rank H4 仍有 4 倍
  head padding，不能仅因“源码可调”就假设更快。
- 首个实验：保持 BF16、indices、sink、topk_length、DQK/DV 和完整调用不变，
  在主 Mixed bucket 上交错测量 vendor 与通用实现；先过 1.05x 算子门槛，再考虑
  dispatch、graph 和服务 A/B/R。
- 停止条件：现有通用实现不快 1.05x 时立即停止 replacement；不要通过切换到
  非 thead TLE 或复用其他平台 BH/BK 绕开能力守卫。
- 已知反例：SQ16384/H4 的 vendor 与通用 Triton 中位分别为 43.005/51.943 ms，
  通用实现只有 0.828x；数值一致但性能失败，未修改源码。
- 来源：[GLM5.3/PPU case card](case-index.md#case20260911-glm53-flash-ppu-e2e)。

### Sparse Prefill：vendor已有 `out=` 不代表输出分配值得工程化

- 证据等级：`reproduced`，限GLM5.3-Flash/PPU/BF16/TP16/H4/DQK512/DV512/topk2048、SQ4096–16384。
- 触发信号：预编译vendor主kernel是热点，Python API支持预分配输出，但框架未传 `out=`。
- 首个实验：保持vendor符号、输入、indices和topk_length完全不变，baseline由vendor分配，candidate复用计时外预分配buffer；完整调用3seed交错计时，并验证BF16 output、辅助值及graph动态replay。
- 停止条件：完整调用低于1.05×或最低seed低于1.03×时，不增加长期workspace、不进入服务测试。不要用“少一次分配”推导端到端收益。
- 已知反例：GLM5.3三个shape中位仅1.000032×–1.000507×，最低seed为0.999978×；新增workspace约需128 MiB，未修改源码。
- 来源：[GLM5.3/PPU case card](case-index.md#case20260911-glm53-flash-ppu-e2e)。

### Sparse Prefill OOM：先区分kernel tile padding与HBM物化

- 匹配键：GLM5.3公共PR454路径、FGV普通Sparse MLA、PPU TP16/BF16、有效H4→适配H64、SQ20172；不与此前vendor路径性能结论混用。
- 信号：小batch最小回归/FULL Decode graph通过，大Prefill在输出分配OOM；最大MBT的启动profile却通过。
- 第一检查：从实际per-rank形状算`SQ×H_padded×DV×dtype_bytes`，同时核算padded Query、输出和切片backing；沿dummy/profile是否创建metadata检查真实backend是否被跳过。源码存在`profile_run(max_tokens)`不等于adapter临时内存已覆盖。
- 首个候选：在现有库的普通kernel支持实际小H后移除Plugin存储padding；workspace/真实attention profile作为关联但独立变量验证，不靠降MBT/并发或盲设allocator参数宣称修复。
- 通过证据：实际H4分配/命中、原shape及边界数值、FULL capture/两次动态replay、原最小回归和C64正式原契约。停止条件：需恢复旧模型路径、值/缓存语义变化未验、或只有meta通过无整模证据。
- 当前证据仅为原生OOM观察与源码/CPU-meta分配机制，未修复，完整峰值和碎片归因仍未知；见[GLM公共路径证据卡](case-index.md#公共路径新身份hbm-head-padding与profile盲区点50)。

### Sparse Prefill OOM：映射/稳定压缩的整数中间量

- 匹配键：公共PR454/H4路径、PPU TP16 BF16/FULL，实际Prefill `M32768/K2176`，逻辑索引/页表整数、最终int32；不能沿用另一旧索引kernel的低E2E占比结论。
- 信号：H4 attention存储修复后，仍在物理索引转换remainder/cumsum/scatter等分配OOM。先记录实际M/K/dtype/strides与完整活跃中间量；单张量申请大小不唯一确定shape。
- 机制/首个实验：保持主attention与页表/缓存语义、MBT不变，只融合映射+无效项过滤+稳定压缩，以int64地址计算直接输出int32前缀/-1尾部。先同输入逐位/峰值对照，覆盖缺页中间空洞、重复、非连续、大地址、empty和动态graph两次回放，再原C1/C8/长边界/C64。
- 通过/停止：须实际所有rank命中、原失败范围成功且峰值下降；只做按原位映射/有效计数而不稳定压缩的既有op不能替代。数值、地址、graph、并发或身份失败立即停止；最小回归不代替正式gate，微基准不代替稳态A/B/R。
- 证据`reproduced`仅转换与短C64：点52实际16worker命中、64/64通过，微基准约3.88GiB→260.22MiB；随后原脚本默认flagos、完全无临时hook的同范围也通过，原生单次198题/C64为173/198≥86%。正式期间调参DB SHA漂移原先阻止绑定；点53在用户授权后以显式同实例缓存更新回执保留原记录/DB指纹并通过原生check，不重跑或改写分数。完整模型总峰值/碎片与稳态性能仍未验，P1K三阶段基线采集中，缓存绑定不豁免性能可比性。来源：[GLM点52卡](case-index.md#公共路径接续物理索引稳定压缩的内存正确性点52)。

### Dense Decode：head tile 明显大于每 rank 有效 head 数

- 证据等级：`reproduced`，限 xing4/PPU/BF16/H8/DQK576/DV512/SQ1/page16/64。
- 触发信号：目标 dense decode kernel 占比高，且 `padding_ratio = ceil(H_rank/BLOCK_H)×BLOCK_H/H_rank` 明显大于 1。
- 第一检查：不要只看模型全局 head 数；从实际 q shape、TP 切分和 dispatch 日志获得 `H_rank`，同时确认 kernel 的 `BLOCK_H`、grid 和 fallback。
- 首个实验：优先比较已有兼容的小 head tile；只有没有兼容路径时才新增特化。保持算法、KV layout、其他 tile/warp/stage 和服务配置不变，并用精确 shape guard 接入。
- 必须证据：目标实现命中；reference 数值；边界/非对齐 shape；fallback；eager；graph capture 与至少两次 replay；无 profiler 的同条件 baseline/candidate/revert。
- 停止条件：实际未命中、padding ratio 接近 1、小 tile 增加其他维度浪费、数值或 graph 失败、局部收益未兑现到服务阶段。
- 已知反例：共享内存下降不代表 occupancy 必然提高；xing4 案例中 registers 和估计 occupancy 未变。不能用 microbenchmark 加速倍数预测端到端加速。
- 来源：[xing4/PPU case card](case-index.md#case20260904-xing4-ppu-isolated-e2e)。

### Indexer 融合内 tiling：命中证明后仍检查完整 Mixed 成本

- 匹配键：Hy4/PPU TP16，R128/H32/E128、BF16、K8K..32K，现有融合QK的两query复用；不是跨算子融合或算法替换。
- 第一检查：确认实际guard命中分布、绝对可移除成本及父场景阶段权重；公开数值、all16模型调用和graph通过仍不确定端到端净收益。
- 反例：op011固定offset kernel约13%缩时，但完整P16 B/C/R早期checkpoint仅+0.60868%<5%，不保留，P32未知。应重新排序更大的可移除成本，不能继续仅扫tile或把短trace设备并集当全局墙时比例。
- 首个验证/停止：最小正确性后尽早同配置无profiler完整Mixed B/C/R；低于原门槛时不放宽门槛、不叠加孤立收益。来源：[Hy4案例补充](case-index.md#op011-补充indexer-两-query-复用仍须完整-mixed-证伪)。

## 开放假设

### Sparse Prefill：HKV 很小且 Q-head tile 导致重复读取 KV

- 证据等级：`observation`，来自未在本项目复测的 DeepSeek 历史案例。
- 触发信号：Sparse Prefill 中 HKV=1 或很小，Q head 较多；profile 或访存分析显示同一 KV 被多个过小的 Q-head tile 重复读取。
- 第一检查：确认实际 Prefill 实现、每 rank Hq/Hkv、BH/BK、KV dtype/dequant 位置、shared-memory 上限和读取次数；不要从模型配置推断运行 tile。
- 首个实验：只增大一个 Q-head tile 或调整一组 BH/BK，在不改变算法和 layout 的前提下比较完整 Sparse MLA 调用；扫描上限由目标设备 shared memory 和编译约束决定。
- 必须证据：目标实现命中；KV 读取/调用时间下降；数值、边界 shape、fallback、eager/graph 通过；服务 Prefill/TTFT 有净收益。
- 停止条件：更大 tile 触发 shared-memory/register 压力、合法性约束、重复 dequant 或服务收益消失。
- 来源：[DeepSeek 导入 case card](case-index.md#case20260903-imported-deepseek-v4-flash-w8a8)。原案例的 `BH32/BK16` 只是历史观测点。

### Sparse Decode：单 split grid 小于设备并行能力

- 证据等级：`observation`，来自未在本项目复测的 DeepSeek 历史案例。
- 触发信号：Decode Sparse MLA 的有效 batch/head grid 明显小于 SM/核心并行能力，head tile padding 已不是首要问题。
- 第一检查：记录实际 grid、SM 数、上下文长度桶、top-k、partial output/LSE workspace、merge kernel 和 graph 地址稳定性。
- 首个实验：固定 workload 与其他 tile，从最小可行 split 开始一次只增加 split 数；测量 `主 kernel + merge + workspace/copy` 的完整调用，并同步查看服务 TPOT/吞吐。
- 停止条件：merge、workspace、同步或 graph 成本吞噬收益；短/中上下文回归；局部 kernel 更快但服务阶段变慢。
- 来源：[DeepSeek 导入 case card](case-index.md#case20260903-imported-deepseek-v4-flash-w8a8)。原案例中 S=8 microbenchmark 优于 S=4、但服务更慢，是 split 非单调的反例。

### Mixed Prefill：TP 后每 rank query head 过少

- 证据等级：`observation`，来自未在本项目复测的 GLM 历史案例。
- 触发信号：Mixed Prefill 的 Sparse MLA 在 TP 后每 rank head/grid 很小；无通信的小 tile 或已有 backend 仍不能提供足够并行度。
- 第一检查：量化每 rank H、M bucket、节点内拓扑带宽、两次布局变换/all-to-all 成本、层数复用和 graph 支持；先确认通信不会跨越低带宽边界。
- 首个实验：固定一个 M bucket，仅比较原路径与 `pack heads → Sparse MLA → restore` 的完整调用；从多个 M 点寻找实测交点，而不是沿用历史阈值。
- 必须证据：rank 数据映射和输出严格等价；collective 与目标 kernel 均真实命中；无死锁；eager/graph、服务 Mixed Prefill 和端到端指标通过。
- 停止条件：通信/同步大于计算收益、只有均匀模拟输入获益、跨节点流量出现、graph 不稳定或非目标 M 回归。
- 来源：[GLM 导入 case card](case-index.md#case20260903-imported-glm-5-2-w8a8)。H4→H32、8 rank 和 M≥512 只用于建立候选，不是复用配置。

### Dense Decode：长上下文下 sequence 维并行不足

- 证据等级：`observation`，尚无独立单变量实现结果。
- 触发信号：head padding 已合理，但长上下文下 kernel 仍占关键路径；grid 主要沿 batch/head，sequence 没有充分 split。
- 第一检查：按 context bucket 比较 kernel 时间，检查 split 数、SM 覆盖、partial output/LSE workspace 和 merge 开销；排除服务调度、KV 抢占和不同生成阶段造成的假象。
- 首个实验：先比较已有 split-KV/online-softmax backend；没有兼容实现时，再以固定 layout 的最小 split 数做原型。
- 停止条件：短/中上下文新增 merge 成本吞噬收益，workspace/graph 地址不稳定，或实际瓶颈已转移。
- 来源：[xing4 初始 MLA 观测](../../../../../docs/cases/20260904-xing4-ppu-isolated-e2e/mla-observation.md)。该案例最终验证的是 head tile，不是 sequence split。

## 每次 MLA 改动后的重新排序

1. 重新采集相同 workload 的短 profile，确认 MLA 占比和 kernel symbol 已变化。
2. 将新的累计时间映射回端到端关键路径，不能沿用改动前热点排序。
3. 若 MLA 已不再是首要可兑现瓶颈，停止继续细调并回到跨算子候选排名。
4. 把新发现的反例、适用边界和下一首个实验写回 case card；只有跨案例机制改变时才更新稳定 MLA README。
