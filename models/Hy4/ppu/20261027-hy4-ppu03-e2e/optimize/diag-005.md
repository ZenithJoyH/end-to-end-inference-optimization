# diag-005：完整参考评测元数据兼容诊断

覆盖 op-001/op-002/op-004/op-005/eng-001，正式模式 formal-gate。22:05:04UTC控制器结束，源码、输入和同一服务进程检查均为true；原生198题结果94.444444%（187/198），但封装报 `results generation overrides differ from the frozen run`，未生成run-record/gate。当前冻结候选，暂停新增优化。

实际 flageval lm_eval.evaluator 的 simple_evaluate 将空生成覆盖归一为None，并写出config.gen_kwargs=null；冻结provenance表示为{}。这是证据适配差异，不是已证实模型精度下降。198条物理JSONL行可解析且doc_id唯一；仍须完成全部原生证据校验，不能仅凭该计数签发gate。

修复范围：只在明确存在gen_kwargs键、冻结配置为空字符串且provenance覆盖为空字典时，将显式null视作无覆盖。缺键、非空覆盖或参数漂移仍拒绝。新增负例与真实源码证据，使用独立工具快照运行原生finalize-run（0次模型请求），不改旧工具、原始结果、样本、契约或推理代码。最终只有完整验证/issue/check通过才解除阻塞。

原始UUID：dc6f2cb3bd654590856c00e21b25b368。外部路径和SHA详见state.accuracy_incidents[diag-005]。

准备独立tools-reference-v3-diag005，仅acceptance.py改变（旧0dd9d08535ee487f07cea576c7e3d33133e2a6d97f7dcd695f0af4ac43a08eb7，新ad37a18b3278b4f9a20588cc47f8d621a4e5bd37ea2ac84eef0f40a11cedd88d）。54项精度工具测试通过，含null/空字典正例及缺键、错误类型、非空覆盖负例。已保存恢复脚本与bundle SHA于state，先核验当前同一进程/13文件SHA，原生finalize/issue/check，无模型请求；旧失败回执保持不变。

2026-10-27 22:28:30UTC完整参考精度通过：hy4_gpqa_reference198题exact_match,none=187/198=94.444444%，阈值90%不变。diag005仅修复评测器空gen_kwargs序列化null与{}的适配；原始结果/样本及冻结代码不变，0新模型请求。原生finalize/issue/check全部rc0，gate SHA94f3c5f64bf4c0b3131e1d81becabd835065f5e4cb430966c6928efbf53a6209，run-record SHAae6f5a8c896daf21b75f00063a53d0d8ddebc86f6e42c14fc029fe849634754d，绑定eng001s-frozen-001 instance449a07cf。完整证据及恢复回执在state；这是组合精度通过，非各点单独分数或四场景性能完成。

本地scripts/validate-local --code通过（265 tests，3 skips）；全仓--records未通过，失败来自其他模型及旧HY4迁移案例的已有产物目录规则，当前20261027案例失败为0。本任务不改动无关案例；git diff --check通过。
