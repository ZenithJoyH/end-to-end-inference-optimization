# 项目工具单元测试

本目录只保存当前项目控制、评测和结果校验代码的自动化单元测试，不保存模型精度评测或推理性能 workload。

- `test/`：在目标环境中实际运行的精度评测、性能 benchmark 和 profiling 工具。
- `unit_tests/`：验证本项目 Python 工具行为的本地单元测试。

运行全部单元测试：

```bash
PYTHONPYCACHEPREFIX=/tmp/e2e-eval-pycache \
  python3 -m unittest discover -s unit_tests -p 'test_*.py'
```

覆盖精度异常样本与非有限阈值、冻结契约和当前服务关联、正式 wrapper 编排、性能失败/缺轮拒绝汇总、明确 Host 限制和挂载差异。外部评测进程与 benchmark 以替身模拟；这些测试不构成模型精度或远端性能验收。

来源与格式负例分别位于 `test_accuracy_provenance.py` 和 `test_perf_result_schema.py`：验证错误服务/数据/样本计数、仅计数而无指标、旧版缺失失败字段及非有限指标等情况。原生格式夹具只代表已核对的结构，目标镜像及平台 fork 仍需集成验证。

配置执行、模型 wrapper 和三态比较分别见 `test_performance_plan.py`、`test_model_perf_wrapper.py`、`test_performance_comparison.py`，包括执行器产物直接进入比较器的联调。可选的 `test_lm_eval_source_interface.py` 通过指定固定官方 wheel 执行原始方法接口检查；未提供 wheel 时明确跳过，不自动下载依赖，使用方式见精度 README。

`test_accuracy_failures.py` 覆盖非法整数配置、验证失败不发布完成记录和原子产物发布；`test_profiling_and_reference_tools.py` 覆盖 profiling 失败/缺 trace、采集轮次分组、SGLang 原生计数/负载与 trace 分类。定向失败用例用于阻止误成功，不能替代后端集成测试。

`test_control_model_tools.py` 覆盖目标歧义、挂载选项、精确 sanity、历史汇总和启动 readiness；启动、进程及 HTTP 检查用替身模拟，不会启动模型服务。性能计划测试另外创建不安装 pip 的本地虚拟环境和合成包，验证客户端探针确实使用原虚拟环境入口及源码内容。

完整本地验证使用 `./scripts/validate-local`。原始 `test/` 资产的逐文件 SHA 由清单核验，禁止通过更新哈希掩盖意外修改。

历史控制/矩阵兼容实现位于 `evaluation/compat/`，测试不依赖 `models/` 或活跃案例脚本。
`test_project_records.py` 验证重复键、实验 ID、文档映射、递归过程文件识别和公共脚本显式白名单；
`test_project_gates.py` 另外验证 journal 的原生回执必须绑定本轮冻结的计划及完整服务实例集合。
评测负例覆盖缓存启用/状态矛盾、FlagGems-vllm 身份缺失，以及纯重启 rebind 的成功、漂移和证据篡改。

`validate-local --code` 使用仓库 `.venv` 检查工具；`--records` 独立审计本地案例及过程材料；
默认 `--all` 汇总二者，即使记录审计失败也保留完整代码检查结果。
新增回归覆盖人工接管/恢复/变更后接续、原始与规范化计划绑定、案例隔离/备份恢复/人工文字保护，
以及使用原生合成精度和性能证据的四场景项目验收。合成数据测试不代表目标设备已通过。

离线分析工具的回归分别位于 `test_trace_analysis.py`、`test_upstream_pr_query.py`、
`test_capacity_analysis.py`、`test_shape_flops.py` 和 `test_validate_cli_flags.py`。
它们使用合成时间线、显式分页/shape、临时本地索引和 help 快照，覆盖跨 rank/跨流长尾、
未知边界与裁剪、审阅等级、hybrid KV 组/块对齐、算法计算量及离线 flag 识别。
这些测试不联网、不启动服务；工具报告均为诊断 sidecar，不能替代原生精度或性能验收。

`test_case_decisions.py`、`test_paired_statistics.py`、`test_optimization_replay.py` 分别覆盖
原文/SHA/边界保留、精确配对区间和原生冻结/顺序检查、历史任务包隔离与双臂逐题判断。
回放测试使用固定答案，统计测试使用合成测量，不证明 Agent 效能或设备性能收益。
