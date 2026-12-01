# 冻结候选的服务操作与日后复用

本轮优化容器：`minimaxH3-gems-20261117`（仅mx-104）。原`minimaxH3`容器/init保留，原服务已按用户授权停止。

最终候选通过**进程级PYTHONPATH**选用：

- Plugin：`/opt/h3-nongemm/opt003/integration-batch-001`
- FGV源码：`/opt/h3-nongemm/opt003/FGV-batch-001/src`
- 配置：`/opt/h3-nongemm/opt003/configs/batch-001-candidate.json`，SHA256 `ba44f45fdd4a0e5084693b247026ae4dac4925b88047516d21b364666c0443a5`

默认editable仍指向`integration-safe`和原latestaf FGV。后续重启须继续显式指定上述两个私有导入目录与该配置。该候选保留原Linear/GEMM与vendor attention；启用精确域SiLU及Q/K norm→RoPE，域外走原路径。

## 本次独立最终实例

命令前缀（Host侧）：

`/usr/bin/python3 /public-flash/jinghao/minimaxH3/20261117-h3-mx104-non-gemm-gems/results/opt003-20261117T140639Z/commands/opt003-service-control-final.py`

状态：在前缀后加 `status --role candidate-final`。

准确停止：在前缀后加 `stop --role candidate-final`。它按本实例保存的PID/startticks/argv/cgroup核身份，保留容器/init、源码、权重与其它工作负载。

本次启动由`commands/int003-finalize-candidate.py`完成：R完整验收→精确停R→新candidate-final→一条非测量smoke。它是本次一次性控制，不能重复用来创建未来实例；已有目录不覆盖。

最终实例原件目录：`.../results/opt003-20261117T140639Z/perf-batch-001/candidate-final/`。原测量实例仍为同父目录的`baseline/`、`candidate/`、`revert/`，原18轮归属保持。candidate-final的smoke不参与三测统计。

## 日后重启入口设计（无本次16:15期限依赖）

在新的唯一实例记录中重新核容器身份/源码manifest/config SHA、原服务状态、已有实例PID身份、8卡独占与显存、18000/18001端口及资源lease；通过后使用下面固定原生argv。新实例应另存log、launch、identity与新cache根，并复用准确身份stop/status守卫。此说明给出可复用profile，不新增通用launcher，也不让本次v5 deadline成为未来启动接口。

容器内工作目录：`/public-flash/jinghao/minimaxH3`。

必要的显式非敏感绑定：`PYTHONPATH=/opt/h3-nongemm/opt003/integration-batch-001:/opt/h3-nongemm/opt003/FGV-batch-001/src`，`PLATFORM=flagos`，`DTYPE=BF16`，`LIGHTX2V_FL_GLOBAL_GEMS=0`，`LIGHTX2V_FL_DISABLE_FLAGCX=1`，`CUDA_VISIBLE_DEVICES=0,1,2,3,4,5,6,7`，`MACA_VISIBLE_DEVICES=0,1,2,3,4,5,6,7`，`TORCH_ALLOW_TF32_CUBLAS_OVERRIDE=1`。SDK相关白名单保持本轮冻结profile；不读取或复制其它环境变量。使用新的实例私有`FLAGGEMS_CACHE_DIR`和`TRITON_CACHE_DIR`。

固定原生argv：

```text
/opt/conda/bin/python -m torch.distributed.run --standalone --nproc-per-node=8 --module lightx2v_fl.server.minimax_h3 --model_path /public-flash/models/MiniMax-H3 --model_cls minimax_h3 --model-variant fl2av --config_json /opt/h3-nongemm/opt003/configs/batch-001-candidate.json --max_queue_size 1 --host 0.0.0.0 --port 18000 --metric_port 18001
```

原SDK/依赖、硬件、权重和tokenizer保持冻结。任何新实例都要取得自己的实际identity后才能准确停止，不能把旧candidate-final的PID记录重标为新进程。上述命令设计不包含任何生成请求或性能重测。

本轮仅固定诊断负载的无profiler测量与完整媒体解码sanity；正式媒体质量、生产晋级尚未验证。
