---
name: inference-performance-evaluation
description: Orchestrate baseline, phase-aware targeted/checkpoint, and formal no-profiler performance measurements during end-to-end LLM inference optimization. Use when establishing or simplifying a slow baseline, separating prefill and decode evidence for the current target, testing a milestone, formally closing one ordered scenario, or validating the final all-target combination; use the separate inference-profiling skill for trace attribution.
---

# Inference Performance Evaluation

Use this Skill to execute the explicitly selected performance test for the current optimization stage, run the maintained performance toolchain, and bind the result to the exact service, scenario, workload, and experiment. Do not create another benchmark runner or copy logic from `evaluation/performance/`.

Use this repository-local entrypoint even when automatic discovery is unavailable; see [the project mapping](../../docs/skills-project-contract.md). An inherited below-threshold accuracy result blocks new performance optimization unless the user explicitly authorizes a bounded diagnostic exception. Such an exception cannot authorize formal acceptance.


This local workflow has capability ID `e2e/performance` in [interface.json](interface.json).
The legacy directory name does not identify the Hub capability. Freeze the full
bundle with `scripts/skill_bundle.py`, not only this Markdown file; use
[the execution journal](../../docs/agent-execution.md) when checkpointing a long
operation. Project gates and original business records remain authoritative.

## Select one mode

| Mode | Trigger | Minimum scope | Supported conclusion |
|---|---|---|---|
| `baseline` | A new optimization container has passed environment and correctness gates, or a scenario has no comparable baseline | Freeze the scenario catalog, then measure the acceptance set or a clearly identified scenario baseline without profiler | Baseline facts for exactly the measured scenarios |
| `targeted` | Testing a service-integrated hypothesis or bounded batch milestone | Directly affected scenario(s), plus a cheap adjacent/fallback/stage sentinel when spillover risk exists | Service result for the listed `scenario_id` values only |
| `checkpoint` | Several changes enter the service combination, the service hotspot moves, or a cross-scenario mechanism changes | Every affected scenario | Stage result for the listed affected set |
| `formal` | A milestone meets its pre-frozen major-improvement trigger, the current target is ready to close, or the final combination is frozen; the candidate has an exact valid accuracy gate | Intermediate: the current single ordered target scenario. Final: the complete acceptance set. Both use comparable baseline, candidate, and revert repetitions | Formal result for the current target, or the final all-target performance gate, according to the recorded lifecycle |

The caller must explicitly provide one mode. If missing or unsupported, return `incomplete` with the accepted modes; do not infer it from these triggers. State the supplied mode, scenarios, and conclusion boundary before executing.

The modes measure a model service, not every isolated operator trial. Under [SOP D0](../../docs/performance-optimization-sop.md#d0-并行探索局部筛选与批次集成), `$key-operator-opt` screens target-device numerical/shape/fallback/graph correctness and complete-call microbenchmarks locally; that evidence may select a pending candidate without a model restart, Mixed run or a `targeted` invocation. Locally passed candidates remain outside the current service combination until a bounded integration batch receives model smoke/minimal regression and representative `targeted`, with `checkpoint` only for its required affected scope. High-risk integration immediately follows original full-accuracy triggers. Reuse valid matching/in-flight service results under SOP D7; never relabel microbenchmarks as service results or sum isolated speedups.

Independent branches may measure concurrently only with isolated sources/imports/caches, services/ports, devices and relevant CPU/NIC/memory/disk budgets. Serialize contested measurements or shared-service lifecycle operations; separate GPU IDs alone do not establish independence. This is scheduling under existing modes and authorization, not a parallel runner/interface change or broader Host scope.

## Read only what the mode needs

For every mode, read:

- `evaluation/performance/README.md` for maintained commands and current tool limits.
- The active case record and its experiment contract for scenario IDs, metrics, thresholds, service identity, and artifact paths.

Additionally:

- For `formal`, read `evaluation/README.md`, `docs/experiment-contract.md`, and validate the supplied accuracy gate with `evaluation/accuracy/acceptance.py check` before sending performance traffic. A missing gate is a prerequisite returned to the caller.
- When this invocation must create or restart the optimization service, read `docs/container-isolation.md` and satisfy its image-lineage and mount-parity gates first.

## Freeze the measurement contract

Before measuring, record:

- Skill mode, experiment ID, `scenario_id` list, `test_scope`, target/sentinel roles, and omitted acceptance scenarios.
- Model, tokenizer, Host, optimization container, service instance, engine, Plugin/FlagGems-vllm/FlagGems revisions, hardware/topology, graph mode, launch configuration, and client identity.
- Input/output lengths, endpoint, EOS/sampling, load mode, concurrency or arrival pattern, requests, seed, timeout, warmup, repetitions, main metrics, guard metrics, SLO, thresholds, and stop rules.
- For each case, its `stage=prefill|decode|mixed`, parent target scenario, phase-isolation method, residual cross-phase/scheduler cost, and cross-phase guard. Formal target cases are `mixed`.
- External or remote output directory. Use the user-provided remote work root only through its case-specific subdirectory.
- `performance_objective=steady_state|cold_start`, whether cold start is explicitly in scope, and the pre-frozen steady-state admission rule. Default to `steady_state` and `cold_start_in_scope=false`.

For reduced input/output lengths, requests, concurrency, repetitions, or scenarios, create a matching reduced baseline. Map the milestone to its target scenario(s), record every workload difference and its promotion condition, and never compare a reduced candidate with a target/full-plan historical summary.

If a target baseline exceeds its pre-recorded diagnostic time budget, preserve the partial evidence as `deferred-too-slow/incomplete` and stop waiting. Return the project-recorded recovery options for the caller to select: run a smaller comparable `targeted` milestone, perform static analysis outside this Skill, or combine both. A reduced milestone may provide explicit numeric feedback for its own workload, but it is not the target baseline and cannot support a cross-workload speedup claim.

## Keep the optimization objective on steady state

By default, optimize and report the service after compilation, graph capture, allocator setup, connection setup, and other
warmup effects have stabilized. Treat the first request, first batch, and pre-steady rounds as warmup diagnostics, not as
the primary bottleneck or final performance. Do not prioritize a change that only improves those transients unless the user
explicitly selected a separate cold-start objective.

Freeze the warmup and steady-state admission rule before seeing results. Retain every admitted measured round in the evidence
and comparison. Never discard a slow first measured round after the fact; if it shows the service had not stabilized, return
`incomplete`, revise the contract, and rerun baseline, candidate, and revert under the same new rule. Use admitted steady-state
measurements—not the best round or initial transient—to select the next optimization direction.

## Separate prefill and decode evidence

Before choosing an optimization direction for the current target scenario, maintain three explicit views:

- `prefill`: prompt processing, TTFT/input-token throughput, prefill shapes, and any service-internal prefill evidence;
- `decode`: autoregressive iterations, TPOT/ITL/output-token throughput, KV behavior, and decode batch shapes;
- `mixed`: phase interference, scheduling/queuing, resource contention, and the complete target workload.

TTFT and TPOT/ITL are client-visible proxies and may include queuing, scheduler, sampling, network, or streaming costs. Do not relabel them as pure device phase time. A phase-focused targeted plan may use a single-token/short-output prefill probe or a sufficiently long-output decode probe, but it must record the isolation method and residual costs, use its own comparable baseline, and map to a parent target scenario. Guard a prefill candidate with decode and mixed metrics; guard a decode candidate with prefill and mixed metrics. A phase-focused pass is an optimization signal only: verify the integrated service candidate/bounded batch on the parent `mixed` workload before treating the target scenario as improved or complete; this promotion requirement does not trigger a model run for each isolated operator trial.

## Enforce the service gate

When the revision or launch flags changed, optionally inspect the explicit saved argv against that target CLI's saved help using the [offline flag checker](../../evaluation/performance/README.md#离线-cli-参数兼容检查). This can catch unsupported flag names before launch; it does not run the command or verify values, help provenance or the live service. Reuse the original client capability probe for benchmark-client compatibility.

For every new vLLM baseline, candidate, and revert performance service:

1. Confirm the installed CLI supports `--no-enable-prefix-caching`.
2. Include `--no-enable-prefix-caching` in the effective launch command. Do not require `--no-enable-log-requests`.
3. Prove the running service uses that state from process/runtime evidence.
4. Record `launch_config.enable_prefix_caching=false` and `performance_context.prefix_cache_state=disabled` in the service manifest.

Accuracy evaluation must enable prefix cache. Before formal candidate measurement with it disabled,
use the accuracy tool's [performance-bind procedure](../../evaluation/accuracy/README.md#精度开启缓存与性能关闭缓存)
to bind the ON-cache evaluated score to the exact OFF-cache performance instance. Preserve both
manifests, verify all other stable identity fields, and collect graph and cache-switch regression
evidence. A plain restart rebind cannot authorize a cache-policy change. For each independent
performance instance, bind directly to the original evaluated gate; never chain receipts.

If prefix caching is the explicit optimization variable, require a separate contract, new baseline, cache preparation, reuse ratio, and hit evidence. Otherwise a missing or enabled state makes the comparison `incomplete`.

## Execute and validate

For deployment-topology selection, use [SOP A1.1](../../docs/performance-optimization-sop.md#a11-拓扑探索) and the [project Skill mapping](../../docs/skills-project-contract.md#拓扑探索与-skill-衔接). Collect repeated same-workload baseline facts under each topology's real case/service identity and the frozen reference-topology drift/retest plan. The existing diagnostic baseline entry can omit a comparison contract as documented there; satisfy applicable D6 accuracy requirements separately before running. Do not fabricate unchanged candidate/revert roles or invoke the software comparator to certify a cross-topology deployment report. Raw-fact runs without a comparison contract cannot be upgraded retrospectively to a contracted comparison/formal run.

The steps below validate raw facts in every measurement; B/C/revert comparison and formal-lifecycle requirements apply only to real eligible comparisons, not as a prerequisite to collecting topology baseline facts. Within-topology software optimization and final acceptance retain their original contracts, roles, accuracy bindings and scenario scope. Multi-replica or sustained-load claims require a supported real whole-service load/aggregation path; absent capability remains unmeasured, not an implied new runner feature.

1. Generate and inspect the dry-run command before sending requests.
2. Use the maintained entry that matches the engine and purpose:
   - `evaluation/performance/vllm_perf.py` for parameterized vLLM measurements.
   - `evaluation/performance/compare_performance.py` for frozen baseline/candidate/revert comparisons.
   - Other maintained entries only within the limits stated in `evaluation/performance/README.md`.
3. Use unique run IDs and refuse to overwrite an existing run directory.
4. Validate request counts, successes, token counts, native result schema, required finite metrics, warmup status, repetitions, output SHA, current service/client identity, and the declared phase role. Preserve phase results separately rather than averaging prefill and decode into one attribution.
5. Confirm that the aggregate contains only pre-declared measured rounds after steady-state admission and that all admitted rounds remain present. A transient first measured round makes the result `incomplete`; it is not a removable outlier.
6. For comparable runs, evaluate the pre-frozen main metrics, guards, SLO, variability, and baseline/revert drift. Preserve the three-state result: `passed`, `failed`, or `incomplete`.

When a small gain could change retention or further validation, optionally use the [descriptive statistics report](../../docs/optimization-learning.md#2-小幅收益统计报告) on existing native records. Historical unpaired runs stay unpaired. Process-pair intervals require a design frozen by the maintained runner before measurement, independent service instances and matching execution order; too few pairs remain insufficient. This report never changes the native verdict and does not require new measurements solely to fill an interval.

Stop and keep `incomplete` when the client is the bottleneck, the service identity or prefix-cache state is unproven, workloads differ, results are partial, warmup is unstable, repetitions are insufficient, or revert drift prevents attribution. Do not cherry-pick successful rounds or scenarios.

When performance evidence cannot localize a decision-relevant bottleneck, record the unresolved attribution at the original decision point and apply C5 reuse/deduplication before requesting any missing profiling. Do not automatically open another collection or benchmark cycle. Keep all profiler-on timings outside the comparison. The current Agent reuses valid or in-flight covering results under D7 and measures only the remaining scope.

## Formal performance measurement

In `formal` mode:

1. Run the native `evaluation/accuracy/acceptance.py check` against the supplied gate, frozen candidate and current service facts. If it does not pass, do not run or claim formal performance; return the missing prerequisite so the caller can request a new accuracy gate.
2. Verify that each target in scope has separate Prefill, Decode, and Mixed evidence plus cross-phase guards. Trace-level phase timing is not mandatory when low-overhead evidence is sufficient; unresolved attribution must remain explicit rather than being silently merged.
3. Select scope from the lifecycle: `intermediate-single-target` runs only `current_target_scenario_id`; `final-all-targets` runs the complete pre-frozen acceptance set. Use the same candidate graph configuration.
4. Collect comparable independent baseline, candidate, and revert runs with the contracted warmup and repetitions.
   Independent processes remain distinct service instances. For an unchanged cache policy, accuracy `gate-check` may issue an explicit verified `rebind` receipt; for the default ON-to-OFF transition, use `performance-bind` directly from the evaluated gate; it must not reuse an old instance binding or invent a new evaluated score.
5. Use `compare_performance.py` with the comparison contract that was already bound during measurement.
6. Limit the conclusion to the contracted model, platform, Host/topology, service configuration, and scenario set. Long-term capacity requires a separate sustained-load contract when the current client does not implement it.

Before starting, record `formal_run_lifecycle=intermediate-single-target|final-all-targets`. Use `intermediate-single-target` when the current ordered target's milestone met a significant-improvement threshold, its bottleneck materially migrated, or it is ready for a close decision; require exactly that target scenario and store the result in `optimize/`. If it meets the pre-frozen scene-completion criteria, report eligibility to advance; the caller selects the next target scenario. Use `final-all-targets` only after every target is complete; require the complete acceptance set and store the accepted result in `acceptance/`. Both lifecycles use the same accuracy-gate, identity, repetition, and baseline/candidate/revert requirements within their declared scope.

## Record and route artifacts

Write the Skill mode, scenarios, plan/contract SHA, service-manifest and run-record paths, comparison result, result state, conclusion boundary, and next trigger into the applicable `state.yml`. For an optimization experiment, update `optimize/<experiment-id>.md` with the direction, implemented change, exact workload, comparable baseline/candidate/revert metrics, percentage changes, variability, guards, correctness status, decision, and external evidence. Then update the same directory's `README.md` as the multi-round human-readable summary and index. Completed measurements must show actual metrics and units; an absent result must say `not_run`, `incomplete`, or `deferred-too-slow` with the reason and next trigger.

- Initial baseline facts and tables update `baseline/state.yml` and `baseline/README.md`.
- Targeted, checkpoint, failed, reverted, and intermediate formal rounds update the stable experiment ledger in `optimize/state.yml`, the matching `optimize/<experiment-id>.md`, and the linked summary row in `optimize/README.md`. Keep one Markdown per optimization point rather than one per run; do not create an `optimize/history/` or per-run directory.
- Only the accepted final combination updates `acceptance/state.yml` and `acceptance/README.md`.
- Plans, service manifests, run records, large JSON, logs, responses, traces, commands, and generated scripts remain in the external or remote case directory; store their absolute paths and required checksums in `state.yml` instead of copying them under `models/`.

Return a compact result containing: mode, scenario IDs, stage/parent-target mapping, prefill/decode/mixed evidence and cross-phase guards, service identity, plan/contract evidence, result state, primary/guard metric changes, invalid or omitted evidence, conclusion boundary, artifact paths, and the next performance-test trigger.


## Human intervention and project acceptance

Use [the shared intervention protocol](../../docs/agent-execution.md#人工暂停接管和恢复) when a person pauses,
takes over, changes parameters or supplies completed measurements. Pause new automated mutations immediately;
retain all rounds and await explicit resume. Manual execution uses the same frozen contracts and native validators.
Changed workload/configuration starts a linked new run; do not relabel or discard old observations.

For new intermediate/final project acceptance, freeze `project_scope` in the comparison contract before measurement
with `evaluation/performance/final_acceptance.py prepare`. After native comparison, use `final_acceptance.py check`
with original run records and Prefill/Decode evidence. It distinguishes intermediate-single-target from final-all-targets,
checks the unchanged original workload catalog and anchor identity, and requires cross-phase latency guards.
Client TTFT/TPOT/ITL proxies are supported with explicit residual costs. See the performance README for the manifest.
Old comparisons without project_scope retain their bounded conclusion and are not retroactively final acceptance.
