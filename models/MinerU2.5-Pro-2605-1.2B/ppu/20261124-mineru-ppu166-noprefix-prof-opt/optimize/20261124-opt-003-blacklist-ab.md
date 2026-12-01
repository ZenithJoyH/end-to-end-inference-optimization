# opt-003：用黑名单只关掉“真正影响性能”的 FlagGems 算子 —— 8 页 C=4 A/B 结果（否决）

状态：**已否决（rejected）**。日期：2026-11-24。
建议来源：用户提出“只使用黑名单把真正影响性能的 FlagGems 算子关掉”。
结论：**按这个思路做，性能反而更差**；维持 [opt-001](20261124-opt-001-flaggems-scope.md) 的 whitelist 为最终版本。

## 1. 两档黑名单设置（函数名，FlagGems `enable(unused=[...])` 语义）

先核对 FlagGems 的注册机制：`enable(unused=...)` 接受的是**函数名**（如 `index`、`fill_scalar_`），
既不是 ATen 重载名也不是模块名。据此从 host 热点（profiling-03）取“影响最大的算子”构成精简黑名单：

- **bl-min（精确打击 10 个）**：
  `index,copy_,fill_scalar_,to_copy,zeros,arange,new_ones,embedding,gather,argmax`
  —— 对应 baseline 单步 host 前几名（`index` 0.769 ms/step、`copy_` 0.439、`_to_copy` 0.203、`fill_` 0.199 等）。
- **bl-max（几乎全关，留 GEMM）**：bl-min + `unbind,cat,stack,expand,unsqueeze,clone,lift_fresh,zero_,ones,zeros_like,mul,add,sub,true_divide,reciprocal,pow_scalar,cos,sin,flatten,unfold,index_fill_,index_select,resolve_conj,resolve_neg`

两臂均确认黑名单**真的生效**：日志里不再出现“no exclude ops found”（那是 `unused=None` 全开路径的提示），
说明确实走了 exclude 分支。

## 2. 测量（同卡 12、同容器、8 页 C=4、graph FULL、prefix 关、各 5 次）

| 臂 | pages/min（5 次） | 中位 | 每页延迟 | 相对 baseline | 输出 markdown |
|---|---|---|---|---|---|
| baseline（全开） | 42.9 / 26.0 / 43.4 / 44.1 / 43.7 | 43.42 | 5.52 s | — | 一致 |
| **bl-min（只关 10 个）** | 33.4 / 23.2 / 33.2 / 33.6 / 33.7 | **33.45** | **7.16 s** | **0.770×（比不改还慢 23%）** | 一致 |
| **bl-max（几乎全关）** | 69.1 / 68.5 / 69.7 / 37.0 / 69.3 | **69.08** | 3.46 s | 1.591×（延迟 −37%） | 一致 |
| gemm-only（opt-001 whitelist） | 70.8 / 71.6 / 71.2 / 70.5 / 70.8 | **70.83** | 3.36 s | **1.631×（延迟 −39%）** | 一致 |

20 次运行输出 markdown 全部等于 `5b1da458…f81e37`，差异不是输出内容造成的。

## 3. 为什么“精确关掉几个”反而更慢（机制证据）

对 bl-min 做同口径闭式预算（batch 1、256 step、CPU+CUDA 同采）：

| 指标 | opt-001 whitelist | bl-min | 说明 |
|---|---|---|---|
| step wall | 3.18 ms | **6.56 ms** | 慢一倍 |
| CPU/step | 1.93 ms | 3.59 ms | |
| ├ `hggcEventSynchronize` | ≈0 | **1.545 ms/step** | 每步多出一次阻塞式流同步 |
| device kernel/step | 1.64 ms | **4.98 ms** | |
| └ 最大单项 | — | **`at::native::elementwise_kernel<128,4,…>` 3.327 ms/step（1 次/步）** | 某个大张量 elementwise 退回 ATen 原生实现 |

即：**局部黑名单没有“只关掉慢的那些”，而是把某个原本走融合/FlagGems fast path 的大 elementwise
算子打回 ATen 原生 fallback**（单次 3.3 ms device），并且每步多出一次 1.5 ms 的 `hggcEventSynchronize`。
这解释了为什么 bl-min（33.45）不但没变快，反而比完全不动（43.42）还慢。

黑名单只有**接近全关**时才回到 ~69（bl-max），此时它与 whitelist（70.83）本质是同一件事：
把 FlagGems 从 ATen 替换路径上整体撤下来。而 bl-max 还出现 37.0 的离群，中位比 whitelist 低约 2.5%。

## 4. 结论与最终版本

1. **否决“只关掉少数算子”的黑名单思路**：实测 0.770×（更慢），且会把算子打回更慢的 fallback。
2. **否决“接近全关”的黑名单（bl-max）**：1.591× 不如 whitelist 的 1.631×，稳定性也更差。
3. **最终版本维持 opt-001**：`VLLM_FL_FLAGOS_WHITELIST="mm,mm.out,addmm,addmm.out,bmm,bmm.out,linear"`，
   即 `/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/start-model-opt.sh`
   （sha256 `b3f1ea0f50463f66d3a52ab6ec861ce4d264c0fcb93bf0354d208e8ccac0b64a`）。
4. 经验规则（可复用）：在该 FlagOS/PPU 栈上，**FlagGems 的 ATen 接管近似“要么基本全开、要么基本全关”，
   局部排除会触发更慢的 fallback**；若确实想保留 FlagGems 的部分算子，用 include 白名单而不是 exclude 黑名单。

## 5. 证据（远端，唯一保存位置）

`/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/opt-20261124/`：
`results/bench-{baseline,bl-min,bl-max,gemm-only}-r{1..5}.json`、`results/budget-blmin-b1.json`、
`logs/svc-{bl-min,bl-max}.log`（含实际 argv/env 与 FlagGems 启用路径差异）、`logs/budget-blmin-b1.log`；
脚本 `commands/51-run-variant.sh`（`GPU=12 … bl-min 5`）、`commands/52-launch-vllm.py`（`bl-min`/`bl-max` 变体）。
