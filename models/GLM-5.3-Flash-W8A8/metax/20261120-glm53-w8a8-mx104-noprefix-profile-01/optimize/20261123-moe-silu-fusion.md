# MoE 激活融合：SiluAndMulWithClamp -> FlagGems-vllm（2026-11-23，mx-125）

## 背景
融合后 py-spy 稳态画像里 MoE 占 28.3%，其中 SiluAndMulWithClamp.forward_native 占 7.74%（eager：两次 clamp + sigmoid + mul 多颗小 kernel）。

## 现成实现（复用优先）
- vLLM 的 SiluAndMulWithClamp 只有 CUDA 自定义算子路径，OOT 平台回退 forward_native；
- flaggems_vllm.ops.silu_and_mul_with_clamp(x, y, limit) 已实现同样语义（gate=min(x,limit)、up=clamp(y,-limit,limit)、out=gate*sigmoid(gate)*up），单颗 Triton kernel，且已在顶层导出；
- 因此属 operator/replace，加一个 OOT 注册即可，不写新 kernel。

## 改动
新增 vllm_fl/models/silu_and_mul_oot.py：
- forward_oot(x)：alpha==1.0 且 beta==0.0 时切分 gate=x[..., :d]、up=x[..., d:] 调 flaggems_vllm.silu_and_mul_with_clamp(gate, up, swiglu_limit)；非默认 alpha/beta 回退 forward_native；
- apply_silu_and_mul_oot_patch() 通过 CustomOp.register_oot(name='SiluAndMulWithClamp') 注册，并在 vllm_fl/__init__.py 的 OOT 补丁区调用（原文件备份 .py.bak-silu）。

## 算子级验证（真机）

| M | D | 与 native 最大相对误差 | native | FGV | 加速 |
|---|---|---|---|---|---|
| 8 | 4096 | 3.6e-3 | 0.0616 ms | 0.0704 ms | 0.88x |
| 512 | 4096 | 5.2e-3 | 0.0737 ms | 0.0729 ms | 1.01x |
| 1541 | 4096 | 5.0e-3 | 0.1529 ms | 0.0692 ms | 2.21x |
| 2048 | 4096 | 5.0e-3 | 0.1891 ms | 0.0704 ms | 2.68x |

（bf16 舍入差异，非 bitwise；小 M 略慢，MoE 实际 M = tokens x topk 属大 M 区间。）

## 端到端（I512/O8/C8/N8，无 profiler，预热 3 轮后取 7 轮）

| 指标 | 改前 | + silu 融合 |
|---|---|---|
| 墙钟（稳态中位） | 2.78 s | 2.05 s（约 -26%） |
| 墙钟范围 | 2.35-2.94 s | 1.96-2.48 s |
| Mean TPOT | 98.5-100.6 ms | 87.3-89.7 ms（约 -11%） |

输出健康检查：两条 greedy 输出与改前逐字相同（204/206，BAD=False）。

## 备注
- 首轮仍有约 10.7 s 冷启动（shape 覆盖不全），与本改动无关；
- 累计：43.65 s -> 2.05 s（约 21x），TPOT 253 -> 88 ms；
- 仍需一次正式精度评测（GPQA）锁定 mHC / causal-fill / silu 三处替换的正确性。

## 证据
- 模块：vllm_fl/models/silu_and_mul_oot.py（staged 17-moe/silu_and_mul_oot.py）
- 安装脚本：17-moe/install.py；数值测试：17-moe/test_silu2.py
- 备份：vllm_fl/__init__.py.bak-silu