# Senova-4B-v4 / ppu

- 平台：平头哥 PPU（PPU-166 等，单卡 TP1 已测）
- 架构：Qwen3.5-4B（24 层 GatedDeltaNet linear_attention + 8 层 full_attention；
  hidden 2560、GQA 16/4、head_dim 256、MLP 9216、vocab 248320、tied embedding；
  含未使用的视觉塔；权重无 MTP 张量）
- 适配记录：/mnt/cpfs/baai-ea/flagos/jinghao/Senova-4B-v4（远端，供只读交接）

## 案例

| 日期 | 案例 |
|---|---|
| 2026-11-24 | [非 prefix cache profiling 与 FlagGems 后端替换](20261124-ppu166-senova4b-noprefix-prof-opt/optimize/README.md) |
