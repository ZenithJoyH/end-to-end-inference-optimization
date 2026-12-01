# PPU-166 hy4 启动故障只读诊断

用户指定 /mnt/cpfs/baai-ea/flagos/jinghao/hy4/start-model.sh，本轮仅分析，不执行启动脚本/模型请求或改变服务、源码和缓存。与旧PPU-03优化及精度结果分开。

执行前分配：startup-analysis-001由目标PPU-166 dsh headless承担，实际入口/只读参数预检后下发；不可用按恢复规则交内置子Agent。总预算1200秒、软观察120秒；输出实际异常/相关代码与参数、SHA、最小修复建议、未知项；主Agent复核原证据。尚无远端工作根授权，不自行在用户脚本目录新建任务目录。

主Agent直接执行仅限5.5例外1/2/3/5：规则、连接/容器/入口最小预检、派发和本地记录。首次connectivity附加旧extra-var被当前本地参数解析拒绝，未访问远端；当前支持的 --limit PPU-166 检查已成功，连接目标为166。

预检结果：PPU-166连接成功；hy4 running，镜像ede6143d，目录型挂载仅/mnt→/mnt，workingdir为/mnt/cpfs/baai-ea/flagos/jinghao；用户脚本普通文件644/1301bytes。宿主Python3.6无法执行当前Ansible模块，raw预检成功，容器python3为/usr/local/bin/python3。host dsh=/usr/local/bin/dsh、版本0.2.2-rc.1、headless help已核实；容器内无dsh入口。dsh权限配置提取两次未完成（第一次控制命令换行问题，第二次dump-config非预期JSON），不继续机械重试、不假称dsh本身崩溃；没有headless任务或其他写入者启动。按5.5配置能力缺口回退内置执行子Agent，仅交接未完成的只读日志/源码分析，总预算仍1200秒，不重置。父Agent不接管深入分析。

已派发内置执行者 /root/ppu166_startup_readonly：输入上述实际容器/路径，剩余预算约800秒；只读采集/分析与本地/tmp回执，禁止递归委派或启动测试/服务动作，父Agent统一维护模型记录并复核原始证据。

父Agent复核第一回执：脚本行21实际权重为Hy4，served alias仍opt2；这是新的模型路径，不复用旧W8A8精度或性能结论。记录迁移到实际模型名称目录。行32确为mode0/FULL_DECODE_ONLY，行36写./service.log。08:33:34 worker通过VL文本loader调用hy_v4.py:2558，首ValueError拒绝model.dfly_layers.0.input_layernorm.weight，当前无vllm进程；待执行者核对checkpoint/loader语义。


## 已复核结论

新checkpoint包含82个model.dfly_layers.*参数，全部位于最后245分片；首报参数header为BF16[6144]。config的num_hidden_layers=78和num_nextn_predict_layers=0与另外dfly_num_hidden_layers=5并存，DFLY还配置hidden correction/slot0 fusion。当前HYV4Model只构造78层self.layers并走hc_head/norm，VL包装调用该HYV4ForCausalLM；当前三处实现无DFLY模块。loader仅2453行跳过model.mtp_layers.*，2558行严格拒绝未知，因而确定是checkpoint新增DFLY分支与现有加载器不匹配。EngineCore/API失败及后续通信清理是连带退出，不作为首根因。

优先使用与该checkpoint匹配的DFLY模型实现，或模型方确认普通主干推理可以关闭DFLY后提供干净base-only导出。只有明确确认可禁用，才考虑针对确切DFLY前缀限域跳过，并保留必需权重覆盖与后续正确性验证。禁止删除最后一个完整shard、吞掉全部未知权重或把num_nextn_predict_layers改成5绕过。仅no-MTP目录名不足以证明DFLY可丢弃。

执行者交付 /tmp/hy4-ppu166-startup-analysis-001-report.json SHA b66577fb1f7644a20c12ddc67fc3b845b55ba60138a57e017bd9f4035d9e8313，及对应inspect/source/forward结果。父Agent独立核对上述关键原始证据。所有动作仅只读，未运行模型/设备测试或启动脚本，未更改服务/源码/脚本/缓存。修复与启动验证尚未进行。
