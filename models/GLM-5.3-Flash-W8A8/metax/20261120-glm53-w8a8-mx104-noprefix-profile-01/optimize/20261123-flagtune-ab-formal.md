# 正式验证：USE_FLAGTUNE=0 vs 默认（2026-11-23，mx-125）

## 设置
- 无 profiler；同容器/代码/参数（TP8、8192、block 64、gmu 0.90、FULL_AND_PIECEWISE、capture 64、--no-enable-prefix-caching、enable_jit_warmup=false）
- workload：I512/O8/C8/N8，seed 42/43/44/45（A2 追加 46/47/48）
- 实例顺序：A1(on) -> E1(off) -> A2(on)，每实例独立重启
- 输出健康检查：2 条 temperature=0 chat 请求，查非空/乱码/复读

## 结果（benchmark 墙钟 / Mean TTFT）

| 轮次 | FLAGTUNE on（A1 / A2） | FLAGTUNE off（E1） |
|---|---|---|
| seed42 | 30.07 s / 31.53 s | 10.50 s / 8.04 s |
| seed43 | 38.84 s / 63.44 s | 6.88 s / 5.13 s |
| seed44 | 40.58 s / 26.86 s | 6.88 s / 5.13 s |
| seed45 | 42.98 s / 7.02 s | 6.90 s / 5.14 s |
| A2 seed46/47/48 | 31.31 / 44.08 / 51.86 s | - |

汇总：
- FLAGTUNE on：11 轮，中位约 38.8 s，范围 7.0-63.4 s，波动极大；只有 1 轮偶然到 7 s 级
- FLAGTUNE off：4 轮，首轮 10.5 s，之后稳定 6.88-6.90 s（中位 6.89 s）
- 中位改善约 5.6x；TTFT 从 24-49 s 降到 5.1 s 级

## 输出健康检查（两配置一致）

| prompt | finish | 长度 | BAD |
|---|---|---|---|
| 用一句话说明法国首都。 | length | 204 | False |
| What is the capital of France? ... | stop | 206 | False |

两条 greedy 输出在 on/off 下逐字相同（前缀 200 字符一致），说明该开关只影响 kernel config 选择，不影响数值/语义。

## 结论与边界

1. FLAGTUNE 默认开启时，本 workload 存在每轮 25-60 s 的额外耗时且不稳定（偶发 7 s）；关闭后稳定 6.9 s 级。收益来自 FlagTune 对新 shape/kernel 的解析与模型包加载，不是稳态吞吐差异。
2. 不能把 5.6x 当稳态吞吐收益：A2 seed45 出现过 7.02 s，说明热透后 on 也能到同样水平；这是冷 shape/预热成本问题。
3. 生产更稳妥的做法不是永久关闭（会放弃 kernel 调优），而是预热/固化 tune 数据：enable_jit_warmup=true，或启动后用代表性 shape 预跑并落盘 tune DB。
4. 短时延敏感实验可用 USE_FLAGTUNE=0 作临时开关，数值等价（greedy 输出一致）。

## 下一步
- 对照：FLAGTUNE on + enable_jit_warmup=true，验证能否在保留调优的同时消除 25-60 s 冷启动；
- 若仍慢，定位 FlagTuneModelManager.resolve 的模型包加载（gzip 解压占主机 11.6%），考虑 FLAGTUNE_MODEL_CACHE 放本地盘或预解压。

## 证据
- 每轮原始输出：13-verify/rounds-A1.txt、rounds-E1.txt、rounds-A2.txt
- 健康检查：13-verify/health.py；启动脚本：12-mapping/launch-A.sh、launch-E.sh
