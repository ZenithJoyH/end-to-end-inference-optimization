# acceptance

<!-- e2e:summary:start -->

- 案例：20261124-ppu166-senova4b-noprefix-prof-opt
- 当前状态：not_run
- 当前候选：—
- 下一步：—

| 实验 | 状态/决定 | 场景 | 文档 |
|---|---|---|---|

| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |
|---|---|---|---|---|---|

<!-- e2e:summary:end -->


本轮为诊断/优化轮，未执行正式验收。

- 正式 accuracy gate 未执行：容器内 lm_eval 依赖栈互斥（datasets 4.8.5 与 lm_eval 要求的
  datasets<4 冲突；numpy 1.26.4 与 pyarrow 要求 numpy≥2 冲突），源容器同样存在，属环境既有问题。
- 替代精度守护：用正式验收样本（GPQA diamond 198 + MMLU abstract_algebra 100）原样重放并复算
  answer-letter exact_match；基线重放精确复现正式分数（0.4293 / 0.6800），候选为
  0.4242 / 0.6800，均高于门槛 0.40 / 0.55。
- 证据：远端 `04-verify/accuracy-replay.json`、`04-verify/c1-vs-baseline-chat-numeric.json`。
