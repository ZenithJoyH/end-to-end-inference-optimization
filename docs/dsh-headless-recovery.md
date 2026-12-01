# dsh headless 恢复历史记录

[文档总导航](README.md) · [历史维护记录](README.md#历史审查与维护记录)

本页保留 2026-11-16 至 17 日的诊断、试验和产物索引。自 2026-11-19 起，当前派发与中断处理以[项目执行说明](agent-execution.md#按工作性质分配执行)为准。

## 已核实的故障

| 范围 | 证据与原因 | 当时处理 |
| --- | --- | --- |
| mx-59 / mx-60 FP8 | 持久 session 中有真实 `llm/retry` / `llm/retry-started`；最终失败 step 已耗尽默认 5 次 `TRANSPORT` 重试。错误是 `terminated: other side closed (UND_ERR_SOCKET)`。SSH正常，具体关闭连接的是服务端、代理还是网络中间层仍未知 | 最终使用仅 read/search 工具的 overlay 读取纯测试文字，分别 7.24 / 7.64 秒通过，实际工具表恰为 glob/grep/read，0重试、真实读取无错误。原先 checksum 带目录参数的 exit1 和 Landlock partial 警告保留；任意执行、写入及长期传输稳定性未通过本次验收 |
| mx-104 | 当时核实有 dsh 入口；默认 bwrap 隔离 PID namespace、重建 `/proc` 和最小 `/dev`，沙箱内进程与设备视图不能当作真实 Host 全貌 | 新固定只读任务 13.93 秒完成；代码编辑/CPU测试仅使用下述已验收收紧 runner。真实 Host PID、设备占用及生命周期核验保留真实 Host 执行层 |
| mx-117 / mx-118 相关任务 | 117 一次静态审查违反禁止推理导入约束，被主控 SIGINT；另一次原子写入所需父目录不在 writable roots，被拒绝。当时两机入口均存在；不是同一种 socket 崩溃 | 117 新任务使用仅 `glob` / `grep` / `read` 的 overlay，原生请求工具表及真实读取回执已验证，9.09 秒完成。118未执行动态复测；额外写入与执行能力未授予 |
| mx-57 MiniMax | 本地摘要记录两次 `UND_ERR_SOCKET` 后回退；本轮未取得原始 CAP session，也未连接当前项目 inventory 中不存在的 mx-57 | 本轮未确认 57 恢复，59/60 的试验仅覆盖各自机器 |

当时检查的入口版本为 `0.2.2-rc.1`。

### 继续排查：代码执行准入

2026-11-16 续阶段原生检查发现：mx-104 默认 bwrap 在 root 下继承了 payload 的 capability（含 `CAP_SYS_ADMIN`），虽然 probe 标记 full、mount namespace 独立且 `NoNewPrivs=1`。旧固定 CPU 读取成功不能批准任意代码执行；原方案在 capability guard 停止，失败原件保留。

随后使用任务私有、真实 bwrap + setpriv 的收紧 runner：严格保留唯一 workspace，代码执行时 capabilities 清零、`NoNewPrivs=1`，独立 network namespace，并在根挂载之后将 `/run` 隐藏为只读空目录。104 已通过原生正负例，且实际 dsh 完成一次合成代码修复、目录外 fs-edit 拒绝和一次冻结 CPU 单测通过；测试、canary、runner 和控制文件 SHA 不变。详见 [代码与 CPU 测试恢复配方](dsh-headless-codework.md)。这没有启用 `danger-full-access` 或改变共享安装。

mx-59/60 没有安装 bwrap，选链回退到 Landlock ABI1；现场自建 canary 证明普通写入虽被拒绝，`os.truncate` 仍能截断目录外文件，不能靠缩小 workspace 补齐。两机已经在任务私有目录部署同一已核静态 bwrap（非 setuid、无 file capability），不改全局 PATH、profile 或系统安装；原生 capabilities/读写/网络/socket 正负例通过。随后两机都实际完成唯一代码编辑、目录外 fs-edit 拒绝和一次冻结 CPU 单测，真实工具输出 `DSH_TEST_EXIT_CODE=0`；仅源文件一行改变，冻结测试、canary 和控制文件保持。不能把新私有 runner 的资格转写为旧默认 Landlock 已修复。

### API 断流的进一步诊断

当时使用 `scripts/dsh/transport-diag.cjs` 记录请求阶段、相对耗时、HTTP 状态、进程内 socket 序号及错误码。5 项 mock 与原生 loopback 对照均通过。一次合成任务发出 3 个 HTTP/1.1 请求，均返回 HTTP 200，重试 0 次，未复现历史断流。该脚本和测试已从当前项目移除。

现场 Node24/SDK 对照中，响应头前断开得到 `fetch failed` 变体，HTTP200后响应体中断精确复现历史 `terminated: other side closed (UND_ERR_SOCKET)`。这支持“响应体传输中断”的推断，不能唯一定位网关、上游或中间网络。合法 SSE `[DONE]` 后 SDK 主动取消 body 也会产生底层 `request:error`，所以必须结合最终任务/重试/工具证据，不能把所有此事件当作断流。网络根治仍未证实。

## 已落地的静态审查配置

当时使用 `scripts/templates/dsh-static-review.patch.yml`，共享 profile 保持原状。117、59、60 的原生工具表均仅包含 `glob`、`grep`、`read`，各有一次实际读取成功回执。grep/glob 的任务行为未在本次动态冒烟中逐项测试。该模板已从当前项目移除。

- Overlay SHA256 为 `f538c9dd3222071ce93451906b35d31265799178e1dab3547a227000c654c80a`。
- mx-117 的 session 为 `session-9e5cbcee-9451-45c2-a317-f78942edb2ba`。
- 原生持久日志 SHA256 为 `823b7cf68bcdcfec5c0704642e47eddcde97f5e4478ee7275f47da23a6fc0e12`。原始事件和脱敏回执见下方产物目录。

当时使用 `--patch /dev/stdin` 传入 overlay，任务作为位置参数。内部文件内容的外部 provider 测试曾被自动审批拒绝，未启动。59/60 最终使用本次生成的两行测试文字完成动态验证。

2026-11-17 曾更新本项目的静态审查和执行器权限约定。该约定已于 2026-11-19 从项目规则移除。

## 当时拒绝的修复

- 没有证据支持增加传输重试次数；现有重试机制已生效。
- 不用 `danger-full-access` 或关闭沙箱恢复 Host 视图。
- mx-104 已安装 Landlock 探测结果是 `partially enforced (older ABI)`，不能充当 full enforcement 的等价替代；59/60 实际工具输出同样存在 partial 警告。外层 stderr 为空不代表工具内部没有警告或非零退出。
- `sandbox-local.runnerCommand` 是自定义 runner 接口，不是 backend selector；填 `/usr/bin/false` 或直接填 Landlock 程序不会形成安全的自动回退。
- 不为原子替换方便而放开整个 `/public-flash`。授权额外父目录前须考虑目录内其他文件的技术可写范围；优先生成补丁后受控应用。

## 证据与边界

本次控制与原始产物根：`/private/tmp/dsh-recovery-20261116-01a1e380/`，含 `task.md`、`local-evidence.md`、`namespace.md`、`transport.md`、`independent-criteria.md` 和各次 smoke 事件/回执。104 事件 SHA256：`39e5e7a10c6f3d2b9c6d37d1f33ddd7133b6d2e82476a032e41ec942bac18312`。59/60 事件和持久 session 的准确路径及 SHA 见 transport 报告。

本次未修改远端共享安装、profile、模型源码或服务，未启动模型/GPU工作。短 smoke 不能证明长期稳定性。

官方同版本参考：[重试契约](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.1/packages/llm/llm-retry/README.md)、[headless JSON 投影](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.1/packages/bundle/headless/src/json-stream.ts)、[任务级 CLI overlay](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.1/apps/cli/README.md)。现场安装与原始回执优先于文档。
