# opt003 新原路径基线

独立优化容器中运行private base原适配路径；8×C550，544×960/124帧/29步/24fps，DiT TP4×SP2、text TP8、eager、C1。目标redball示例seed42，text20、audio414、video18870，SP2 local9662。新增短T5回归1条、目标预热2条、测量3条，同C/R顺序；三测全部保留。

三测52.588612415、52.542939595、52.604911017秒，中位数52.588612415秒，sample CV0.06110%。主指标为Host单调时钟POST前至首次completed轮询；poll0.2秒，measured最大实际间隔0.228008秒。成功并全CPU解码全部6轮媒体，尚非正式媒体质量评测。native分阶段为同步wall region，不是纯GPU kernel时间。

本地独立复核numeric投影SHA7e11606775c9203fa34f76a33848adcfd8c9401d8926aadcd9c9bbb69eab1ecb，原record/log文件及SHA留远端；完整原件字节未全部回收本地。config5121fc6e…，Plugin `/opt/h3-nongemm/base`，FGV `/opt/h3-nongemm/FlagGems-vllm-latest-af184e5`；source identity cf3b77e2…，identity bc65e112…、launch0eb1fbec…。本轮与历史perf001分别记录，不将历史数据拼成新基线。

原始产物：`/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt003-20261117T140639Z/perf-batch-001/baseline/`。组合及回退见[当前集成](../optimize/integration-003-local-winners.md)。

回退R全部6轮完成；三测53.034829854/53.087888417/53.069434663秒，中位数53.069434663、sample CV约0.05076%。B-R中位漂移0.91431%，通过预冻结10%门槛。主已审最小numeric中全部6轮completed/media/同identity及launch归属；独立分阶段与源绑定复核另存本轮对照。原基线profile与回退证据保留，优化候选不覆盖它们。
