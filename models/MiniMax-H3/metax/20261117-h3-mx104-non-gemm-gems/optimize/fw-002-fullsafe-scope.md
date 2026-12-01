# fw-002：完整接入版scope与缓存生命周期

初始派发状态：CPU准备已派发，GPU待唯一owner lease。父/工作负载/覆盖硬约束见[integration004](integration-004-full-gems-coverage.md)。

执行者/root/h3_environment，局部预算35分钟、总周期100分钟沿原UTC02:11:25起点。以integration002全safe为父移植scope/cache修复，所有有效Gems/FGV族保持；首CPU原父/修复对照与weakref、异常线程、实际覆盖fixture。GPU/整模由唯一owner协调。

仅mx104/指定专用容器/原case下opt004 run，私有源码及cache，不改共享或默认安装，不启失败SDPA/卷积、不改Linear/GEMM。数值先行，保留失败，入选时补适用边界/两变输入graph，服务验证按整批进行，局部数值或加速不冒称整模通过。具体真实回执/结果在该单元返回后由主核验更新，raw脚本/试验原件留远端。

主已审实际2文件patch（c714d5d7451de811530a2d8f5cf1e55bba8fa5cc09d69cea9c85cd4963f73806）和四CPU原件。cache-only维持原dense da209、norm/owned及21策略；Torch-only SDPA仍patched/enabled同父，不通过关闭功能提速。父有16owner/16tensor强引用且actualH3Scope/tensor存活，cache-only均0/释放；稳定module/decorated/knownbound引用cache命中保留，无cache_clear，100正常/异常恢复Mode0→0，GEMM/ATen表不变、CUDAfalse。此为机制toyconfig CPU证据，不是整模根因定论。

GPU2原生8d521e43…exit0实际API fixture据执行者原件报告PASS：parent/cache-only完整29278下norm3各1、真实ownedEmbedding1（原shard类mask，collective明确stub）、10pointwise各F32/BF16两次、FGVSiLU1相同，GEMM不变，native950MiB<1GiB无worker；Rope未触发，另由op008真实链覆盖，不声称每key全触发。主等待最小原JSON落盘绑定，未将config开关本身作命中证据。

## 最终状态

最终回收：主已读两份GPU原JSON，父/cache-only实际API计数相同；此点进入完整覆盖C2。C2模型必要回归/六条请求和最终新实例非测smoke均通过，原策略/provider域保留。整批父CV失败，不能单独归因缓存修复的端到端收益或称已消除所有泄漏；CPU weakref机制证据与模型根因区分。完整结果见[perf004](perf-004-before-after.md)。
