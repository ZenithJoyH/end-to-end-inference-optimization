# 冻结候选回退说明（未执行）

当前Cfinal准确状态/停止：

```text
/usr/bin/python3 /public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt003-20261117T140639Z/commands/opt003-service-control-final.py status --role candidate-final
/usr/bin/python3 /public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt003-20261117T140639Z/commands/opt003-service-control-final.py stop --role candidate-final
```

该守卫只针对本次保存identity的实例；停止不删除容器、代码、权重或其它进程。

回到优化容器内baseline时，在新的唯一实例记录中沿相同8卡/端口/lease门禁选择 `/opt/h3-nongemm/base` Plugin与原latestaf FGV，配置 `/opt/h3-nongemm/configs/baseline-safe.json`（SHA5121fc6e3841c56d2391905f03f53d0914a32265a7a86ad9affa00ecf76a9c93）。保持原生argv的模型/TP4SP2/text8/eager/端口等参数，用新的log/cache/identity；本次已存在的baseline/revert目录不覆写。

恢复原适配容器服务时，先准确停止优化服务并确认8卡可用，再使用既有来源身份守卫入口：

```text
/usr/bin/python3 /public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/commands/perf001-source-lifecycle-v2.py restore --authorize-runid perf001-20261117T120706Z
```

原恢复命令会核原容器/init、代码/配置、设备与已有进程；不复用本次16:15性能deadline。本文仅归档回退入口，健康Cfinal保持运行，没有执行回退或新增请求。
