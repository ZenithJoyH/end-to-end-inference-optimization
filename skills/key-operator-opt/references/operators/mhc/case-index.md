# mHC 案例索引

## GLM-5.3-Flash / PPU / graph Decode pre backend 替换

```yaml
case_id: 20260911-glm53-flash-ppu-e2e
case_link: ../../../../../docs/cases/20260911-glm53-flash-ppu-e2e/README.md
status: reverted
evidence_level: reproduced
environment:
  model: GLM-5.3-Flash-BF16
  platform: thead PPU
  hardware: 16x PPU-ZW810E
  engine_revision: ee0da84ab9e04ac7610e28580af62c365e898389
  plugin_revision: 95b04f7f321d94b2a21425bfc93cb34adcc0b7d0 plus uncommitted dispatch guards
  operator_library_revision: FlagGems-vllm f7443e776fc078318685dc8456ef5a8b2281d0f0 plus retained small-M MoE candidate
  mode: graph
operator_path:
  stage: decode
  impl_id: mhc_pre_with_norm default.reference versus default.flagos
  effective_shape: residual=[M,4,4096] BF16; fn=[24,16384] FP32; M in 1,8,16,24,32,1024
  dtype: BF16 residual/output with FP32 parameters and normalization intermediates
  layout: residual [tokens,hc_mult,hidden] with hidden contiguous
bottleneck_evidence: post-small-M rank0 Decode trace attributed 8.277 percent of summed device activity to mhc_pre
change:
  classification: operator/replace
  primary_variable: remove mhc_pre_with_norm from thead FlagOS blacklist
  applicability_guard: thead PPU, hc_mult=4, hidden=4096, graph-valid FlagGems implementation
results:
  operator: FlagGems median speedup 5.528x across six M shapes; minimum 5.309x; all eager/graph/correctness checks passed
  end_to_end: P1024/D1024/C64/N128 output throughput -0.587 percent; P99 TTFT -4.171 percent and P99 TPOT -1.821 percent improvements (negative means regression)
  correctness: direct operator numerical checks and graph capture/two replay passed; 16/16 service ranks hit flagos and all six full rounds completed
  regressions: candidate P99 TTFT regressed 4.171 percent and P99 TPOT regressed 1.821 percent
knowledge_delta:
  prior_belief: replacing an unfused or slower mHC pre path with a greater-than-five-times faster graph-valid kernel should materially improve Decode
  outcome: contradicted
  revised_belief: isolated mHC pre latency is not a sufficient promotion signal on this graph path; adjacent scheduling and overlap can erase the operator gain
  future_first_check: after direct graph correctness, run a short same-workload end-to-end A/B before broadening shapes or removing the stability blacklist
limits: one PPU platform, TP16, hc_mult=4, hidden=4096 and P1K/D1K finite-batch workload; no P4K/P16K/P32K claim
```

事实主记录见
[GLM-5.3-Flash PPU optimize state](../../../../../models/GLM-5.3-Flash-BF16/ppu/optimize/state.yml)，
原始产物位于远端 `full-scenarios/p1024-d1024-c64-n128/candidates/mhc-pre-flaggems-01/`。

## HY4 identity HC / PPU / FP32 N8 projection replacement

```yaml
case_id: 20261027-hy4-ppu03-e2e
case_link: ../../../../../docs/cases/20261027-hy4-ppu03-e2e/README.md
status: kept
evidence_level: reproduced
environment:
  model: Hy4 (HYV4VL text HYV4 backbone)
  platform: thead PPU
  hardware: 16x PPU-ZW810E TP16
  engine_revision: ee0da84ab9e04ac7610e28580af62c365e898389 / v0.24.0+empty
  plugin_revision: f7d1aaa9935dd8d613376601504a793b11ee34e0 plus inherited adaptation and op001-v3
  operator_library_revision: FlagGems 0e02755770011d517c8de591bf91998bbcf30ad1 plus inherited changes
  mode: graph
operator_path:
  stage: prefill/decode/mixed
  impl_id: flag_gems.linear versus thead.native_fp32_mm
  effective_shape: flattened Mx24576 FP32, weight 8x24576 FP32, M1..2048; original streams Mx4x6144 BF16
  dtype: FP32 projection/gates, BF16 collapsed stream; highest precision, TF32 false
  layout: flat and weight contiguous; non-target shapes retain original linear
bottleneck_evidence: original rank0 graph Decode linear activity sum8.302s/14.586s; nongraph HC projection shape-linked >3.4s; sums are not critical paths
change:
  classification: operator/replace
  primary_variable: HC read projection only; budget2048 and other math unchanged
  applicability_guard: thead, 4streams/K24576/N8, M1..2048, BF16 streams and FP32 contiguous projection inputs; FG mm disabled and linear enabled; highest/TF32false
results:
  operator: isolated graph M64 0.79285ms to0.014522ms; numerical and capture/two replay passed
  end_to_end: targeted C64/N64 short B/C/R passed; P1024/D64 Mixed total tokens +30.183%, P128/D64 Decode +75.174%, P1024/D1 Prefill +12.575%
  correctness: real trained HC parameters24 nonempty/fallback cases,9graph pairs,25Plugin units,9service token boundaries; 16worker actual native hit
  regressions: all frozen p99 guards passed; M0 read has inherited mean divisionbyzero in original and candidate, not supported
knowledge_delta:
  prior_belief: narrow HC projection may share ordinary linear dispatch but needs live shape/precision proof before replacement
  outcome: refined
  revised_belief: this PPU revision's FG FP32 N8/K24576 projection is a profitable bounded replacement; identity HC has no Sinkhorn/combination matrix and cannot inherit DeepSeek mHC operator assumptions
  future_first_check: verify actual per-rank N/K, FG mm/linear policy and FP32 mode, test real HC gates/collapse plus graph, then immediate three-phase same-workload B/C/R
limits: retained exploratory code; one service/role and3measured rounds; full reference198>=90%, formal four P1K/P4K/P16K/P32K-D1024/C64/N128, PR cleanup and other platforms unverified. op002 write fusion has separate matched-combination short B/C/R evidence below; no combined-original-anchor gain claim
```

Authoritative per-point evidence: [op-001](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-001.md). Formal model accuracy remains incomplete.

The same case now also supports a bounded identity-write fusion ([op-002](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-002.md)): BF16 streams/delta, FP32 already-computed gates, four streams/H6144/M1..2048, contiguous or expanded stream layout and valid gate row stride. The single Triton kernel disables FP fusion, preserving separate FP32 multiply/add rounding followed by BF16 cast. It uses the existing CachedOp/reference/vendor boundary; the T-Head pure-Triton capability is independent of the unavailable optional native SDK. Generic mHC post requires comb_res_mix; Qwen4 inject-combine consumes logits and changes gate arithmetic, so neither current API is a direct replacement.

`operator/improve`, `reproduced` only for the measured short workloads: matching op001-combination baseline/candidate/revert Mixed1927.704/2242.086/1923.924 token/s (+16.31%); Decode+9.27%, Prefill+20.24%, all p99 guards passed. Actual CachedOp22 tensor/fallback cases,6 graph captures/two replays,46 Plugin tests and16 worker hits passed. This refines the first experiment: verify gate semantics and expanded strides before reusing a same-named HC kernel, and compare exact nonNaN bits/NaN locations with FMA disabled. Full reference accuracy and four formal scenarios remain incomplete; no percent summation with op001.

The external [op-003](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-003.md) M4096 extension passed numerical/graph checks but did not pass its frozen whole-read micro promotion threshold (19.9649% latency reduction versus required20%); write alone was faster. It was not integrated, and production support remains M<=2048. Numerical feasibility is distinct from performance promotion; do not enlarge the runtime guard based on the numerical pass alone.

The same case also confirms a dataflow check before further kernel work: [op-004](../../../../../models/Hy4/ppu/20261027-hy4-ppu03-e2e/optimize/op-004.md) reuses the already-created FP32 flat buffer for HC collapse, avoiding a second cast without changing arithmetic. Exact checks/graph and matched short three-phase B/C/R passed, Mixed+5.43% overop001+op002. Knowledge delta `refined`: inspect lifetimes/dtypes for redundant conversions before changing a reduction algorithm. Postcombination prof002 rank0 shows the old narrow-linear dominance has moved to MoE/scaledMM/MLA, while shape-linked collapse multiply/sum remains material in nongraph Mixed. This ranking is diagnostic, not an additional speedup or a crossrank balance conclusion. Fullreference andfourformal scenarios remain incomplete.
