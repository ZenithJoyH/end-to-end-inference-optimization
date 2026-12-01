# MLA 实际案例证据索引

本文件只保存便于匹配和追溯的证据卡。案例目录保存摘要，环境、命令、patch、结果和回退追溯到其链接的模型/平台事实主记录；原始大产物按记录的外部位置查阅。不同案例的性能百分比不能脱离 workload 直接比较。

## 快速索引

| Case | 状态 | 匹配键 | 主要知识差量 | 证据等级 |
|---|---|---|---|---|
| [20261027-hy4-ppu03-e2e](../../../../../docs/cases/20261027-hy4-ppu03-e2e/README.md) | op008 existingFGV HQ4 replacement rejected；native kept | sparse prefill；SQ2048/H4/DQK576/DV512/topk2048；BF16/F32sink；PPU TP16 | exactshape guard与数值/graph通过不保证快于native；完整调用与indices分布先于backend工程 | `reproduced`（仅算子微基准） |
| [20260914-hy4-preview-ppu-e2e](../../../../../docs/cases/20260914-hy4-preview-ppu-e2e/README.md) | SQ2048 精确 tile kept；后续 tile/Split-K rejected；Indexer row-range candidate 待端到端复测 | sparse MLA；SQ2048/H4；DQK576/DV512；topk2048；BF16；PPU；TP16；blocked prefill Indexer | 单 kernel grid 已充足时 Split-K 的 merge/workspace 会反噬；Indexer 可直接用 row-range TopK 去掉 dense causal mask | `reproduced`（MLA），Indexer 仅 `microbenchmark` |
| [20260911-glm53-flash-ppu-e2e](../../../../../docs/cases/20260911-glm53-flash-ppu-e2e/README.md) | sparse-index candidate rejected；原 native MLA kept | sparse prefill；H4；DQK512/DV512；topk2048；BF16；PPU；TP16 | 辅助索引 kernel 的 3.55x–4.54x 不足以预测端到端收益；必须测完整服务关键路径 | `reproduced`，限当前模型/平台/shape |
| [20260904-xing4-ppu-isolated-e2e](../../../../../docs/cases/20260904-xing4-ppu-isolated-e2e/README.md) | kept；正式模型精度暂缓 | dense decode；per-rank H8；DQK576/DV512；BF16；page16/64；PPU；graph | tile 判断必须使用 TP 后每 rank 有效 head 数；先检查 head padding ratio | `reproduced`，限当前模型/平台/shape |
| [20260903-imported-deepseek-v4-flash-w8a8](../../../../../docs/cases/20260903-imported-deepseek-v4-flash-w8a8/README.md) | 原案例 kept；本项目未复测 | sparse prefill HKV1；sparse decode low-grid；KV FP8；MetaX；TP8 | Prefill 的 KV 重读与 Decode 的 grid 不足是不同机制；split 数必须包含 merge 和服务成本 | `observation` |
| [20260903-imported-glm-5-2-w8a8](../../../../../docs/cases/20260903-imported-glm-5-2-w8a8/README.md) | 原案例 kept；本项目未复测 | mixed prefill；per-rank H4；TP16；节点内 8 rank packing；MetaX | low-grid 时通信换计算粒度可能有净收益，但阈值由拓扑、M 和完整通信成本共同决定 | `observation` |


## Case：20260914-hy4-preview-ppu-e2e

### 环境与路径

- 模型/平台：Hy4-preview，PPU-ZW810E，TP16/BF16，FULL_DECODE_ONLY。
- revision：vLLM 0.24.0+empty；Plugin 基线 `38f350b`，当前 Indexer
  candidate 为未提交工作区；FlagGems 基线 `5c2b9a`，当前 sparse MLA wrapper
  candidate 为未提交工作区。
- 阶段和实现：P4K Mixed workload；Plugin Indexer 生成 top-k 索引，实际进入
  FlagGems T-Head `triton_flash_mla_sparse_fwd`。
- 核心 shape：SQ2048、per-rank HQ4、DQK576、DV512、topk2048、BF16。
- 完整证据：[案例摘要](../../../../../docs/cases/20260914-hy4-preview-ppu-e2e/README.md)、
  [优化状态与实验台账](../../../../../models/Hy4-preview/ppu/optimize/state.yml)。

### 瓶颈、改动和结果摘要

- 初始 profile 中 generic sparse MLA 约占设备 kernel 时间 20%–22%。对上述精确
  shape 保留 `BK32/BH4/4 warps/1 stage` 后，两个缩减 P4K 场景的无 profiler
  baseline/candidate/revert 输出吞吐分别提高 1.218% 和 1.291%。
- 继续扫描 `BK16`、`BH1/BH2`、8 warps 和 2 stages 均慢于保留实现。SQ2048
  Split-K 的完整调用把 stage1、merge 和 workspace 分配全部计入；最佳 all-2048
  组合仍只有原路径的 0.901x，并需要约 32.125 MiB workspace，因此回退。
- Indexer block TopK 原路径先创建 `[rows,key_width]` dense boolean causal mask，
  再调用通用 `torch.topk`。candidate 改为已有 row-range provider，并把 provider
  返回的行内相对索引转换为 request-relative 索引；代表 shape 微基准提高
  1.093x–1.543x，单元测试 6/6 通过。该变化尚未完成服务端到端复测，不能计入
  当前累计收益。

### 知识差量

- `prior_belief`：SQ2048、H4 的 Sparse MLA 可能仍可通过 sequence Split-K 增加
  并行度；Indexer 的 dense mask 可能只是次要 host/device 辅助成本。
- `outcome`：`refined`。
- `revised_belief`：决定 Split-K 前应先计算现有单 kernel grid；当 SQ 维已经提供
  足够并行块时，额外 split 的 merge 和 partial workspace 可能主导净损失。
  Indexer 若已有支持逐行有效区间的设备 TopK provider，应优先直接表达 row range，
  避免物化 dense causal mask。
- `future_first_check`：记录原 kernel grid、设备并行规模以及完整
  `stage1 + merge + workspace` 时间；Split-K 从 2-way 开始。Indexer 先检查 provider
  的索引坐标系、tie 语义和 graph 兼容性，再做无 profiler Mixed workload A/B/R。
- `contradicted_or_unproven`：SQ2048 Split-K 并非自动受益；微基准中的 Indexer
  1.093x–1.543x 尚不能外推为端到端收益。
- `new_frontier`：先完成 Indexer candidate 的 P4096/D1024/C64/N64 无 profiler
  复测，再按相同配置重新 profile；若热点迁移，再重新排序，不继续盲扫 sparse MLA tile。

### 适用限制

MLA 结论仅覆盖上述 PPU、BF16、TP16 和精确 shape；父场景 P4K/C64 的正式
baseline/acceptance 尚未完整闭环。Indexer 目前只有算子微基准和单元测试证据，
服务 graph、模型级正确性及端到端收益均待用户复测。

## Case：20260904-xing4-ppu-isolated-e2e

### 环境与路径

- 模型/平台：xing4，PPU-ZW810E，TP4/BF16。
- revision：vLLM 0.24.0+empty；Plugin `f91f4ed08e1cfef0e0efe1380a7721928eccc033`；FlagGems `5941cd2225798bdfa611626f34e459c42cdf2904`。
- 阶段和实现：单 token dense decode；Plugin `forward_mqa` 实际进入 FlagGems `_dense_decode_kernel`。
- 有效 shape：每 rank H8、DQK576、DV512、SQ1、page16/64、最后一维连续。
- 完整证据：[案例摘要](../../../../../docs/cases/20260904-xing4-ppu-isolated-e2e/README.md)、[瓶颈观测](../../../../../docs/cases/20260904-xing4-ppu-isolated-e2e/mla-observation.md)、[单变量实验](../../../../../docs/cases/20260904-xing4-ppu-isolated-e2e/mla-tile-experiment.md)、[补丁](../../../../../models/xing4/ppu/optimize/history/patch-mla-tile16-pr.md)。

### 瓶颈、改动和结果摘要

- 四 rank profile 中 MLA 各 400 次，累计约 358–360 ms，占 GPU kernel 累计时间约 60.6%–60.9%；`BLOCK_H=64` 处理实际 H8。
- 唯一主要变量为 `BLOCK_H 64→16`；保持算法、KV layout、`BLOCK_N=64`、8 warps 和 stage 搜索不变。最终PR候选用运行时shape/dtype/layout guard自动接入，不需要模型或环境变量开关。
- 相同 profile 下 MLA 累计降至约 77 ms；shared memory 从 155648 降至 98304 bytes。registers/thread 仍为 256，估计 occupancy 仍为 13%，因此证据不支持“occupancy 改善”这一解释。
- 微基准在已测 B64、S1024/4096/16384 上约 4.0–4.5 倍；端到端三类 workload 的吞吐均提高，但具体百分比只属于本案例，不能作为其他 MLA 场景预期值。
- 数值、eager、graph capture/两次 replay、混合与非对齐长度、空 batch、零长度 padding、H8/H16小head路径和H32 fallback已覆盖。正式 GPQA 按该案例当时的用户指示暂缓，因此不能标记模型级精度通过。

### 知识差量

- `prior_belief`：MLA dense decode 优化通常围绕上下文 split、访存和 Tensor Core/带宽平衡；全局 head 数可能暗示较充分的 head 并行度。
- `outcome`：`refined`。
- `revised_belief`：dispatch 和 tile 选择必须首先查看 TP 后每 rank 的有效 head 数。全局 H 较大并不保证单 rank kernel 没有严重 head padding；低 H 下先消除 tile 内无效 head 工作，可能比直接实现 split-KV 更低风险。
- `future_first_check`：记录实际命中 kernel、`H_rank`、`BLOCK_H` 和 `padding_ratio = ceil(H_rank/BLOCK_H)×BLOCK_H/H_rank`；若 ratio 明显大于 1，先对已有兼容小 tile 做单变量 A/B。
- `contradicted_or_unproven`：共享内存下降已观测，但 occupancy 未变化；不能把收益归因于 occupancy。局部约 4 倍不能外推为端到端加速。BH16 不是通用最优值。
- `new_frontier`：应用 tile 后必须重新 profile；本案例热点转移到 MoE、剩余 MLA 和通用 mm。长上下文 sequence split 仍是开放假设，未被本实验验证。

### 适用限制

当前证据只覆盖列出的 PPU、BF16、dense decode 和 shape guard。其他平台、dtype、TP、模型、32K/64K、真实业务 workload 与长稳均需重新验证。复用的是诊断顺序和实验设计，不是参数或收益数字。

## Case：20260911-glm53-flash-ppu-e2e

### 环境与路径

- 模型/平台：GLM-5.3-Flash-BF16，PPU-ZW810E，TP16/BF16，
  FULL_DECODE_ONLY，`max_num_batched_tokens=16384`。
- 阶段和 shape：sparse prefill，per-rank H4、DQK512/DV512、topk2048；
  主要 token 数为 4096/12401/16384。
- 实现：Plugin thead backend 调用预编译 `flash_mla` sparse kernel；其前置
  vLLM Triton 索引转换默认 `BLOCK_N=128`。
- 完整证据：[案例摘要](../../../../../docs/cases/20260911-glm53-flash-ppu-e2e/README.md)、
  [优化事实与实验台账](../../../../../models/GLM-5.3-Flash-BF16/ppu/optimize/state.yml)。

### 瓶颈、改动和结果摘要

- 16-rank trace 中 native sparse MLA 稳定为第一热点；rank0 主 kernel
  约 2.922 s，前置索引转换的大 prefill shape 约 264.961 ms。
- 预编译主 kernel 未暴露 tile/warp。首个可证伪变量只将索引转换
  `BLOCK_N 128→1024`，并以 token≥4096、topk=2048 和显式环境开关保护。
- 三个主 shape 的索引转换微基准分别提升 3.547x/4.462x/4.542x；
  output/valid-count exact 一致，graph capture + 两次 replay 通过。
- 两场景无 profiler baseline/candidate/revert 的输出吞吐却分别为
  -0.041%/-0.005%，比较器 `failed`；补丁精确回退，未加入保留组合。
- 后续 P4K profile 中 vendor Sparse MLA 在 Mixed/Prefill 仍占 rank0 累计设备
  活动 24.694%/21.630%。精确 SQ16384/H4/DQK512 完整调用对照中，thead vendor
  中位 43.005 ms，FlagGems-vllm 通用 Triton 中位 51.943 ms，后者只有 0.828x；
  output/LSE 数值通过，但未达到 1.05x 算子门槛，未修改 dispatch 或源码。
- P16K/MBT32768 reprofile中vendor Sparse MLA仍为Prefill/Mixed第一热点。随后比较同一
  vendor调用的默认输出分配与已有 `out=` 预分配：SQ4096/15455/16384三组完整调用
  中位仅1.000507x/1.000078x/1.000032x，最低seed最低0.999978x；BF16 output逐位一致，
  graph三次动态replay通过。未达到门槛，未增加约128 MiB workspace或修改源码。

### 知识差量

- `prior_belief`：trace 中累计约 265 ms 且可获得 3.5x 以上微基准收益的
  MLA 辅助 kernel，可能形成可测的 prefill/TTFT 改善。
- `outcome`：`refined`。
- `revised_belief`：即使辅助 kernel 的数值和 graph 验证完整，只要它不在
  请求级关键路径上形成足够占比，局部倍数仍可能完全被调度、主 kernel 和
  通信覆盖；进入生产前必须用无 profiler A/B/R 验证。对于当前 thead H4/
  DQK512/SQ16384，现有通用 Triton fallback 也不是 vendor 的更快替代项；应先
  查 vendor 专用可调边界或新版实现，而不是切换到通用路径。
- `future_first_check`：先估算该辅助 kernel 在完整请求关键路径中的可兑现
  绝对时间，而不只看 profiler 累计时间；保留最小收益门槛和快速回退。若考虑
  主 kernel replacement，先核验 live vendor 命中、替代 backend 的平台能力
  guard 和 head padding，再用精确主 bucket 做完整调用门禁。
- `contradicted_or_unproven`：BN1024 不是可迁移默认值；`out=` 预分配是否有
  收益未验证，且本轮端到端上限已使其降级。
- `new_frontier`：同一 trace 的 general mm 有多个累计更大的明确 shape 族，
  下一步应先比较已有实现，而不是继续细调 sparse-index 外围。
- `new_frontier_refined`：vendor暴露预分配接口时也先测完整调用；本案例证明输出分配
  不是SQ4096–16384主kernel的可兑现瓶颈。当前vendor主kernel不可调、通用替代更慢时，
  应停止Sparse MLA并重新排序其他热点。

### 公共路径新身份：HBM head padding与profile盲区（点50）

- 与上述vendor性能记录严格分开：Plugin PR454 `f769696`加公共兼容修复、FGV `b4d3382`加必要修复，PPU TP16/BF16/FULL_DECODE_ONLY。正式C64的实际Prefill总SQ20172，原生TP14在FGV Sparse MLA输出`torch.empty`申请1.23 GiB时OOM，随后RPC超时；198题全请求失败、无gate，未测性能或修复。
- `forward_mqa`方法AST与纯PR454相同，每rank有效H4因算子HQ64/128约束物化为H64。CPU/meta执行实际padding函数及输出分配表达式：有效输出78.796875 MiB，padding后Query/输出各1260.75 MiB，裁回H4的view仍持有完整1260.75 MiB backing。无GPU初始化/模型请求；不是设备数值或完整OOM受控重现。
- 源码同时确认max-token profile默认无attention metadata，MLA提前返回，未运行padding/真实Sparse MLA；FULL Decode小batch捕获不代替大Prefill工作区估算。碎片、原故障完整活跃/缓存峰值及非连续KV副本占比无snapshot，不推定为泄漏或宣称独占根因已确认。
- 知识增量 `refined`：除了kernel tile的head padding，还应检查HBM张量物化及view backing；“按MBT profile过”不保证backend adapter临时内存已覆盖。下一首个方向是在现有普通Triton FGV边界支持实际小H、再去掉Plugin的HBM head padding，并补真实workspace预算；尚未实施，不降MBT/重回旧模型或引入TileLang。
- 证据：同点[OOM记录](../../../../../models/GLM-5.3-Flash-BF16/ppu/optimize/20261021-pr454-public-path-50.md)，远端同case `oom-analysis-v1.json`/`model08/public/service.log`；证据等级：原生OOM `observation`、分配与alias机制 `source+CPU/meta`，非完整根因修复闭环。

### 公共路径接续：物理索引稳定压缩的内存正确性（点52）

- 状态`kept`（仅修复源码，诊断服务OFF），证据等级`reproduced`限转换数值/内存和原短C64回归；不是新正式gate或性能通过。环境：同PPU TP16/BF16、vLLM0.24.0/FULL；Plugin `f769696`+内容`529cd814…`、FGV `b4d3382`+内容`ba76c1df…`，公共模型/H4，显式vendor及MM07临时MM策略保持同一前置。
- Prefill路径`_convert_request_to_physical_indices → flaggems_vllm.convert_sparse_indices`：实际16worker最大`[32768,2176]`，请求/页表/逻辑索引整数，输出int32。旧remainder单张量544MiB OOM后，`operator/improve`用逐行有界scan融合映射/缺页过滤/稳定压缩，保留int64地址计算、顺序/重复/计数/-1尾部；不生成全尺寸int64工作区，无平台模型分支。
- 独立同输入`8198×8320`对照额外峰值约3.88GiB→260.22MiB、逐位相等；不是实际模型shape/总峰值。CPU420、FGV设备145、原cache设备2通过，3宽度各2次更新输入graph replay；原C1/C8、三16K边界、11答案及P4096/D16/C64/N64全部通过（64唯一响应），实际shape输出272MiB+128KiB长度，未见OOM/RPC。原argv/MBT/生产DB不变，完整当前审计通过。首次CPU fixture边界失败/精确回退保留，不加生产Torch fallback来满足CPU单测。
- 知识差量`refined`：早期“索引局部提速未兑现E2E”不能用来否定新公共路径中的索引**内存正确性**修复；H4存储问题消除后，原被掩盖的O(MK)整数中间量可成为下一独立OOM。下一首查实际M/K/dtype与活跃中间量，不从单次544MiB分配反猜shape或把一个修复扩成全峰值根因。
- 后续真实生产验证：原脚本/MBT不变、无任何MM/vendor/观测hook，默认`glm5.flaggems`的C64 64/64、C1/C8/三16K/11答案/FULL于12:15:49通过，16worker前后无hook。原生单次198题/C64正式GPQA为173/198＝87.3737%≥86%，题目/filter/provenance复验通过、5题60K仅诊断；当前同实例健康且无OOM/RPC。但正式期间调参DB SHA变化，严格当前绑定incomplete、无gate；原DB和manifest保留，不改绑/重跑或将分数达标误作模型失败。先前临时策略与本生产范围分开。
- 后续绑定修正：用户明确正常调参DB属于可变运行状态后，[点53](../../../../../models/GLM-5.3-Flash-BF16/ppu/optimize/20261022-steady-p1k-phase-baseline-53.md)新增显式同实例缓存更新gate并经原生check通过，保留173/198及原始DB前后SHA，不重跑或改写旧manifest；源码、参数、URL/策略及实例仍严格一致。当前P1K稳态三阶段入口基线已启动。
- 边界：仍无稳态三臂、非PPU硬件或完整allocator峰值证据；缓存绑定不豁免性能的预热/缓存可比性，冷请求诊断和转换微基准不代表E2E收益。完整证据与SHA：[点52](../../../../../models/GLM-5.3-Flash-BF16/ppu/optimize/20261022-sparse-physical-index-fusion-52.md)，远端`index-conversion-repair-08/validation-recovery-01`及`production-no-mm-02`，正式在后者`formal-gpqa-01`。

### 适用限制

前述性能反例只覆盖上述 PPU、BF16、TP16、topk2048、两个冻结服务 workload。
它支持“局部辅助 kernel 必须回到端到端验证”的方法，不证明其他模型或
更高占比场景中的索引转换都没有优化价值。

## Case：20260903-imported-deepseek-v4-flash-w8a8

### 环境、路径和结果边界

- 模型/平台：DeepSeek-V4-Flash-W8A8-INT8，8× MetaX C550 64GB，TP8，KV FP8；vLLM 0.20.2 + vllm-plugin-FL + FlagGems。精确代码 revision 与 Sparse MLA `impl_id` 未记录。
- 阶段和 shape：Prefill Sparse MLA 的 HKV=1、Q head 多；Decode Sparse MLA 的单 split grid 小于 SM 数。其余有效 shape、layout 和 graph/eager 覆盖不完整。
- 原案例保留了 Prefill `BH32/BK16`，以及 Decode split-topk `S=4 + merge`；`S=8` 虽然 microbenchmark 更快但服务更慢。数字和结论尚未在本项目独立复测。
- 完整来源：[导入案例摘要](../../../../../docs/cases/20260903-imported-deepseek-v4-flash-w8a8/README.md)。缺少原始 trace、patch、正式精度和同条件独立重复，因此不能升级为 `reproduced`。

### 知识差量

- `prior_belief`：Sparse MLA 可统一围绕更大的 tile 或更多 split 提升并行度。
- `outcome`：`refined`，历史观察级。
- `revised_belief`：Prefill 应先检查 Q-head tile 是否导致 HKV1 的重复 KV 读取及 shared-memory 上限；Decode 应先检查真实 grid/SM 覆盖及 split 后 merge 成本。两者不能共享同一参数方向。
- `future_first_check`：分别记录 Prefill 的 Hq/Hkv、BH/BK、KV 读取与 shared memory，以及 Decode 的 grid、SM 数、split 数、partial workspace 和 merge 时间；完整调用和服务阶段共同决定保留值。
- `contradicted_or_unproven`：split 数和局部 kernel 收益不是单调的；`S=4`、`BH32/BK16` 不是可迁移默认值。

## Case：20260903-imported-glm-5-2-w8a8

### 环境、路径和结果边界

- 模型/平台：GLM-5.2 W8A8，MetaX，TP16；精确加速卡型号、代码 revision、Sparse MLA `impl_id` 和完整 shape 未记录。
- 阶段和 shape：Mixed Prefill 下单 rank H4；原案例以 8 个节点内 rank 做两次 all-to-all，将 query head 聚合到 H32 计算 Sparse MLA 后恢复布局，并只在原环境的 M≥512 分支启用。
- 原文按 78 层估算节省时间，但没有足以在本项目分离通信、kernel 与端到端贡献的原始产物；M=512 不是跨平台阈值。
- 完整来源：[导入案例摘要](../../../../../docs/cases/20260903-imported-glm-5-2-w8a8/README.md)。本项目未独立复测或完成正式精度。

### 知识差量

- `prior_belief`：为算子增加通信通常会抵消单 kernel 的并行度收益。
- `outcome`：`refined`，历史观察级。
- `revised_belief`：当 TP 后每 rank head/grid 过小时，节点内聚合可能以可控通信换取更大的计算粒度；是否成立取决于拓扑带宽、同步、M bucket、层数和两次重排的完整成本。
- `future_first_check`：先排除无通信的小 tile 或 sequence split 能否解决 low-grid，再用单一 M bucket 比较 `原路径` 与 `pack → Sparse MLA → restore` 的完整调用，并从实测交点推导 guard。
- `contradicted_or_unproven`：通信一定是负优化这一先验被原案例削弱，但尚不足以形成通用结论；H32、8 rank 与 M≥512 均只能作为历史候选点。

## Case：20261027-hy4-ppu03-e2e

- 事实主记录：[op-008](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-008.md)、[state](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/state.yml)；状态not-retained，evidence_level=reproduced，仅隔离完整调用微基准。
- 环境：Hy4，PPU-03/ZW810E TP16，当前源码树SHA见主记录；FGV THead公开函数SHA38d1f5e5…，native接口c188dfd9…/extension a58fbde5…；BF16 Q/KV、FP32 sink、int32 topk_length/indices；Q[SQ,4,576]/KV[K,1,576]contiguous，DV512/topk2048/scale.0625。主shape SQ2048/K16K32K，另4K守护。数值eager和fresh-input graph均覆盖，正式model没有切换该候选。
- 瓶颈证据：当前16K/32K C4N4 D2/D128共68trace；worker阶段partial/unknown，native稀疏MLA约为代表rank非图Prefill/Mixed活动累计28–32%，不是关键路径/CPUself/利用率或E2E占比。
- 单变量operator/replace：现有native `flash_mla.flash_mla_sparse_fwd` 对比FGV公开THead HQ4分支；完整分配/分类/调用计时，不改服务/源码。4数值case、输入不改、真实helper命中4次、2graphcase各2freshreplay通过；全部warm与measure稳态规则通过。
- 结果：selected打散indices K16K/32K候选耗时分别增加8.78%/9.52%，mixed indices分别降1.33%/增1.30%；未达原5%主门槛，不晋级。4K时间增8.57%在10%守护内。全部原始组与SHA见主记录。无模型E2E或候选正式198，当前保留op007的184/198不属于op008。
- 知识差量refined：历史HQ4 BK32相对旧generic的收益不可外推为当前native替换收益。先证明真实每卡shape（外层[2048,1024]是输出buffer，不是topk）和library命中，再测完整调用与不同indices分布；如果未达门槛就不做Plugin工程，也不通过强开TLE/headpadding绕过。
- 限制：合成因果/打散indices、单进程/device0/同源库微基准；不声称生产分布、持续容量、全硬件或E2E退化。完整模型保留组合仍无profiler且未改。

### op011 补充：Indexer 两 query 复用仍须完整 Mixed 证伪

- 主记录：[op-011](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-011.md)。PPU TP16，已有融合QK内tiling，仅R128/H32/E128、contiguous BF16、8192≤K≤32768，两query共享key tile，保留原BF16屏障和归约顺序；公开159测试、独立模型全16rank目标调用及graph/minimum通过。
- `outcome=refined`，完整P16384/D1024/C64/N128 B/C/R均各一fullwarm+一observed：局部固定offset kernel约13%缩时，整轮吞吐1281.36→1289.16→1283.88token/s，候选仅+0.60868%<5%，不保留；四P99及B/R漂移护栏通过，六原轮独立CPU复核有效。
- `future_first_check`：先核实生产guard命中分布及该片段可移除的绝对Mixed成本，再投入更深tiling；实际all16命中与局部提速仍不保证整轮收益。短trace设备活动并集不能当完整场景墙时或全局Amdahl权重。
- 限制：单observed/role不是正式稳态显著性，P32效应未知，旧正式精度不自动绑定新source。不得将局部加速与历史优化相加，也不能据此宣称整个Indexer没有优化价值。


### op012 补充：完整父场景Mixed与短样本核时间分开

- 主记录：[op-012](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-012.md)，`evidence_level=reproduced`，diagnostic only。完整P16384/D1024/C64/N128 warm1+observed1原轮有效，全16rank各14672step，真实SchedulerOutput/Event与native短trace接线、六hook恢复及原始结果独立CPU复核闭合。
- `outcome=refined`：两轮中Mixed2056步承载4161536个Prefill token；同rank current-stream span中Mixed前向中位67.35%、纯Decode30.62%，不能把纯Prefill0.52%误判为Prefill成本可忽略。Event envelope含hostfeed/TP等待、sampling不含其他streamD2H；不是全局墙时/关键路径/HBM或收益。
- `future_first_check`：短窗必须匹配完整父场景的主Mixed上下文。本次新窗口仅3个早期Mixed，首新前缀nativeSparse18.1ms，后两缓存步432.8ms；设备活动并集中nativeSparse约30%、wholeMLA约34%，不能将样本百分比乘完整span份额。当前实际日志与grouped kernel显示FGV cached-prefill hybrid，单读Thead静态类不能覆盖Mixed调用链。
- 限制：无新numeric实现/保留/无profiler收益，P32完整阶段权重尚未测；旧HQ4 selected完整调用慢8.8–9.5%反例仍有效。若没有可移除机制继续归因，不能凭热点名重复backend/tile扫描。
