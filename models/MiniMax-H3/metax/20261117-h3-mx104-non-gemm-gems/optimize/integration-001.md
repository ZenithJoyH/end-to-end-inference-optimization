# integration-001 非GEMM算子接入集成

- 状态：complete（接入尝试与局部验证）；执行者：/root/h3_environment，组合GPU子单元 /root/h3_current_operator_source；预算：35＋10分钟收尾增量，组合12＋5分钟等待/回收增量。

此为历史候选，当前默认接入与入口以[integration-002](integration-002-safe-operators.md)为准：实际文本BF16 GQA新增失败后全部SDPA禁用，SP2 RoPE来源闭合限域接入。下文保留当时证据，不作为当前启用清单。

输入为env-001已验证base与两分支冻结diff；产物为私有integration源码、显式候选配置、默认关闭/恢复/错误不重试/Linear不变的组合测试与覆盖矩阵。可先准备merge，启用项必须基于各分支原始数值/命中回执；不启动完整模型，不操作源服务。命令/补丁/配置先落远程案例目录并保存SHA。唯一写入者维护 `/opt/h3-nongemm/integration`，两分支和base只读。

## 优化方向与瓶颈依据
集成经过验证的独立适配，逐项报告尝试结果，不做未经验证的收益叠加。

## 优化内容与适用边界
单一集成写入者，核对父候选/源码身份。维持Linear/GEMM实际调用不变；仅在独立优化容器安装候选，使用独立配置/端口/缓存，源适配服务不动。

## 正确性与路径命中
复核分支差异、独立数值/分发与scope恢复，补组合验证。整模加载/生成取决于资源安全；没有原生音视频正式评测契约时只报告sanity与未验范围，不套用GPQA或文本四场景。

主已直接复核：CPU组合9项通过（结构fixture，不是引擎/模型运行）；dense终版19项CPU guard通过。真实公开包import的7个模块路径正确，FGV registrar为None，mm/addmm/bmm/linear四项ATen表前后SHA与函数identity均不变。

最终6文件冻结后，单次GPU0小组合8项独立Torch参考均过，9次真实API命中（Qwen RMS1、video RMS2、LN1、fusion3、add1/SiLU1），最大绝对差4.77e-7。库内部运算不重复拦截，Linear实际调用2/2＋video1保持；退出/异常恢复通过。代码6SHA前后相同，Torch reserved404750336B，小于1GiB；无遗留worker，源queue0/0。仅验证该FP32 owned结构fixture，不等于完整启用集的整模/graph验证。

候选配置 `configs/candidate-nongemm.json`（SHA `83c1c30616bec69d497eb2af47367ac90bd626cf1ac22d74240fa6a59780773f`）启用已测域：4个norm/fusion键、BF16 SDPA、owned安全分片embedding、FP32/BF16 pointwise、verified producer RoPE。当前DiT attention仍`flash_attn`；卷积/residual不启用。未验dense FP16、FP32 SDPA及未支持参数在计算前走原路径。

## 性能效果
not_run；性能验收不在本次接入完成声明内。

## 决定、风险与回退
未完成项保留；原配置/私有源码可恢复，源容器保留。

真实启动入口仅完成check-only：8卡各free26063MiB，小于49152MiB/card门槛，正确拒绝启动；新18000/18001端口无冲突。没有暂停源服务来争取显存，没有启动第二个整模或提交生成请求。因此current_combined_candidate未正式retained，音视频质量/graph/性能仍未验，PR状态experimental。

## 外部证据
远程根 `/public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems`：`results/integration-cpu-v3-result.json`、`results/integration-import-result.json`、`commands/integration-combined-small-result.json`、`results/integration-source-gemm-proof.json` 与配置/最终补丁索引。实际代码 `/opt/h3-nongemm/integration`，进程级PYTHONPATH选该私有副本；原 `/opt/lightx2v-plugin-FL` 和源容器保持原内容。

有效入口 `commands/start-integration-v2.py` SHA `bf0466af69a20853b23973e4e3ea5450dfe756ae3bca2aeda800e7ab6236c0cb`，补独立FlagGems/Triton缓存与active/pending守护；旧v1保留为历史。完整合并补丁 `patches/integration-final.patch` SHA `1a7cd4db3b08eab28c036c09aff7067290ff079cb94f85096c1fcb266ca40f08`，含全部后续guard/别名修正，原生patch dry-run与主git apply --check通过，不能用初版patch代替。

最终索引 `results/integration-delivery-final-index.json` SHA `e415cd3362384d95c5cb77f4e6a91092f58f9d3fa806c25cea41d002b4353155`。第二次v2 check-only只有显存不足拒绝原因，model_started=false；源9,925文件/293分发仍同环境基线，最终主只读核新容器仅sleep、原health正常/queue0/0。文档链接/记录原生检查通过（仅1个既有迁移警告，与本案无关）；无提交或推送。
