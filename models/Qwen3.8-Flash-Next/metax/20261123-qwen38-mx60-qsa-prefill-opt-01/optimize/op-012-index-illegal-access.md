# op-012：长上下文 decode 下 aten::index 非法访存（FlagGems index 族）

experiment-id: 20261126-op012-index-illegal｜日期 2026-11-26｜Host mx-60｜容器 qwen3.8-flash-opt-20261123
远端：/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123/analysis/op-012/repro-attribution-fix.md

## 结论（5 行）

1. **稳定复现**：16K in / 1K out / c48 / n96，**6/6 轮必崩**，60–150 s、KV≈83%、Running 43 时；trap 恒为 `_index_jit_function`（Xnack/ATU Fault 0x8），8 rank 同时 trap → NCCL watchdog → EngineCore fatal。与 10:07、13:37 两次事故同型。
2. **与我们的 native 路径无关**：native off（R2）同负载同 kernel 崩，该轮 `QSA_NATIVE_LAYOUT` 0 行。op-011 的页表假设一并排除。
3. **归属 FlagGems 的 aten::index/index_put 生成 kernel**：只黑名单 `index` → trap 转移到 `_index_put_jit_function`；但**不是 shape 级越界 bug**——把崩溃前最后的 index 调用（(2056,6,128,128)←(2,)；(64,65536)←(37,1)+(37,2)）连同越界/负索引离线重放全部 OK 且被 mask，索引实测值也全在范围内 → 故障与运行时上下文（cudagraph 断点区 / storage 生命周期）相关，不是 vLLM 传 OOB 索引。
4. **规避已验证**：`VLLM_FL_FLAGOS_BLACKLIST_APPEND=clone,randn,normal_,index,index_put_,_unsafe_index` + native off，同负载 **0 Xnack、无崩溃**，KV 93.3%/Running 43 存活（历史必崩点 83%）。代价：完成 42/96、总时长 439 s（对照 148 s），暂不宜直接做生产默认。
5. **黑名单语义坑**：`index` 会命中 `index.Tensor`，但 `index_put` **不**命中 `index_put_`/`_index_put_impl_`（这是 R5 仍崩的原因）。dispatch 表实测见远端 §5。

## 复现方法（可直接重跑）

    R=/public-flash/jinghao/qwen3.8-flash/09-qsa-prefill-opt-20261123
    bash $R/analysis/op-012/scripts/run_round.sh prod  R1-prod-c48  16384 1024 48 96   # 必崩
    bash $R/analysis/op-012/scripts/run_round.sh bl4   R9-bl4-c48   16384 1024 48 96   # 不崩（黑名单）

每轮自动落盘：server log、bench json、崩溃窗口、dmesg、显存曲线、rounds.tsv。

## 修复/规避建议

* 短期：全族黑名单（`index,index_put,index_put_,_index_put_impl_,unsafe_index_put,_unsafe_masked_index_put_accumulate,_unsafe_index`）+ op-011 BOUNDS_GUARD，先跑长上下文 c2 专项 2–3 轮再放行 GPQA。
* 中期：decode 段不走 FlagGems 生成 kernel；按调用点收窄黑名单，或把 `_prepare_ngram_context` 的 gather 改 `index_select`/`gather`。**不改 /opt/vllm**。

## 服务状态

* 已恢复**生产默认**（prefix off + native on，无 index 黑名单）：health=200、KV 797,290 tokens、8 worker graph capture 完成、api_pid=3957246（记录见远端 `evidence/service-FINAL-prod.json`）。
* 注意：连续 9 轮制造 Xnack 后，残留 `VLLM::Worker_TP` 每卡占 51 GB 且不会自行退出，**必须 SIGKILL 才能释放显存**再启动服务（否则 startup 卡在 `mxkwCreateQueueBlock ioctl timeout`）。

## 未完成

* Python 首栈仍未拿到（`CUDA_LAUNCH_BLOCKING=1` 在 MetaX 上未把 ATU fault 同步到 launch 点）。
* c 并发临界点二分、1K c64 / S1 / S2 性能对照、数值 CHECK 门禁未做。
