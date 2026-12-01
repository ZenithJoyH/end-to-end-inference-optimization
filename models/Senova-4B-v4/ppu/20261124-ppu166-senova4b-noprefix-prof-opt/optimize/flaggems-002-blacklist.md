# flaggems-002 — 用窄黑名单替代 USE_FLAGGEMS=0（FlagGems 部分算子关闭）

状态：`retained_candidate`（替代 c1 的全量关闭）。日期：2026-11-24。
远端记录：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/07-opt-20261124-noprefix-prof-opt/09-flaggems-blacklist/

## 1. 动机

c1 用 `USE_FLAGGEMS=0` 关闭了**全部** FlagGems ATen 替换（含 rms_norm/rotary/silu 等无害算子），
改动面过宽。本轮验证：能否用 `VLLM_FL_FLAGOS_BLACKLIST`（plugin → `flag_gems.enable(unused=...)`，
即只在 ATen 注册层排除指定算子）取得接近的收益，同时保留其余 FlagGems 算子。

## 2. 机制核实

- 本容器 plugin（vllm-plugin-FL 0.5.0-dev @ f0e89ad）**确实把黑名单应用到 FlagGems ATen 注册层**：
  `vllm_fl/worker/runtime.py` 中 `flag_gems.enable(unused=blacklist)`（非 AMD 路径）。
- 实测生效：黑名单启动后 `/tmp/flaggems_enable_oplist.txt` 记录的实际使用算子从 61 项降到
  36 项，被禁的 `to_copy`/`mul`/`add`/`pow`/`copy_` 等从运行记录中消失。
- 因此本容器的黑名单是有效的 ATen 级排除（BGE 案例曾因旧版 plugin 只在 dispatch 层生效而需要
  额外 patch；本版本不需要）。

## 3. 配置扫描（同窗口 A/B，1024/1024 C64 N128，prefix cache off，128/128 成功）

| 配置 | 黑名单内容 | req/s | mean TTFT | mean TPOT | 结论 |
|---|---|---:|---:|---:|---|
| 基线（默认 FlagGems） | — | 3.146 | 2400 ms | 17.52 ms | anchor |
| BL-A | rms_norm,rotary_embedding,silu_and_mul,gelu_and_mul | 3.11–3.13 | 2451–2594 | 17.4–17.7 | 无效（OOT 算子非瓶颈） |
| BL-B | 点/拷贝类 26 项（to_copy,cat,mul,add,pow,zeros,copy_,index_put_,…） | 3.156 | 2069–2234 | 17.63 | 无收益 |
| BL-C | BL-B + embedding/gather/argmax/topk/masked_fill/where… | **1.690** | 2128 | **34.88** | **严重退化**（这些算子必须留在 FlagGems/dispatch 路径） |
| BL-D | 60 项（除 attention/embedding/sampling 外几乎全部，含点/拷贝类） | 3.156 | 2217–2231 | 17.63 | 无收益 |
| BL-G | **GEMM 家族**（mm,addmm,bmm,matmul,linear,*_out） | 3.213 | 2342–2541 | 16.96–17.13 | **有效** |
| BL-FA | attention/embedding/gather/topk/argmax | 约 0.9 req/s 级 | — | — | 严重退化 |
| **BL-GM（保留）** | **GEMM 家族 + 顶层点/拷贝类**（20 项） | **3.217** | 2533 ms | **16.94 ms** | **retained** |
| 参考：c1（USE_FLAGGEMS=0） | 全关 | 3.239 | 2192 ms | 17.16 ms | 全关仍有优势 |

BL-GM 黑名单（最终值）：
```
mm,addmm,bmm,matmul,linear,mm_out,bmm_out,addmm_out,
to_copy,cat,mul,add,pow_scalar,zeros,zero_,copy_,clone,fill_scalar_,fill_tensor_,new_zeros,zeros_like
```

## 4. 机械归因（profile 对比，prefill 8K chunk）

| 配置 | prefill GEMM kernel | GEMM 时间 |
|---|---|---:|
| 基线 | `mm_kernel_ppu` ×1152 | 3602 ms |
| BL-D（点/拷贝类全关，GEMM 仍走 FlagGems） | `mm_kernel_ppu` ×1152 | 3602 ms（无变化） |
| c1（GEMM 也走 vendor） | vendor ACBLAS `gemm_ktype0…tile128x256x64` + `tile256x128x64` | 2432+1065=3497 ms，kernel 数 1152→512 |

→ 收益来源确认是 **GEMM 家族退出 FlagGems**（prefill GEMM 换到 vendor ACBLAS 的 tile 配置，
kernel 数减少 56%），与点/拷贝类黑名单无关（BL-B/BL-D 无收益正说明这一点）；点/拷贝类只贡献
decode 侧 TPOT 的少量改善（17.52→16.94 ms）。

## 5. 数值/精度守护（BL-GM，与源服务 18081 同权重同模板对比）

- chat 模板 greedy（`enable_thinking=false`，10 prompts × 16 tok）：**10/10 文本完全一致、
  所有位置 top-1 token 一致**，top-5 logprob 最大绝对差 **0.185**。
- 正式验收样本重放（GPQA diamond 198 + MMLU abstract_algebra 100）：
  基线重放 0.4293 / 0.6800（= 正式分数）；**BL-GM 为 GPQA 0.4242、MMLU 0.6800**
  （GPQA 198 题中 2 题答案改变，一致率 0.9899；MMLU 100/100 一致），
  均高于验收门槛 0.40 / 0.55。

## 6. 结论与交付

- **保留 BL-GM 窄黑名单**：吞吐 +2.3%（3.146→3.217）、mean TPOT -3.3%（17.52→16.94 ms）、
  p99 TTFT 略优（4603 vs 4665 ms）；代价是 mean TTFT +5.5%（2533 vs 2400 ms）。
- 与 c1 相比：吞吐低 0.7%、TTFT 高 341 ms，但**保留了 rms_norm/rotary/silu/gelu 等 Verify 为
  无害的 FlagGems 算子**，改动面显著收窄，符合"只关有害算子"的要求。
- 交付脚本已更新：`/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4/start-model-opt.sh`
  （sha256 `49e31a28…`；冻结 `start-model.sh` 仍未改动），冒烟实测 3.194 / 3.217 req/s、
  mean TPOT 17.22 / 16.95 ms，与记录一致。
- 不要使用：`USE_FLAGGEMS=0`（过宽）、黑名单含 embedding/gather/topk/argmax/flash-attention
  （吞吐掉到 0.9–1.7 req/s）、60+ 项全量黑名单（启动即 CUDA illegal memory access）。

## 7. 证据

- `09-flaggems-blacklist/svc-*/bench*/`：各配置 2–4 轮基准（BL-A/B/C/D/G/GM/FA、基线、c1 同窗口）
- `09-flaggems-blacklist/prefill-blD.txt`、`prefill-c1.txt`：profile 归因
- `09-flaggems-blacklist/blGM-chat-numeric.json`、`blGM-accuracy-replay.json`：数值/精度守护
- `09-flaggems-blacklist/smoke-launcher-v2/`：交付脚本冒烟基准
