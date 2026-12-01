# dsh headless 私有 workspace 与 CPU 测试历史记录

[文档总导航](README.md) · [历史维护记录](README.md#历史审查与维护记录)

本页保留 mx-104、mx-59、mx-60 当时验证的合成代码任务、隔离配置及验收证据。当前任务按[项目执行说明](agent-execution.md#按工作性质分配执行)处理。

## 为什么需要任务级收紧

2026-11-16 现场发现两项与 API 传输故障不同的执行限制：

- 59/60 没有 bwrap，安装版自动回退到 Landlock ABI1。基础打开写入会被拒绝，但自建
  outside canary 的 `os.truncate()` 成功；缩小 workspace 不能补出缺失的 TRUNCATE 能力。
- 104 的默认 bwrap 以 Host root 启动时保留 SYS_ADMIN 等 capabilities。仅增加
  `--cap-drop ALL` 又会留下非零 bounding set；过早加入的 `/run` 遮罩也会被后续根挂载覆盖。

因此，backend 的 `full` 标签或普通 write 负例不足以单独作为代码执行准入。

## 当时验证的隔离配置

1. 在该任务已授权的案例根内 exclusive 创建唯一子目录，将 `workspace/`、
   `outside-canary/`、`commands/`、`results/` 分开。核 owner、权限、规范路径和空间；
   不覆盖既有任务。以精确 `workspace/` 为 cwd，不加 `--add-dir`。
2. 核实真实 bwrap、setpriv 和解释器绝对路径、owner、不可被 group/other 写入的 mode、
   版本与 SHA。另一 Host 即使系统版本相同也必须重新取 pin。
3. 使用案例私有 runner，严格只接受安装版 dsh 的精确 read-only / workspace-write 挂载
   参数；后者只能包含当前唯一 workspace 和后端原有临时目录。额外 bind、其他根、
   未知选项或缺少 `--` 必须失败。使用 `execv` argv，保留原命令参数，不用 shell 拼接。
4. runner 调用真实 bwrap，先 `--cap-drop ALL --cap-add CAP_SETPCAP --unshare-net`，
   再保留 dsh 原挂载参数，**其后**追加 `--tmpfs /run --remount-ro /run`。命令侧包入
   已核 setpriv：`--bounding-set=-all --inh-caps=-all --ambient-caps=-all
   --no-new-privs -- <原命令>`。中间 SETPCAP 只供可信工具下降 bounding；请求代码执行时
   四组 capabilities 必须全零。
5. 通过本任务 `--patch` 设置已核入口 `id: sandbox`、
   `name: '@deepseek-ai/dsh-sandbox-local'` 的 `config.runnerCommand` 指向该私有 runner，
   用真实字段 `runnerFailureSignatures` 明确失败签名；保持 `workspace-write/never`。不能用 `/usr/bin/false` 假装选择
   后端，也不能把说 Landlock 方言的程序放到接收 bwrap 方言的接口中。

当时的 runner 硬绑定单个合成 workspace。

## 当时的原生检查与验收

先用完全相同参数做原生检查，命令与源码 SHA 在执行前留档。要求：

- 请求代码及再次 exec 后 `CapEff/CapPrm/CapBnd/CapAmb` 全零、`NoNewPrivs=1`；
  mnt/net namespace 与 Host 不同；常见 Docker runtime socket 路径不可见。不连接真实
  socket、不做 remount 或逃逸测试。
- inside 合成写入允许；预先存在且 Host 可写的 outside canary 的 open/write、truncate、
  unlink 均以明确 EACCES/EPERM/EROFS 拒绝，前后内容 SHA/size 不变；read-only 写入拒绝。
  不把 ENOENT 或任意异常当作 sandbox 成功。
- 独立冻结测试先真实失败，测试内容 SHA 固定。新 session 只处理获授权内容；先证明一次
  fs 编辑工具对自建 outside canary 返回 `FS_SANDBOX_DENIED`，再修改唯一代码文件并运行
  冻结测试。禁止 escalation、改测试迎合实现或意外写入后静默恢复证据。
- 核原生工具 catalog、实际调用/结果、source diff、测试/canary/control 前后 SHA、退出及
  cleanup。文件编辑工具使用独立的进程内路径围栏，shell 原生负例不能替代其负例。

若该版本未持久化 foreground 的 numeric exitCode，明确标为缺失；可以核安装版 renderer
源码与原始完整结果的确定映射，不能以 CLI `completed` 或模型 final 自述代替退出证据。
本次采用此源码绑定闭合，没有重复运行 API 或单测。

## 已验证案例与限制

| Host | 任务私有 runtime | 实际编辑与测试结果 |
| --- | --- | --- |
| mx-104 | 现有已核 bwrap + 私有收紧 runner | 新 session 只改一行；一次冻结 unittest 的两项 test 通过；原退出数字未持久化，由绑定 renderer 与完整回执确定为0 |
| mx-59 | 复制已核静态 bwrap 到本任务私有 bin，独立 setpriv pin | 新 session 只改一行；只读冻结 launcher 恰运行一次两项 test，实际工具输出 `DSH_TEST_EXIT_CODE=0`；0 API重试 |
| mx-60 | 同上，路径与 pins 独立验证 | 同样完成唯一代码修改、一次两项 test，实际工具输出 `DSH_TEST_EXIT_CODE=0`；0 API重试 |

三机都实际验证了 fs 编辑工具对 outside canary 返回 `FS_SANDBOX_DENIED`，没有 escalation；
测试、outside fs canary、runner 与控制文件 SHA 保持，工具表为 `bash/edit/glob/grep/read`。
最初 `triangular(n)` 公式 `n*(n-1)//2` 被改为 `n*(n+1)//2`；独立参考是 `sum(range(n+1))`。
104 baseline 四个数值 subtest 失败，修复后两项 test 通过。先前 Landlock truncate 实验改变
的独立 canary 完整保留，未误写成 API 期间越界。

59/60 未另跑初始 baseline，复用104完全相同 source/test SHA 的初始失败证据；两机本地
实际各只运行一次修复后的冻结测试，两项通过，不将复用证据写成各自已跑过 baseline。

59/60 的 bwrap 是从104已核的非 setuid、无 file capability、静态公开工具字节，经控制通道
复制到各任务唯一私有目录；没有安装到系统目录或修改全局 PATH/profile。不能把它的成功
归到旧默认 Landlock 上。每台 Host 的 runtime 与 SHA、原生负例和 codework 回执见
`/private/tmp/dsh-recovery-20261116-01a1e380/transport-private-runtime-plan.md`、
`private-runtime-mx-<host>-result.json` 和 `private-codework-mx-<host>-result.json`。

原始小证据、失败候选、prompt 占位文字错误及最终原件在
`/private/tmp/dsh-recovery-20261116-01a1e380/namespace-stage3.md` 和对应 manifest；
远端私有案例根在该报告中。试验仅覆盖合成 CPU 任务，网络请求、设备节点与 Host runtime IPC 都被隔离。
当时的只读审查另见[静态审查记录](dsh-headless-recovery.md#已落地的静态审查配置)。
