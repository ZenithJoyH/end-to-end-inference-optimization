# 最终状态（2026-11-23 15:52，QSA prefill BLOCK_N=16）

## 判定

**保留候选。** 服务以 `VLLM_FL_QSA_SPLITK_PREFILL_BN` 默认值 16 运行中。

| 条件 | 要求 | 实测 | 结论 |
|---|---|---|---|
| S1 TTFT 改善 | ≥5% | −16.32%（mean）/ −41.73%（median） | PASS |
| S3 TPOT 退化 | ≤2% | −0.28%（mean）/ −0.05%（median）/ p99 −0.95% | PASS |
| 数值一致 | 3/3 prompt | 3/3 逐字节一致 | PASS |
| 稳定性 | 无 OOM/ERROR/编译失败 | 无；graph 7/7；patch 10/10 worker | PASS |

## 当前服务

| 项 | 值 |
|---|---|
| 容器 | qwen3.8-flash-opt-20261123（qwen3.8-flash-opt-snapshot:20261123） |
| 端口 | 18080；`/health=200`；`/v1/models` max_model_len=65536 |
| 进程 | container pid 197200，start_ticks 835817910，15:05:03 启动 |
| 关键配置 | TP8、65536、FULL_DECODE_ONLY、cudagraph 7/7、prefix caching off、mamba align→none、KV 10 GiB |
| 生效 patch | `splitk prefill BLOCK_N=16 (NUM_SPLITS==1); decode BLOCK_N<=32`，10/10 worker |
| plugin sha256 | `767dcbc24f794a74bdfc551edc2f503a86e06c9d05532acdbb33ab760b239e01` |
| server 日志 | `logs/server-bn16.log`，sha256 `c5884cf69536c249544aaf2ff8e6fc7ac1cd51cf284baa0913887e0121969272` |
| 显存 | 8 卡各 48 442/65 536 MiB |

## 回退方式（无需改代码）

```bash
# 重启服务时设置：
VLLM_FL_QSA_SPLITK_PREFILL_BN=32
# 或恢复备份文件后重启：
# /opt/vllm-plugin-FL/.../qwen4_exp_qsa_metax.py.pre-bn16.bak (sha256 4bd92cc6...)
```

## 远端产物

任务根：`/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/`

- `analysis/microbench/quiet-rerun.md`（sha256 `2a4eb653…`）
- `analysis/op-bn16/README.md`（实施+离线验证，sha256 `78689697…`）
- `analysis/op-bn16/ab-bn16.md`（A/B+守护，sha256 `ebc7882b…`）
- `analysis/op-bn16/plugin-bn16.diff`（sha256 `2a2f9e08…`）
- `analysis/op-bn16/plugin-sha256.txt`、`capture-kwargs.log`、`compile-time.log`、`validate-offline-*.log`
- `analysis/op-bn16/service-identity-bn16.txt`、`ab-bn16-driver.log`、`ab-bn16-supp.log`
- `ab/bn16/<scene>-r<k>.json`（3 轮 + warmup + 补充轮）、`ab/numeric-baseline.json`、`ab/numeric-bn16.json`
- `SHA256SUMS-20261123-bn16.txt`（70 个文件）
