# 预热 mHC autotune：进展与当前状态（2026-11-23，mx-125）

## 目标
把 mHC 融合算子（FGV Triton autotune）的编译/选参从**请求路径**挪到**启动期**，消掉 run-to-run 波动。

## 已完成
1. 新增 `vllm_fl/models/glm5next_mhc_warmup.py`：对 token bucket `(8,16,32,64,128,256,512,1024,1541,2048)` 逐个 k 调用 `mhc_fused_post_pre_with_norm`，触发 FGV 的 5 套 `@triton.autotune` 编译与选参；`VLLM_FL_MHC_WARMUP=0` 可关闭；
2. 两条接入路径都试过：
   - 插件 worker 的 `compile_or_warm_up_model()` 内插入调用 —— **该函数在本镜像路径上不会执行**（日志中 `Compile and warming up model for size` 与 `kernel_warmup skipped` 均为 0 次），已回滚 worker.py（`.bak-mhcwarm`）；
   - 改为在 `_fgv_pre` 的首次非 capture 调用里惰性预热（`_maybe_warm_mhc`，已接入 `glm5next_mhc_norm.py:100`）。

## 踩到的坑
1. `torch.inference_mode()` 下创建的张量没有 `_version`，FGV 缓存 `fn` 时崩溃：`RuntimeError: Inference tensors do not track version counter` → 改为 `torch.inference_mode(False) + torch.no_grad()`；
2. vLLM 的 warmup/graph capture 阶段 `torch.cuda.is_current_stream_capturing()` 为真，惰性预热会主动跳过（避免污染 capture），因此预热只会在**首个真实请求**上触发；
3. 当前状态：warmup 模块与惰性钩子都已就位，但日志里**尚未出现** `mHC autotune warmup done/failed` —— 说明钩子没有被走到或提前 return，仍差一次定位（下一步加一条入口处无条件日志即可判定）。

## 已确认的现象（值得做的原因）
- 冷启动后**首个请求轮** 5.91 s，随后稳态 2.32-2.83 s；首轮多出的 ~3 s 正是 autotune/编译；
- 更早一次直接 py-spy 采样中，96.7% 样本落在 `MACABackend.make_ttgir`（`Autotuner._bench → compile`），py-spy 落后 80 s；
- FGV `mhc_pre` 内有 **6 个** `@triton.autotune` 内核（5/6/6/5/1/5 套 config），首次遇到新 token 数就会编译+benchmark。

## 方案外的兜底（不依赖代码改动）
在启动脚本里加**预热请求**：服务 ready 后，用代表性 shape（I512/O8 与 I2048/O8 各 1-2 轮）先打一遍，再进入正式测量/服务。这在现有 `12-mapping/run-warm.sh` 基础上扩展即可，风险为零。

## 下一步
1. 在 `_maybe_warm_mhc` 入口加无条件日志，确认是否被调用、是否被 capture 判断挡住；
2. 若确认被挡，改为「延迟到第一次非 capture 的 forward 后异步预热」或直接从 launcher 发预热请求；
3. 预热生效后用 6 轮 × 2 次的重复测量比较方差（当前 2.32-2.83 s，目标 ≤0.1 s 波动）。

## 证据
- 模块：`vllm_fl/models/glm5next_mhc_warmup.py`（staged: `16-warm/glm5next_mhc_warmup.py`）
- 接入：`vllm_fl/models/glm5next_mhc_norm.py:72,100`；worker.py 已回滚
- 日志：`12-mapping/serve-A-default.log`