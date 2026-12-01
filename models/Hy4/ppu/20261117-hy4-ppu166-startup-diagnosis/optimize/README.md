# HY4 testing-3 / PPU-166 启动诊断

**结论：新checkpoint额外DFLY参数与当前HY4权重加载器不匹配。** 多个worker在2026-11-17 08:33:34报Unexpected HY4 checkpoint parameter: model.dfly_layers.0.input_layernorm.weight。checkpoint含82个DFLY参数且配置5层DFLY，当前模型只有78层主干、loader只跳过MTP并拒绝DFLY未知参数。

[diag-001](diag-001.md)记录执行分配、原证据与修复边界，[state.yml](state.yml)保存结构化事实。只读分析已完成；没有修改或重新启动。DFLY能否省略待模型协议确认，后续应使用匹配实现或经确认的base-only导出，不删除完整分片或吞掉所有未知权重。精度/性能及修复后启动均未测试，旧PPU-03结果不继承。

用户已授权主干模式限域修复，见[fix-001](fix-001.md)。实现和CPU回归已完成。


用户授权的[fix-001](fix-001.md)已在166/hy4安装：仅跳过model.dfly_layers.前缀，其他严格加载行为保留。36项CPU实际loader契约测试通过，255文件模型manifest未变；未自动启动服务，完整模型启动和精度尚未验证。

用户随后自行重启服务。eval-command-001只读核实实际API6495/start59929923、Hy4-opt2、10.12.0.166:8012、maxlen65536、Decode FULL/prefix ON，health及models均200，loader仍为已安装df9f222e源码。当前仅按飞书接口文档准备用户选择的GPQA Diamond和ERQA各C32命令，未触发评测或生成请求；评测集群到该地址的网络可达性未验证。旧PPU-03精度不继承。

用户手动提交的AutoEval GPQA Diamond批次30527已完成：只读progress finished=true/status=S/1of1，evaldiffs精确任务得分91.4141414141414%、198样本、cachedCount198、拒答率0；对应request_id ac955395-1338-4718-b789-eabe4c70cbb9。约181/198为分数算术换算，非接口correctCount。平台未提供baseline/threshold判断，不将外部评测分数冒充旧私有门禁或198条全新生成证明。Agent只查询结果，没有重新触发GPQA或启动ERQA。

后续high-thinking命名的新NLP批次30531（用户明确确认user_id2714）也已完成：request71163fe2-310d-4da1-9879-e3716d7945c4，两集均statusS/进度2of2。GPQA Diamond88.88888888888889%/198，Math50096.2%/500（math_500_0fewshot_@avg1），拒答率均0。与旧30527分开保存；接口未返回真实gen_kwargs或endpoint，未核实thinking实际生效，不据分差归因或套旧私有门禁。仅查询结果，不重跑。

2026-11-18只读参数审计：当前HY4模板默认reasoning_effort=high，vLLM支持high并传入模板，缺省None被过滤；模板不读取thinking/enable_thinking，故新增thinking=True不是该模板的独立开启开关。当前生成默认0.9/1/-1。两批历史日志和样本均403，浏览器fallback未取得已登录内容，未核实真实请求payload、逐题变化或随机/截断因素；旧模板只有stat未有byteSHA。91.41→88.89折算净少5题的原因尚未确认，不能归因这两个字段。完整证据见[fix-001](fix-001.md)与state诊断条目；无新测试、模型请求或服务源码缓存变更。

用户随后提供本地错误分类和samples导出，离线复核strict176/198（396行是两filter各198），22错中9题精确达到60645输出预算且HY4思考未闭合、无最终回答，另1题171四选项都为ln(2) = 缺右式；其余12题完整final与gold不同，13个闭合错误均严格提取正确。实际runner样本参数保存high/thinking:true，也有do_sample:false，补上参数记录层证据但仍非HTTP实际生效证明。错题token中位50926.5、正确8217.5，长推理与失败显著集中但不作因果结论。无上一轮样本或精确batch字段，仍不能解释净少5题的逐题变化；不改原分数、不重跑。详见[fix-001](fix-001.md)、state.GPQA_export_response_analysis及外部逐题表。

用户再补旧版样本后，198题按doc_hash及完整doc/prompt/gold精确配对：181→176是7对变错、2错变对。4题48/110/147/185旧完整答对、新60645未完成；47/186完整final变错；18旧未完成但strict抽到gold计对、新完整答错；29/159改善。旧cap7→新9，18/90旧cap仍按strict得分，171缺选项是共有旧问题。两版预算均60645、其余保存采样相同，仅新增加high/thinkingtrue；总completion3005093→2950835，不能称开启high后整体变长。分差构成已清楚，参数因果仍需真实payload/历史服务/seed证据；不重跑、不重评分。详见[fix-001](fix-001.md)、state.GPQA_paired_export_analysis及外部012/013报告。

最新MM只读查分：user2714/batch30559/request d6462a38-ae1a-4623-98a2-2ed57c22e2a4，精确匹配MMBench-MMStar high-thinking任务。平台finishedtrue/statusS/2of2；MMBench90.9%/1000样本，MMStar却accuracy null/样本0/无samplesURL，故后者无可用得分，不能当0分或已有效评测。结果API未给原因，无新评测或服务动作；证据见state.external_MM_latest_result与[fix-001](fix-001.md)。

<!-- e2e:summary:start -->

- 案例：20261117-hy4-ppu166-startup-diagnosis
- 当前状态：user-restarted-service-ready-evaluation-command-preparation-only
- 当前候选：—
- 下一步：—

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|
| diag-001 | in_progress | — | [diag-001.md](diag-001.md) |
| fix-001 | installed-CPU-verified-service-not-started | — | [fix-001.md](fix-001.md) |

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->
