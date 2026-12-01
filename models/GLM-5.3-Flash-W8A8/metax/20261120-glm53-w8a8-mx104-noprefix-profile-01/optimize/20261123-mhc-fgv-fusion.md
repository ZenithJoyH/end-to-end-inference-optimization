# mHC 融合：改用 FlagGems-vllm 既有融合算子（2026-11-23，mx-125）

## 先回答：FGV 是否已有同类融合算子——有，不需要新写 kernel

`flaggems_vllm` 已包含完整 mHC 融合实现（Triton，平台无关）：

| 文件 | 内容 |
|---|---|
| `ops/mhc/mhc_pre.py` | `mhc_pre`：自带 Triton GEMM + 单 kernel 完成 sqrsum/norm/mix/sinkhorn/weighted-sum（内部 `mhc_pre_mm_fuse_kernel`、`mhc_pre_sinkhorn_fuse_kernel`） |
| `ops/mhc/mhc_post.py` | `mhc_post`：`out[n,i,h] = post[n,i]*x[n,h] + sum_j comb[n,j,i]*residual[n,j,h]`，v3 autotune |
| `ops/mhc/hc_split_sinkhorn.py` | Sinkhorn 单独融合 kernel |
| `ops/mhc/hc_head_fused_kernel.py`、`mhc_bwd.py` | 头部融合 / 反向 |
| `ops/mhc_with_norm.py` | `mhc_rms_norm`、`mhc_pre_with_norm`、**`mhc_fused_post_pre_with_norm`**（post+pre+norm 一步到位） |

另外 FlagGems 侧还有 `flag_gems/fused/mhc/*` 与 `flag_gems/pt2/mhc.py`（torch.compile 接入），Kunlunxin 后端有自己副本；vLLM 上游对应的是 `mhc_pre_tilelang` / `mhc_fused_post_pre_tilelang`（CUDA）。

→ 因此这属于 **operator/replace**（接入已有更优实现），而不是 operator/improve（新写 kernel）。本来自拟的 Triton 原型因此作废，只用于交叉参考。

## 算子级验证（MetaX C550，真机）

对照 vLLM 原生 `mhc_post_torch` + `mhc_pre_torch` + `ir.ops.rms_norm`，随机输入（hc_mult=4, hidden=4096, sinkhorn_repeat=20）：

| M | 参考路径 | FGV 路径 | 加速 | res_cur 相对误差 | lin_norm 相对误差 |
|---|---|---|---|---|---|
| 8 | 2.105 ms | 0.241 ms | **8.75x** | 4.2e-3 | 6.2e-3 |
| 512 | 2.308 ms | 0.256 ms | **9.02x** | 6.4e-3 | 1.1e-2 |
| 1541 | 4.232 ms | 0.500 ms | **8.47x** | 5.6e-3 | 1.0e-2 |

（`mix_layout` 默认 TRANSPOSED 与 vLLM 语义一致；`MixLayout.NORMAL` 不存在。）

## 接入 Plugin

改动 `vllm_fl/models/glm5next_mhc_norm.py`（原文件备份 `.py.bak-fgv`）：
- `MHCPreOp.forward_oot` → `flaggems_vllm.ops.mhc_with_norm.mhc_pre_with_norm(...)`
- `MHCFusedPostPreOp.forward_oot` → `mhc_fused_post_pre_with_norm(...)`
- 保留 `_native_then_norm` 作为异常回退；开关 `VLLM_FL_MHC_FUSED=0` 可退回原实现做 A/B。
- 参数绑定沿用 `inspect.signature(self.forward_native).bind(...)`，与既有 OOT 补丁风格一致。

## 端到端结果（I512/O8/C8/N8，无 profiler）

| seed | 原实现（torch mHC） | FGV 融合 mHC | 提升 |
|---|---|---|---|
| 42（首轮冷） | 30.07 s | 44.57 s（含编译） | - |
| 43 | 7.20 s | **2.95 s** | 2.4x |
| 44 | 7.55 s | **2.62 s** | 2.9x |
| 45 | 7.22 s | **3.06 s** | 2.4x |
| 46 | 7.52 s | **2.55 s** | 2.9x |
| 47 | 7.18 s | **3.00 s** | 2.4x |
| 48 | 7.48 s | **2.58 s** | 2.9x |

Mean TTFT：5.36–5.70 s → **1.77–2.27 s（约 2.6x）**；Mean TPOT：253 ms → **106-108 ms（约 2.4x）**。

## 输出健康检查

两条 greedy chat 请求输出与改动前**逐字相同**（长度 204 / 206，BAD=False），说明替换未改变语义。

## 结论与边界

1. 直接把 plugin 的 mHC OOT 路径接到 FGV 融合算子，端到端约 **2.4-2.9x**（TTFT 2.6x，TPOT 2.4x），且复用现成实现、无新 kernel 维护成本；
2. 数值上属同构实现（bf16 + 不同累加次序），随机输入相对误差 1e-3~1e-2 量级；**仍需正式精度评测**（如 GPQA 198 题）才能算通过；
3. 需要把该改动写入 plugin 记录与 patch，并验证非目标模型（无 mHC 的模型）不受影响、`VLLM_FL_MHC_FUSED=0` 回退可用。

## 证据
- 算子验证脚本：`14-mhc/validate_fgv.py`（输出见运行日志）
- 接入脚本：`14-mhc/patch_plugin.py`；备份：`/opt/vllm-plugin-FL/vllm_fl/models/glm5next_mhc_norm.py.bak-fgv`
- 每轮原始输出：`13-verify/rounds-G1.txt`
