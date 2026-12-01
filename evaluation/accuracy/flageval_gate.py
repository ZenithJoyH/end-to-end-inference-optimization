"""Reconcile a frozen formal FlagEval run with native platform evidence."""

import math
import re
import uuid
from datetime import datetime

import acceptance
from flageval_chip import CHIP_POLICY_VERSION, validate_chip, validate_service_chip
from flageval_api import DOMAINS, PROJECT_USER_ID, InputError, base_url, checked_object, request_id_valid


RUN_KIND = "flageval_formal_run"
GATE_KIND = "accuracy_gate_flageval"
GATE_SCHEMA = 8
SCALE_MAXIMUM = {"fraction": 1, "percent": 100}


class IncompleteFlagEvalError(ValueError):
    """Platform results are missing, unfinished, or lack complete score coverage."""


def validate_contract(contract, *, require_chip=False):
    if (not isinstance(contract, dict) or type(contract.get("schema_version")) is not int
            or contract["schema_version"] != 1 or contract.get("kind") != "flageval_accuracy_contract"
            or contract.get("metric") != "accuracy" or contract.get("domain") not in DOMAINS):
        raise ValueError("formal FlagEval requires a schema 1 accuracy contract and a supported domain")
    acceptance.require_text(contract, ("api_base_url", "region", "base_model_name", "tokenizer"))
    if require_chip or "chip" in contract:
        validate_chip(contract.get("chip"))
    try:
        canonical_url = base_url(contract["api_base_url"])
    except InputError as exc:
        raise ValueError(str(exc)) from None
    if contract["api_base_url"] != canonical_url:
        raise ValueError("formal FlagEval API base URL must be canonical")
    if not isinstance(contract.get("gen_kwargs"), str):
        raise ValueError("formal FlagEval requires explicit frozen gen_kwargs")
    datasets = contract.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        raise ValueError("formal FlagEval requires at least one frozen full dataset")
    ids, names = set(), set()
    for dataset in datasets:
        if not isinstance(dataset, dict):
            raise ValueError("invalid frozen FlagEval dataset")
        acceptance.require_text(dataset, ("id", "result_name"))
        identifier, name = dataset["id"], dataset["result_name"]
        scale = dataset.get("score_scale")
        if (identifier != identifier.strip() or name != name.strip()
                or identifier in ids or name in names
                or type(dataset.get("expected_samples")) is not int or dataset["expected_samples"] < 1
                or not isinstance(scale, str) or scale not in SCALE_MAXIMUM
                or not valid_score(dataset.get("threshold"), SCALE_MAXIMUM[scale])):
            raise ValueError("invalid frozen FlagEval dataset identity, sample count, scale or threshold")
        ids.add(identifier)
        names.add(name)
    if has_sample_subset(contract) or any(has_sample_subset(dataset) for dataset in datasets):
        raise ValueError("formal FlagEval requires full datasets")


def valid_score(value, maximum):
    return (type(value) in (int, float) and 0 <= value <= maximum
            and (type(value) is int or math.isfinite(value)))


def has_sample_subset(obj):
    return obj.get("doc_ids") not in (None, "", [])


def validate_submission(contract, service, payload, *, require_chip=False):
    """Check the actual formal request before submitting and at gate verification."""
    require_chip = require_chip or "chip" in contract
    validate_contract(contract, require_chip=require_chip)
    observed_service(service)
    if (not isinstance(payload, dict) or type(payload.get("user_id")) is not int
            or payload["user_id"] != PROJECT_USER_ID
            or any(payload.get(key) != contract[key] for key in ("region", "domain"))
            or payload.get("datasets") != [dataset["id"] for dataset in contract["datasets"]]
            or has_sample_subset(payload) or payload.get("api_list") not in (None, "", [])):
        raise ValueError("FlagEval submission differs from the frozen full-dataset request")
    infos = payload.get("eval_infos")
    if not isinstance(infos, list) or len(infos) != 1 or not isinstance(infos[0], dict):
        raise ValueError("formal FlagEval requires exactly one submitted model")
    info = infos[0]
    if require_chip:
        validate_service_chip(info.get("chip"), service)
        if info["chip"] != contract["chip"]:
            raise ValueError("FlagEval chip differs from the frozen chip contract")
    eval_url = service["base_url"]
    if (any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in eval_url)
            or any(ch in eval_url for ch in "?#\\") or info.get("eval_url") != eval_url
            or info.get("model") != service["model_name"]
            or service.get("flageval_tokenizer", service["tokenizer_path"]) != contract["tokenizer"]
            or any(info.get(key) != contract[key] for key in ("tokenizer", "base_model_name", "gen_kwargs"))
            or info.get("cached_only") is not False or has_sample_subset(info)
            or info.get("api_list") not in (None, "", [])):
        raise ValueError("FlagEval request differs from the frozen service or scoring inputs")
    name = info.get("eval_model")
    if not isinstance(name, str) or not re.fullmatch(r"\S+-[0-9a-f]{32}", name):
        raise ValueError("formal FlagEval requires a unique nonce-suffixed eval_model")
    nonce = uuid.UUID(hex=name.rsplit("-", 1)[1])
    if nonce.version != 4:
        raise ValueError("formal FlagEval eval_model must use a UUID4 nonce")


def observed_service(service):
    if (not isinstance(service, dict) or not isinstance(service.get("performance_context"), dict)
            or not isinstance(service.get("launch_config"), dict)):
        raise ValueError("formal FlagEval requires the observed service and launch context")
    acceptance.validate_accuracy_prefix_cache(service)
    stable = acceptance.performance_binding_identity(service)
    digest = service["runtime_evidence_sha256"]
    paths = [path for path, sha in service.get("runtime_evidence_files", {}).items() if sha == digest]
    if len(paths) != 1:
        raise ValueError("formal FlagEval requires a SHA-bound API process identity observation")
    runtime = read_artifact({"path": paths[0], "sha256": digest})
    pid, identity, namespace, scope = (runtime.get(key) for key in
                                       ("pid", "process_identity", "pid_namespace", "declared_scope"))
    if (runtime.get("kind") != "process_identity" or type(pid) is not int or pid <= 0
            or service.get("api_pid", pid) != pid
            or any(not isinstance(obj, dict) for obj in (identity, namespace, scope))):
        raise ValueError("FlagEval runtime evidence does not identify the observed API process")
    boot_id, start, cmdline = (identity.get(key) for key in ("boot_id", "start_ticks", "cmdline_sha256"))
    pid_namespace = namespace.get("target_pid_namespace")
    acceptance.require_text(scope, ("container",))
    if (scope.get("host") != service["host"] or scope.get("pid_scope") not in ("host", "container")
            or service.get("optimization_container_id", scope["container"]) != scope["container"]
            or not request_id_valid(boot_id) or type(start) is not int or start < 0
            or not isinstance(cmdline, str) or not re.fullmatch(r"[0-9a-f]{64}", cmdline)
            or not isinstance(pid_namespace, str) or not re.fullmatch(r"pid:\[[0-9]+\]", pid_namespace)):
        raise ValueError("FlagEval runtime evidence lacks the confirmed container and API process identity")
    try:
        observed_at = datetime.fromisoformat(runtime["observed_at"].replace("Z", "+00:00"))
    except (AttributeError, KeyError, ValueError):
        raise ValueError("FlagEval requires an observed API process timestamp") from None
    if observed_at.utcoffset() is None:
        raise ValueError("FlagEval requires a time zone on the API process observation")
    process = (service["service_instance_id"], pid, scope, boot_id, start, cmdline, pid_namespace)
    return stable, process, observed_at


def validate_service_pair(before, current, *, require_fresh=True):
    old_stable, old_process, old_time = observed_service(before)
    new_stable, new_process, new_time = observed_service(current)
    if (old_stable != new_stable or old_process != new_process
            or before.get("api_pid") != current.get("api_pid")):
        raise ValueError("FlagEval service instance, endpoint, or stable runtime identity changed")
    if new_time < old_time or (require_fresh and new_time == old_time):
        raise ValueError("FlagEval requires a fresh post-evaluation API process observation")


def read_artifact(ref):
    try:
        return checked_object(ref, "formal FlagEval artifact")
    except InputError as exc:
        raise ValueError(f"FlagEval artifact content changed or reference is invalid: {exc}") from None


def successful_code(data, *, required=True):
    code = data.get("err_code", None if required else 0)
    return type(code) is int and code == 0


def verify_submission(receipt, contract, service, request_id):
    if (type(receipt.get("schema_version")) is not int or receipt["schema_version"] != 1
            or receipt.get("kind") != "submission" or receipt.get("submission_state") != "submitted"
            or receipt.get("domain") != contract["domain"] or receipt.get("base_url") != contract["api_base_url"]):
        raise ValueError("FlagEval receipt does not identify the successful formal submission")
    formal = receipt["formal"]
    name = formal["eval_model"]
    request, response = receipt["request"], receipt["response"]
    if not isinstance(request, dict) or not isinstance(response, dict):
        raise ValueError("FlagEval receipt requires native submission request and response objects")
    infos = request.get("eval_infos")
    if (not isinstance(infos, list) or len(infos) != 1 or not isinstance(infos[0], dict)
            or "eval_url" in infos[0] or infos[0].get("eval_model") != name):
        raise ValueError("FlagEval receipt lacks the matching single submitted request")
    payload = dict(request, eval_infos=[dict(infos[0], eval_url=formal["eval_url"])])
    policy = receipt.get("chip_policy_version")
    if policy is not None and (type(policy) is not int or policy != CHIP_POLICY_VERSION):
        raise ValueError("unsupported FlagEval chip policy version")
    validate_submission(contract, service, payload, require_chip=policy is not None)

    raw, accepted = response.get("results"), receipt.get("requests")
    if (not successful_code(response) or not isinstance(raw, list) or len(raw) != 1
            or not isinstance(accepted, list) or len(accepted) != 1):
        raise ValueError("FlagEval receipt requires exactly one accepted platform task")
    for item in (raw[0], accepted[0]):
        if (not isinstance(item, dict) or item.get("request_id") != request_id
                or item.get("eval_model") != name or type(item.get("rank")) is not int or item["rank"] != 0
                or type(item.get("batch_id")) is not int or item["batch_id"] < 0):
            raise ValueError("FlagEval accepted task does not match its formal submission")
    if (not successful_code(raw[0]) or raw[0]["batch_id"] != accepted[0]["batch_id"]
            or accepted[0].get("eval_model_redacted") is not False):
        raise ValueError("FlagEval accepted task does not match the native platform receipt")
    return name


def platform_response(ref, kind, request_id):
    evidence = read_artifact(ref)
    response = evidence.get("response")
    if (type(evidence.get("schema_version")) is not int or evidence["schema_version"] != 1
            or evidence.get("kind") != kind or evidence.get("request_id") != request_id
            or not isinstance(response, dict) or response.get("request_id", request_id) != request_id):
        raise ValueError("FlagEval platform evidence was not collected for the accepted request")
    return response


def dataset_scores(contract, progress, results, name):
    datasets = contract["datasets"]
    count = len(datasets)
    if (not successful_code(progress, required=False) or progress.get("status") != "S"
            or progress.get("finished") is not True or progress.get("datasets_progress") != f"{count}/{count}"):
        raise IncompleteFlagEvalError("FlagEval progress does not confirm every dataset finished successfully")
    models = results.get("eval_results")
    if not successful_code(results) or not isinstance(models, dict) or set(models) != {name}:
        raise IncompleteFlagEvalError("FlagEval results do not identify the accepted model alone")
    model = models[name]
    details = model.get("details") if isinstance(model, dict) and model.get("status") == "S" else None
    if not isinstance(details, list) or len(details) != count:
        raise IncompleteFlagEvalError("FlagEval results do not cover every frozen dataset")
    by_name = {}
    for detail in details:
        label = detail.get("dataset") if isinstance(detail, dict) else None
        if not isinstance(label, str) or label in by_name:
            raise IncompleteFlagEvalError("FlagEval result dataset names are missing or duplicated")
        by_name[label] = detail

    scores = []
    for dataset in datasets:
        detail = by_name.get(dataset["result_name"], {})
        total, cached, score = (detail.get(key) for key in ("totalCount", "cachedCount", contract["metric"]))
        if (detail.get("status") != "S" or type(total) is not int or total != dataset["expected_samples"]
                or type(cached) is not int or not 0 <= cached <= total
                or not valid_score(score, SCALE_MAXIMUM[dataset["score_scale"]])):
            raise IncompleteFlagEvalError(
                f"FlagEval dataset {dataset['result_name']} lacks a successful score with exact declared coverage")
        binding = {key: dataset[key] for key in ("id", "result_name", "expected_samples", "score_scale", "threshold")}
        scores.append(dict(binding, score=score, total_count=total, cached_count=cached))
    return scores


def verify_run_record(record):
    """Return the measured service and the complete score summary, even below threshold."""
    if (not isinstance(record, dict) or type(record.get("schema_version")) is not int
            or record["schema_version"] != 1 or record.get("kind") != RUN_KIND
            or not request_id_valid(record.get("request_id"))):
        raise ValueError("invalid formal FlagEval run record")
    request_id = record["request_id"]
    refs = record.get("artifacts")
    if not isinstance(refs, dict) or set(refs) != {"submission", "service_after", "progress", "results"}:
        raise ValueError("formal FlagEval run must bind the submission, service, progress and results artifacts")
    receipt = read_artifact(refs["submission"])
    formal = receipt.get("formal")
    if not isinstance(formal, dict) or set(formal) != {"contract", "service_before", "eval_model", "eval_url"}:
        raise ValueError("FlagEval submission receipt lacks frozen formal evidence")
    contract = read_artifact(formal["contract"])
    validate_contract(contract)
    before, after = read_artifact(formal["service_before"]), read_artifact(refs["service_after"])
    validate_service_pair(before, after)
    name = verify_submission(receipt, contract, before, request_id)
    progress = platform_response(refs["progress"], "flageval_progress", request_id)
    results = platform_response(refs["results"], "flageval_results", request_id)
    scores = dataset_scores(contract, progress, results, name)
    limiting = min(scores, key=lambda row: (row["score"] - row["threshold"]) / SCALE_MAXIMUM[row["score_scale"]])
    summary = {"request_id": request_id, "metric": contract["metric"], "dataset_scores": scores,
                   "limiting_dataset": limiting["id"], "score_scale": limiting["score_scale"],
                   "score": limiting["score"], "threshold": limiting["threshold"],
                   "criterion": "score_greater_than_or_equal_to_threshold"}
    # Keep old receipts/gates verifiable without inventing historical chip metadata.
    if "chip" in contract:
        summary.update(chip=contract["chip"], chip_policy_version=CHIP_POLICY_VERSION,
                       chip_verification="service_manifest_matched")
    return after, summary


def require_passing(summary):
    failures = [row["result_name"] for row in summary["dataset_scores"] if row["score"] < row["threshold"]]
    if failures:
        raise ValueError("FlagEval accuracy below the frozen threshold for: " + ", ".join(failures))
