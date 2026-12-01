# MinerU2.5-Pro-2605-1.2B / PPU-166 · 非 prefix cache profiling 与 FlagGems 作用域优化

**目标**　用户已在 PPU-166 的 `MinerU` 容器完成 MinerU2.5-Pro-2605-1.2B 适配。本案例先读取适配交付，
再对当前适配好的服务版本在**关闭 prefix cache** 的配置下做一轮服务路径 profiling，给出热点算子及对应
算子 shape，并基于同一适配服务实施可验证的优化。

**结论**　decode 是 host-bound：单 token 5.42 ms 中 device kernel 仅约 1.6 ms，host 侧每 token 3.85 ms 里有近半是
被 FlagGems ATen 级替换接管的 `index`/`copy_`/`_to_copy`/`fill_` 等结构型小算子。限制 FlagGems 的 ATen 接管范围
（`VLLM_FL_FLAGOS_WHITELIST=mm,mm.out,addmm,addmm.out,bmm,bmm.out,linear`）后，
同一 workload（8 页、page 并发 4）中位吞吐 **43.13 → 70.49 pages/min（1.63×）**、每页延迟
**5.55 → 3.39 s（−38.9%）**，全部输出 markdown 的 sha256 逐字节不变；host 从 2.90 → 0.80 ms/step。
优化后版本复测（同卡）单 token 3.31 ms、host 1.77 ms/token、device 持平，新的热点排序见
[profiling-02](optimize/20261124-profiling-02-optimized.md)。

**交付物**　优化后启动脚本：`/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/start-model-opt.sh`
（简化版，与适配 `start-model.sh` 并列，sha256 ab70235b…e4ac44；参数相同，只多一个环境变量；须在容器内执行；
支持 `--performance` 关闭 prefix cache）。

**适用边界**　PPU-166 / PPU-ZW810E / TP1 / vLLM 0.32.0 + vllm-plugin-FL f0e89ad3 + FlagGems 641c0571 /
graph FULL / prefix cache 关 / 单张真实文档表格页 8 页、并发 4 / 输出 998 token。
**缺口**：未做正式精度集与文档级回归（只做变体间输出逐字节一致）、未做 prefix cache 开启态对照、
whitelist 在服务路径未真正保留 FlagGems GEMM（等价于“GEMM 原生 + 其余关闭”，见 profiling-02 第 2 节）、
结论未平台化到 `thead.yaml`。

**实验主记录**　[optimize/state.yml](optimize/state.yml)、[optimize/README.md](optimize/README.md)。

## 环境与案例目录

- Host：PPU-166（T-Head PPU，16×PPU-ZW810E）
- 源适配容器：`MinerU`（f51834508e35，适配交付根 /mnt/cpfs/baai-ea/flagos/jinghao/MinerU）
- 优化容器：`MinerU-opt-20261124`，由 `docker commit` 的不可变快照
  `mineru-adapt-snapshot:20261124`（sha256 dc4b7cbafece…）重建；`mount_parity=passed`
- 远端根（用户 2026-11-24 确认）：/mnt/cpfs/baai-ea/flagos/jinghao/MinerU/opt-20261124
  （commands / logs / results / profiles / configs / src）
- 证据（仅远端保存，本地不提交原始产物）：同上 `results/`、`commands/`、`logs/`、`profiles/`、`configs/`

## 阶段记录

- [baseline](baseline/README.md)：适配交付原样配置（graph FULL、prefix cache 关）的实测基线 43.13 pages/min
- [optimize](optimize/README.md)：profiling-01（基线热点）、profiling-02（优化后热点复测）+ opt-001（候选，已验证）
- [acceptance](acceptance/README.md)：未执行正式验收（本轮为诊断 + 候选验证）
