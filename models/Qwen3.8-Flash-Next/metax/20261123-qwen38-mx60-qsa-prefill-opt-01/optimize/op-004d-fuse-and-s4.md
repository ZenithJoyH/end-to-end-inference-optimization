# op-004d 本地摘要：prep/压缩与 FA 进一步融合 + S4 高并发 compact 阈值验证

experiment-id: 20261125-op004d-fuse-and-s4（本地镜像；完整记录见远端
`analysis/op-004d/op-004d.md`）。
host mx-60，容器 `qwen3.8-flash-opt-20261123`，服务 18080，日期 2026-11-24/25。

## 结论

1. **rows=8192 单 call native 4.471 ms**（op-004c 4.627 → −3.4%）。FA 3.851 ms 是地板，
   非 FA 开销 0.654 → **0.619 ms**。有效改动两项：
   - **sparse 物理索引 copy**（新）：目标 buffer 按物理 block 号索引 ⇒ 页表零改写，
     省掉 map（0.051→0.012）与 remap（0.075→0.003）；只搬 bitmap 选中的 block。
   - **fused output gate**（新）：`o*sigmoid(gate)` 单 kernel 直写 out，0.206 → 0.041 ms/层
     （max_abs 4.9e-4，mean 2.4e-10）。
   - 两项无效/不采用（保留 env、默认关）：remap 并入 prep（实测 +0.05~0.07 ms）、
     compact mapping 按 step 缓存（收益 <0.05 ms，错判即算错页表）。
2. **S4（1024/1024 c32/n32）compact 阈值安全**：n_unique min 19 / median 22 / **max 109**（nblk 2056），
   CAP=4096 **0 回退**、页表越界 0、CHECK 2496 条 0 超门禁。S4 是 decode-bound：
   out tok/s **314.2–319.3**（op-003 A1 303.88，+3.4~5.1%），compact on/off 在 S4 无差异。
   **CAP 建议保持 4096（≥nblk，永不回退）**：sparse copy ≈0.14+0.0017·nuniq ms，即使 nuniq=nblk 也只
   3.6 ms < 整 cache 回退 7.4 ms ⇒ 回退永远更慢，降 CAP 不省显存且引入悬崖。
3. **MIN_ROWS 交叉点**：native/op-001 = 1.06 @rows1024（慢 6%）、0.76 @1280、0.44 @2048、0.31 @3072
   ⇒ crossover 在 1024–1280；最终门控 `VLLM_FL_QSA_NATIVE_MIN_ROWS=1280`（保守可选 2048）。
   op-004c 的 512 是错的（1024 行 chunk 白付 0.67 ms/层）。

## 最终服务 env（保持运行，health=200 / graph 11/11 / fallback 0 / ERROR 0 / numeric match True）

    VLLM_FL_QSA_PREFILL_NATIVE=1
    VLLM_FL_QSA_NATIVE_FUSED_PREP=1
    VLLM_FL_QSA_NATIVE_MIN_ROWS=1280
    VLLM_FL_QSA_NATIVE_WARMUP=1
    VLLM_FL_QSA_NATIVE_CHECK=0
    VLLM_FL_QSA_NATIVE_TIMING=0
    VLLM_FL_QSA_NATIVE_COMPACT_KV=1
    VLLM_FL_QSA_NATIVE_COMPACT_CAP=4096
    VLLM_FL_QSA_NATIVE_BITMAP=bt
    VLLM_FL_QSA_NATIVE_SPARSE_COPY=1
    VLLM_FL_QSA_NATIVE_COPY_FUSED=1
    VLLM_FL_QSA_NATIVE_FUSE_GATE=1
    VLLM_FL_QSA_NATIVE_FUSE_REMAP=0
    VLLM_FL_QSA_NATIVE_MAP_CACHE=0

启动脚本：远端 `analysis/op-004d/run_final.sh`（env 覆盖 TAG/MIN_ROWS/SCEN）。
回退：`SPARSE_COPY=0` → op-004c compact；`COMPACT_KV=0` → op-004b 整 cache copy；
`FUSE_GATE=0` → torch gate；`MIN_ROWS=512` → op-004c 门控。

## 判据

| 判据 | 结果 |
|---|---|
| ① crossover 明确（表+门控值） | 通过（§4 七点表；1024–1280；取 1280） |
| ② gate 后 rows=8192 不回退（≤4.65） | 通过（4.471） |
| ③ S4 不再被 native 拖慢 | 通过（out tok/s 319.3 vs A1 303.9；1024 行 chunk 回落 op-001） |
| 原 ≤4.4 ms | **未达（4.471）**，差距 0.071 在 FA 地板余量内，如实记录 |

## 证据（远端 analysis/op-004d/）

`op-004d.md`、`qsa_prefill_native.py`、`plugin-op004d.diff`（vs op-004c，792 行）、
`bench_op004d.py`（离线融合对照，5 变体逐元素 0.0 差）、`bench_crossover.py`、`summarize_op004d.py`、
`ab_table.py`、`run_case.sh`、`run_final.sh`、`run_crossover.sh`、`run_fine.sh`、
`timing-a-base.json` / `timing-b2-sparse.json`、`ab/op004d-{a-base,b2-sparse,c1-gateoff,c2-gate,
c3-nocompact,final,final1280}/`、`logs/`、`sha256.txt`。
