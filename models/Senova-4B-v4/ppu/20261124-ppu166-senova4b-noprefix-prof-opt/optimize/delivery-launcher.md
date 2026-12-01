# start-model-opt.sh（优化版服务启动脚本，2026-11-25 已简化为定稿版）

放置位置（用户指定根目录）：`/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/start-model-opt.sh`
（同时留档于本案例 `08-delivery/start-model-opt.sh`）

- 原冻结适配脚本 `start-model.sh` **未改动**（sha256 `c877e479…`，仍为适配/验收基线）。
- 新脚本 sha256 `3fd2149e4d1a31f5fbc9c1fae73cc88036f90cd8f70dd56e2aa3020682a290ca`。

> 2026-11-25 更新：脚本已简化为 26 行定稿版（见文件末尾“简化版”一节），固定 prefix cache off，
> 不再提供 `--performance` 双模式；sha256 `65313775…`。此前 49e31a28… 版本仅留档于远端证据目录。

## 与冻结脚本的唯一差别

`export USE_FLAGGEMS=0`（关闭 FlagGems ATen 替换层，GEMM/pointwise 走 PPU vendor/native）。
其余全部一致：模型路径、端口 18081、TP1、bf16、max_model_len 262144、max-num-seqs 256、
gpu-memory-utilization 0.95、cudagraph FULL_AND_PIECEWISE、USE_FLAGTUNE=0、
`--performance` 才关闭 prefix caching（默认开启，保持原语义）。

## 用法

```bash
cd /mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4
./start-model-opt.sh                # prefix cache 开启（常规/精度/交付）
./start-model-opt.sh --performance  # prefix cache 关闭（本案例所有性能数字均为此模式）
```

端口被占用时脚本拒绝启动（exit 3），不会杀已有进程；可用 `PORT`、`CUDA_VISIBLE_DEVICES`、
`SERVED_NAME` 覆盖默认值（18081 / 10 / senova-4b-v4）。

## 冒烟验证（2026-11-24 18:10–18:16，独立优化容器，PORT=18201 / PPU11 覆盖）

- argv 与冻结脚本一致，仅多 `--no-enable-prefix-caching`（因传了 `--performance`）：
  `--model …/Senova-4B-v4 --served-model-name senova-4b-v4 --host 0.0.0.0 --port 18201
  --dtype bfloat16 --tensor-parallel-size 1 --max-model-len 262144 --max-num-seqs 256
  --gpu-memory-utilization 0.95 --compilation-config {"cudagraph_mode":"FULL_AND_PIECEWISE"}
  --no-enable-prefix-caching`
- 启动约 2.5 min（容器已有 kernel 缓存），`/v1/models` 正常；日志见 `smoke-service.log`。
- 2 轮基准（1024/1024，C64，N128，128/128 成功）：
  **3.243 / 3.241 req/s，3321 / 3319 out tok/s，mean TTFT 2067 / 2192 ms，
  mean TPOT 17.25 / 17.14 ms**，与记录中的 c1 结论（3.240 req/s / 3318 tok/s /
  2079 ms / 17.25 ms）一致。
- 冒烟后已停止该实例；源适配容器 18081 服务未受影响（health=200）。

## 未采纳的方向（不要重新打开，除非有新证据）

- M=64 GEMM split-K/stream-K：vendor 已在读 roof 68%，Triton 仅 2 个 shape 微胜，E2E 收益低于噪声。
- GDN decode update 路径（`VLLM_ENABLE_FLA_PACKED_RECURRENT_DECODE=0`）：TPOT +6.3%。
- `max-num-batched-tokens 16384`：吞吐不变、TTFT +31%。

## 待办（交付前）

- 正式 accuracy gate 仍未跑（容器 `lm_eval` 依赖栈互斥：datasets 4.8.5 vs lm_eval<4、
  numpy 1.26.4 vs pyarrow≥2，源容器同样存在）；当前精度守护为正式验收样本重放
  （GPQA 0.4242 ≥ 0.40、MMLU 0.6800 ≥ 0.55，基线重放精确复现正式分数）。

## 简化版（2026-11-25，当前交付）

- 定稿脚本：sha256 `65313775dbf6064408eee595ad90cddfd65ca4580eb7a7aeaf282e8255ab4bde`，26 行；
  仅保留 MODEL/端口、3 个必要环境变量（CUDA_VISIBLE_DEVICES / USE_FLAGTUNE /
  VLLM_FL_FLAGOS_BLACKLIST）、1 行端口保护、以及 vllm 启动参数（含 --no-enable-prefix-caching）。
- 删除了长注释、--performance 参数解析、SERVED_NAME 变量等；行为与 BL-GM 配置一致。
- 冒烟（PORT=18201/CUDA11 覆盖）：3.192/3.215 req/s、mean TPOT 17.22/16.95 ms，与记录一致；
  实例已停止，源服务 health=200。
