# MiniMax-H3 / mx-104 非GEMM算子优化

当前优化对象是 integration002 已接入 FlagGems/FlagGems-vllm 的完整安全版本。所有原有效接入域保留，21项旧策略值一致；不能通过关闭慢的Gems算子获得收益。源适配容器 `minimaxH3` 保留，实验仅在独立容器 `minimaxH3-gems-20261117` 的私有源码中执行。

本轮 opt004 已完成保留覆盖的 dispatch 缓存修复、FGV packed SiLU×value 及 QK Norm/partial RoPE融合。首实例出现初始化导入时机故障，已保留失败并用最窄lazy import修复；新C2同T5回归及全部六条生成成功，视频与音频完整CPU解码通过。数学kernel/原21策略/GEMM不因修复改变，正式媒体质量仍未建立。

固定544×960、124帧、29步、24fps、C1、eager、T20示例下，C2三次耗时68.950/66.937/69.567秒，中位数68.950秒，sample CV 2.009%，全部保留。原适配路径仅作参照M，中位数53.057秒，C2仍慢约30%，尚未超越原路径。完整接入父版独立三测中位70.134秒，但CV6.079%超过预冻5%，全部保留且判稳态incomplete，不能宣称精确父版净收益。已保留同源完整覆盖C2新实例，单条非测smoke和媒体解码通过；最后源保护/镜像/挂载/双端口及健康核验通过，未晋级生产。

实际引擎为 LightX2V t2av，8×MetaX C550，DiT TP4×SP2、text TP8。Linear/GEMM、权重、tokenizer、vendor FlashAttention不变；精度或功能失败的SDPA/卷积等继续原路。默认editable仍为 `/opt/h3-nongemm/integration-safe`；实际候选通过显式PYTHONPATH选择 `/opt/h3-nongemm/opt004-20261118T021550Z-7cf66a/integration-initfix` 与 `FGV-combined/src`，配置 SHA39bd。不能以默认安装推断当前运行实现。

[本轮整模结果](optimize/perf-004-before-after.md) · [本轮集成与执行](optimize/integration-004-full-gems-coverage.md) · [完整父版确认](baseline/perf-004-fullsafe-confirmation.md)

历史 opt003 以原适配路径为父并关闭多数接入族，其1.66%–2.55%观测只适用于该不同配置，不满足用户本轮范围；服务已精确停止，原件保留，见[历史结果](optimize/perf-003-before-after.md)。历史integration002接入、初次退化测试及失败域见[安全接入记录](optimize/integration-002-safe-operators.md)和[初次性能测试](optimize/perf-001-before-after.md)。

用户指定远程任务根 `/public-flash/jinghao/minimaxH3`；本案所有原始实验产物保存在其唯一案例子目录。镜像谱系与五项挂载一致性已核，不修改源容器、共享安装或上游适配项目。正式性能/媒体质量、跨workload及整模graph验收均未完成。

- [baseline](baseline/README.md)
- [optimize](optimize/README.md)
- [acceptance](acceptance/README.md)

## 环境恢复（2026-11-25）

宿主在 2026-11-20 停止三个 H3 容器并清除了 `/public-flash/jinghao/minimaxH3-dependencies-20261116/`。该目录下两处 bind 源是**空占位**（镜像内 `/mnt/h3-baseline/ENV-003C` 为空目录、`av-19.0.2-…whl` 为 0 字节），已按镜像原内容恢复后 `docker start minimaxH3-gems-20261117` 成功。

用户要求补回的 `start-model.sh` 已从同机权威副本 `/public-flash/jinghao/minimaxH3/mx104-20261117/start-model.sh` 原样复制，两者 SHA256 均为 `e7b34e694d7af53ac7a453154d455d7c76e494022428b17de3038e24ffec7436`，语法检查通过。脚本内容为源适配路径服务：8 rank、`config.json`、端口 8000/8001、`PLATFORM=flagos DTYPE=BF16 LIGHTX2V_FL_DISABLE_FLAGCX=1`。

注意：宿主驱动已从 3.8.1 升到 3.100.1（MACA 3.7.1.5 → 3.9.0.31），旧性能数字与新环境不可直接比较。
