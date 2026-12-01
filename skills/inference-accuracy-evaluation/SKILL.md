---
name: inference-accuracy-evaluation
description: Use FlagEval API for model accuracy evaluations during end-to-end LLM inference optimization. Confirm the base model, generation parameters, and dataset scope with the user before each new submission, then track progress and collect results. Also use for graph-mode service correctness and existing accuracy gate checks at baseline, service integration, and formal validation. Isolated operator trials use key-operator-opt local tests.
---

# Inference Accuracy Evaluation

Use this skill to execute the caller-selected accuracy-validation depth, execute the existing project workflow, and bind the result to the exact inference service being optimized. It orchestrates existing tools; it does not implement another model evaluator.

This repository-local file is the maintained entrypoint. If automatic discovery is unavailable, read it directly and follow [the project mapping](../../docs/skills-project-contract.md); do not silently substitute a global namesake.


This local workflow has capability ID `e2e/accuracy` in [interface.json](interface.json).
The legacy directory name does not identify the Hub capability. Freeze the full
bundle with `scripts/skill_bundle.py`. Track and resume new evaluations with the FlagEval
runner's receipt and the project's observation rules. Use the native
[execution journal](../../docs/agent-execution.md) for existing native evidence where applicable.

## Select the mode

Record the mode and the experiment IDs it covers. For a model scoring request, use `flageval-api` under the project's standing instruction. If the case explicitly requires formal acceptance, select `formal-gate` and run its scoring steps through `flageval-api`. Service-only correctness and gate checks use the explicit modes below.

| Mode | Trigger | Output scope |
|---|---|---|
| `baseline-sanity` | Before accepting the optimization container and performance baseline | Baseline service correctness status; no formal gate |
| `minimal-regression` | At each service-integration point/bounded batch before mainline retention | Changed service paths, representative model smoke, affected boundary/fallback coverage, and required graph capture/replay |
| `formal-gate` | After 4–5 integrated low-risk points, immediately for a high-risk integration batch, or for a final candidate without an exact valid gate | Full confirmed dataset scope scored through `flageval-api` and a service-bound gate decision |
| `gate-check` | Immediately before formal candidate performance | Validity of an existing gate against the current service identity |
| `flageval-api` | Any new model scoring request, or follow-up on an existing API run | Submission receipt, dataset progress, and platform-reported results |

Low-risk batching changes only the frequency of `formal-gate`; it never removes model `minimal-regression` at a service-integration point/batch. Under [SOP D0](../../docs/performance-optimization-sop.md#d0-并行探索局部筛选与批次集成), isolated operator trials retain their reference/numerical/real-shape/fallback, complete-call and applicable graph tests through `$key-operator-opt`; those target-device tests are not a new operator-only mode of this Skill and do not require a model service or GPQA. Locally passed pending candidates are not integrated low-risk points or model-accuracy passes. Compatible local winners can enter one bounded candidate batch; validate that service combination before mainline promotion, rather than separately running a full model for every offline member and then again for the batch.

Treat numerical semantics, dtype/quantization, attention/KV cache, MoE routing, sampling/top-k/top-p, cross-op fusion, new algorithms/backends, broad custom-op dispatch, rank layout/communication, graph/fallback coverage, or suspicious output as high risk. Such candidates may be screened in isolation, but a batch containing them receives immediate full-scope FlagEval evaluation and model validation at integration; do not stack additional unvalidated changes into that batch. An isolated trial's numerical failure rejects/repairs that candidate and prevents its integration; other independently isolated branches on a valid baseline may continue. A required service/mainline regression failure, formal model-score failure or inherited accuracy blocker retains the existing stop-stacking and diagnosis rules; renaming a branch does not bypass a known service failure.

## Read only the needed workflow

- For `baseline-sanity` or `minimal-regression`, read the correctness and experiment-loop sections of [the SOP](../../docs/performance-optimization-sop.md) and the active case contract. Load operator-specific references only after the changed path is known.
- For `formal-gate` or `gate-check`, read [the evaluation entrypoint](../../evaluation/README.md), [the accuracy tool contract](../../evaluation/accuracy/README.md), and [the experiment contract](../../docs/experiment-contract.md) before running commands.
- For `flageval-api`, read [the FlagEval runner contract](../../evaluation/accuracy/README.md#flageval-api-评测) and the active case contract when evaluating a project service.

## Required identity and artifacts

Bind every result to the target Host, optimization container, service instance, model/weights, tokenizer, engine, Plugin, FlagGems-vllm, FlagGems, launch configuration, graph mode, and covered experiment IDs. Resolve these from the current runtime; do not reuse a historical manifest because paths or version strings look similar.

When the user supplied a remote work directory, place configs, inspect evidence, logs, samples, results, health review, and gate under its unique case directory. Intermediate accuracy results update the model/platform `optimize/state.yml`, the correctness section of every covered `optimize/<experiment-id>.md`, and the multi-round summary in `optimize/README.md`; only the final candidate status updates `acceptance/state.yml` and `acceptance/README.md`. Large or sensitive artifacts, runner configs, service manifests, and gate files remain remote, with paths and necessary checksums recorded in structured state instead of copied into `models/`.

## Progress and human intervention

Use foreground progress for short sanity/minimal checks. For long runs, reuse one observer under the
[project observation rules](../../docs/agent-execution.md#按事件观察). Prefer native task events or existing
foreground/background tools for progress collection. A task heartbeat or scheduled update is an option for a
user-requested cadence or when the existing mechanism cannot follow a long run. If scheduling is unavailable,
retain native progress artifacts and follow the agreed checkpoints. Notify on meaningful progress, completion,
failure or required action, and honor any explicit periodic-update preference. Stop the monitor on completion,
cancellation or failure. A `gate-check` uses the existing receipt without creating a monitor.

Human requests to pause or take over suspend new automated actions. Follow
[the shared intervention protocol](../../docs/agent-execution.md#人工暂停接管和恢复): preserve ongoing process
identity and evidence, record the handoff, and await explicit resume. Human-produced native outputs may be
validated by the same tools; do not rerun them just because a person launched the evaluator. Changed service
identity/configuration still requires the corresponding rebind or new evaluation, never rewritten old hashes.

## Mandatory prefix cache policy

For model accuracy evaluation (`baseline-sanity`, service-level `minimal-regression`,
`formal-gate`, and `flageval-api` when submitting against a project service), explicitly
start the graph service with `--enable-prefix-caching`.
Remove the conflicting `--no-enable-prefix-caching`; do not rely on a version-dependent default.
Verify the installed CLI and actual process/runtime state. Record
`launch_config.enable_prefix_caching=true`, the effective `launch_args`, and observed
`performance_context.prefix_cache_state` (`cold`, `warm`, or `mixed`) with `cache_preparation`.
Missing, disabled, contradictory, or unobserved state is `incomplete`: correct the service
configuration before evaluating. An enabled empty cache is valid; no minimum hit rate is required.
This server-side KV cache is distinct from the evaluator's isolated response cache.
Pure operator numerical tests have no model service cache; `gate-check` sends no evaluation traffic.

Performance measurement retains its disabled-cache policy. Its post-switch runtime regression
validates that performance instance; it does not produce a new formal accuracy score.
Use the explicit `performance-bind` procedure below instead of editing the evaluated manifest.

## Baseline and minimal regression

1. Identify the changed semantic surface and a trustworthy reference or prior path.
2. Test representative, boundary, non-aligned, fallback, empty/zero-token, dtype and layout cases that the change can affect. Require the target graph service to start, capture, and complete at least two replays. Eager service validation is not required for performance optimization.
3. Run fixed smoke and C8 service checks when the change can affect request-level behavior. Inspect timeouts, empty or truncated output, malformed text, abnormal repetition, errors, and target-path/fallback evidence.
4. Record `passed`, `failed`, or `incomplete` with the exact experiment ID in structured state and the matching optimization-point Markdown. A minimal pass is not a formal model-accuracy pass.
5. On a required service minimal-regression failure or invalid evidence, freeze the failed combination, affected dependencies and promotion, then perform diagnosis at the original decision point. Fix or revert before stacking changes into that failed candidate. Apply D0's failure scope: independent branches on a verified unaffected baseline may continue, while a suspect shared baseline/environment pauses every affected branch. Timeout, empty/truncated output, repetition, or formatting symptoms may trigger diagnosis, but do not independently fail accuracy when a valid formal score meets the frozen threshold.

Route any scored dataset evaluation requested during these checks through `flageval-api`.

## FlagEval API evaluation

Run the requested steps. For an existing run, reuse its receipt or the known `request_id`, `domain`, and platform URL. Record the original service scope where available and report any unverified service identity.

Before any new `POST /evaluation`, present the exact `base_model_name` and `gen_kwargs` for each `eval_infos` entry and the exact `datasets` IDs with full or subset scope, including any `doc_ids`. Ask the user to confirm those values together and wait for confirmation. If the user already confirmed those exact values for the intended submission in the current task, reuse that confirmation. Changes to any confirmed value require fresh confirmation. Show `gen_kwargs: ""` explicitly when proposing platform defaults. Always submit with `user_id: 2714`. Record the confirmed fields and authorization in the existing case or task record. Progress, waiting and collection of an existing task use its existing scope.

1. Before submission, freeze the approved FlagEval base URL, `region`, `domain`, dataset selection, model service endpoint and name, tokenizer, generation parameters, concurrency, cache policy, and each entry's explicit `chip`. Follow the [`EvalInfo.chip` field definition](https://jwolpxeehx.feishu.cn/wiki/P3dPwwlzIidK1ekez1KcQhHtnrc): `Vendor-Chip`, e.g. `Nvidia-H100`; a vendor-only label is insufficient. Never omit it and inherit the API's H100 default. The source does not enumerate every supported model; use the observed hardware, not a guessed platform default. For a project service, capture the verified service manifest and covered experiment IDs, check its actual `performance_context.platform`, `device_model`, and `device_ids`, and record the device observation source and SHA. Show the derived chip label with the submission inputs; do not infer it from Host or `region`. Missing or contradictory hardware evidence must be resolved before submission. Confirm the selected evaluation cluster can reach the actual service endpoint.
2. Submit once with `evaluation/accuracy/flageval_api.py submit`. For a project service, always pass `--service-manifest`, including ordinary non-formal runs, so the runner checks the submitted chip against the observed platform/model and binds the manifest SHA. This check consumes the caller's observation; it does not discover hardware itself. Use one service per manifest-bound submission. Keep the run directory and the per-task `request_id` and `batch_id`. Give each independently measured service configuration a unique `eval_model`. Check `cachedCount` when collecting results because `cached_only=false` still allows reuse for a repeated `eval_model`.
3. Follow the same run directory via `progress` or `wait`, using one observer. On a local wait timeout or interruption, reuse the receipt to continue tracking. For an uncertain submission, reconcile the request with FlagEval before starting another submission. A rejected task in a partially accepted batch does not erase the IDs for accepted tasks.
4. On platform success (`S` and `finished=true`), use `collect`. Record the native status, dataset scores and their reported scale, `totalCount` and `cachedCount`, the submitted chip and its verification status, the receipt/result/manifest paths and SHA, and any service drift or coverage gaps. Preserve old receipts with missing chip metadata as unverified; never rewrite historical requests or conclusions to infer a chip. `F` and `C` are terminal platform outcomes. Keep complete responses and signed result URLs in the external run directory.

The API exposes platform scores and sample counts. Platform threshold flags describe the platform's own comparisons. Compare against the project's frozen contract when issuing a gate.

## Formal gate

1. Confirm container lineage and mount parity. Capture the live candidate service manifest and verify that prefix caching is enabled. Reuse an existing valid gate when it covers the current scope and identity.
2. Freeze the dataset IDs, exact FlagEval result labels, expected full sample counts, score scales, per-dataset accuracy thresholds, and the verified `chip` before submission. The contract chip must exactly equal the submitted label and match the observed service platform/model. Confirm the three submission inputs with the user. Submit with `flageval_api.py submit --formal-contract ... --service-manifest ...` so the actual request, service, and contract are bound before the platform call.
3. Wait for the submitted `request_id` to reach `S`. Observe the current service again, then collect with `flageval_api.py collect --service-manifest ...`. Preserve the frozen run record and its referenced platform responses and service manifests. Formal scope covers full registered datasets on one service. Platform `totalCount` is the reported coverage for each dataset.
4. Run `acceptance.py issue --run-record ... --output ...`, then `acceptance.py check` against the current service. A complete evidence chain and every frozen `score >= threshold` yield a passing gate. Equality passes. An incomplete chain or changed service prevents issuance. A valid score below threshold fails. See the [formal FlagEval commands and evidence](../../evaluation/accuracy/README.md#flageval-正式验收).

If an integrated batch scores below the threshold, freeze the failed combination and affected dependencies and use `$inference-accuracy-diagnosis` within the current task. Isolate the responsible point by rollback or splitting, fix or revert it, run minimal regression, then rerun the same formal scope. Do not resume stacking or performance promotion of that failed candidate until a new valid `score >= threshold` gate exists; independent unaffected research and shared-baseline pauses follow D0. A combined pass proves only the bound combination, not every point independently. Count the 4–5 cadence under D0/D6's unique integrated-point/implementation rule, not per trial or repeated batch inclusion.

When the formal score is below threshold or score evidence is invalid, invoke `$inference-accuracy-diagnosis` with the frozen contract, service identity, failed artifacts, last known-good evidence, and covered experiment IDs. Locate and repair or revert the regression, then rerun the same formal contract; do not loosen the metric, filter, sample set, or threshold as a substitute for diagnosis. Output-health observations alone remain non-gating when the valid score meets threshold.

## Gate check and invalidation

Before formal performance, run `evaluation/accuracy/acceptance.py check` with a freshly captured service manifest. Reuse the gate only when it still binds the exact frozen source, configuration, artifacts, and service identity.

A service restart invalidates the direct binding. For an identical restarted service, use the explicit `acceptance.py rebind` workflow in [the accuracy tools](../../evaluation/accuracy/README.md): freshly observe identity, graph capture/two replays and passed minimal regression, then issue a new binding to the original evaluated gate. Report this as reuse of the original score. Missing evidence, changed source/configuration, weights/tokenizer, device/environment, endpoint or launch settings require `formal-gate`.

For the required accuracy-ON → performance-OFF transition, use
`acceptance.py performance-bind` as documented in [the accuracy tools](../../evaluation/accuracy/README.md#精度开启缓存与性能关闭缓存).
It references an original evaluated FlagEval or legacy native gate directly and binds an independently observed
performance instance using narrowly allowed cache-field differences, graph/two-replay evidence,
current runtime regression and a paired cache-switch regression. All other stable identity fields
must match. Preserve both manifests and the original score.
Each subsequent performance instance needs its own binding to the original gate, never a chain.
Missing or failed transition evidence blocks formal performance; diagnose/fix it before proceeding.

An inherited upstream score below threshold is an `inherited-accuracy-blocker`, not proof of a regression introduced here. Stop stacking new performance optimizations and invoke diagnosis to verify provenance and localize/fix the inherited issue. A minimal regression does not clear it. Only an explicit user instruction with recorded scope permits diagnostic performance exploration while blocked; it never authorizes a formal gate or acceptance claim.

Normal FlagGems autotune-cache writes are mutable runtime state, not a source or
launch-policy change. In `gate-check`, explicit user authorization permits the
audited same-instance `acceptance.py cache-update` flow documented in the accuracy
tools. Preserve both exact DB fingerprints and original evidence; require stable
code/configuration/device identity and unchanged DB URL/policy. This narrowly
scoped schema5 binding reuses the native score, does not weaken default checks,
does not cover restarts or future unobserved writes, and never excuses changed
sampling, model data, kernels or cache policy.

If an otherwise identical service both restarted and accumulated normal tuning
cache writes, neither of the above flows can be silently substituted. With
explicit authorization use the separate `cache-rebind` schema6 procedure in the
accuracy tools: original schema3 only, exact old/current observations, audited
cache provenance (including any missing historical byte snapshot), and current
model capture/two replays plus minimal regression. It reuses accuracy only; it
does not prove cache comparability for performance and cannot cover new kernels.

## Report

State the mode, covered experiment IDs, service identity, checks performed, evidence locations, progress-monitor ID/cadence/status, result, limitations, next trigger, and whether formal performance is allowed. Use `incomplete` when required evidence is missing; never convert diagnostic or minimal checks into a formal acceptance claim.
