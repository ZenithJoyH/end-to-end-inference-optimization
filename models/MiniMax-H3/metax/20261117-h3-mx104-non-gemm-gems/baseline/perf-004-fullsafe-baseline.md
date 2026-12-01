# opt004 完整Gems/FGV接入版父基线

父版本为integration002：`/opt/h3-nongemm/integration-safe`＋官方FGV af184e5＋Gems63d484c8c，配置29278a00…，所有原21策略值保持（其中失败SDPA/conv本来Torch，未重新启用）。此版本是用户本次要求优化的起点，原适配路径仅另列参照。

预算化恢复诊断：固定T20 redball/seed42、544×960/124frame/29step/24fps/C1/eager、TP4SP2/textTP8，1目标warm+1目标diagnostic、没有稳态measured；load300s/warm300s/diag360s、总probe900s，POST前Host单调时钟至首次completed/poll.2，所有样本保留。启动前free>=48GiB，无未知GPUworker/仅own目标容器；下次请求须GPUfree>=16GiB、HostAvail>=128GiB、queue0且可容纳完整timeout。不满足则停止追加并保留incomplete，不增轮制造稳定，不计算一条diag精确加速比。

合同SHA98162ba42ceb649cc25e963b46a530a6998b4d65af78563e0668d9366e867662，UTC02:55:16.742→03:10:16.742窗口。原生ready859849a0…exit0，源/target保护e081/148再匹配；真实parent配置/导入不是cache-only。实际唯一log为本轮`model-probe/fullsafe-parent/service.log`（O_EXCL），冻plan残留旧log字段被controller忽略，不改已冻字节。新结果待原生回收；正式质量未验。

B两轮完整原生终态：warm97.061006424秒、diagnostic73.207815131秒，均completed、124帧960×544/24fps及32k双声道完整CPU解码/有限性通过。同identity960796…、launchd82a…、sourceb3d543…及角色29278/fullsafe/FGVaf绑定，8rank×29step完整。diagnostic serveractive73.026439、maxrankpipeline70.175168、rank0去噪53.911295/VideoVAE14.945717/Audio.332769秒；同步嵌套wall区域不可相加。单diag不建立稳态CV/精确优化比，未复现历史三测递增也不能宣称长期稳定已证。
