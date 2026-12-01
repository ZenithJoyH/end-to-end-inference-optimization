#!/usr/bin/env python3
"""Submit FlagEval jobs and collect platform evidence in a private run directory."""

import argparse
import hashlib
import http.client
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from flageval_chip import CHIP_POLICY_VERSION, validate_chip, validate_service_chip


RECEIPT = "flageval-run.json"
FORMAL_RECEIPT = "flageval-formal-run.json"
DOMAINS = ("NLP", "MM")
STATES = ("R", "S", "F", "C")
HTTP_TIMEOUT = 30
PROJECT_USER_ID = 2714
SECRET_FIELDS = {"api_key", "api_key_env", "authorization"}


class FlagEvalError(Exception):
    """An error whose message may be displayed without platform response data."""


class InputError(FlagEvalError):
    """An invalid local input or a run directory that cannot be reused."""


class TemporaryAPIError(FlagEvalError):
    """A transport or upstream failure that wait can retry."""


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def json_number(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("nonfinite JSON number")
    return number


def parse_json(contents):
    return json.loads(contents, object_pairs_hook=json_object,
                      parse_constant=json_number, parse_float=json_number)


def capture_object(path, label):
    try:
        path = path.resolve(strict=True)
        contents = path.read_bytes()
        data = parse_json(contents)
    except (ValueError, OSError, RuntimeError):
        raise InputError(f"Could not read {label} as a JSON object.") from None
    if not isinstance(data, dict):
        raise InputError(f"{label} must be a JSON object.")
    return data, {"path": str(path), "sha256": hashlib.sha256(contents).hexdigest()}


def checked_object(ref, label):
    if not isinstance(ref, dict) or not isinstance(ref.get("path"), str) or not Path(ref["path"]).is_absolute():
        raise InputError(f"Invalid {label} reference.")
    data, current_ref = capture_object(Path(ref["path"]), label)
    if current_ref != ref:
        raise InputError(f"Frozen {label} has changed.")
    return data


def write_private(path, data, *, create=False):
    # A complete 0600 file is published atomically. link() reserves the run
    # before submission without clobbering concurrent or interrupted runs.
    contents = (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8")
    descriptor, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())
        if create:
            os.link(tmp, path)
        else:
            os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return {"path": str(path.resolve()), "sha256": hashlib.sha256(contents).hexdigest()}


def redact(data, secrets=(), drop_fields=SECRET_FIELDS):
    if isinstance(data, dict):
        return {key: (value if key == "request_id" and request_id_valid(value)
                      else redact(value, secrets, drop_fields))
                for key, value in data.items() if key.lower() not in drop_fields and key not in secrets}
    if isinstance(data, list):
        return [redact(item, secrets, drop_fields) for item in data]
    if isinstance(data, str):
        for secret in secrets:
            data = data.replace(secret, "[redacted]")
    return data


def base_url(value):
    if not value or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value) or "?" in value or "#" in value:
        raise InputError("Supply a credential-free HTTP(S) base URL with --base-url or FLAGEVAL_BASE_URL.")
    try:
        split = urlsplit(value)
        port = split.port
        if (split.scheme in ("http", "https") and split.hostname and split.username is None
                and (port is None or port > 0) and value.isascii() and "\\" not in value):
            return value.rstrip("/")
    except ValueError:
        pass
    raise InputError("Invalid FlagEval base URL. Use a credential-free HTTP(S) URL.")


class Client:
    def __init__(self, url):
        self.url = url
        self.opener = urllib.request.build_opener(NoRedirects())

    def post(self, endpoint, payload, timeout=HTTP_TIMEOUT):
        request = urllib.request.Request(
            self.url + endpoint, data=json.dumps(payload, allow_nan=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"}, method="POST",
        )
        try:
            with self.opener.open(request, timeout=timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            error.close()
            failure = TemporaryAPIError if error.code in (408, 429) or 500 <= error.code < 600 else FlagEvalError
            raise failure(f"{endpoint} returned HTTP {error.code}.") from None
        except (OSError, http.client.HTTPException, ValueError):
            raise TemporaryAPIError(f"{endpoint} transport failed.") from None
        try:
            data = parse_json(body)
        except (ValueError, RecursionError):
            raise FlagEvalError(f"{endpoint} returned invalid JSON.") from None
        if not isinstance(data, dict):
            raise FlagEvalError(f"{endpoint} returned a non-object response.")
        return data


def text_value(value):
    return isinstance(value, str) and bool(value.strip())


def display_label(value):
    # Print ordinary platform dataset labels and omit unrestricted text and URLs.
    if isinstance(value, str) and "://" not in value and re.fullmatch(r"[\w .:+/@-]{1,128}", value):
        return value
    return None


def request_id_valid(value):
    if not isinstance(value, str):
        return False
    try:
        return str(uuid.UUID(value)) == value.lower()
    except ValueError:
        return False


def submission_payload(path):
    payload, _ = capture_object(path, "submission config")
    if payload.get("domain") not in DOMAINS:
        raise InputError("Submission domain must be NLP or MM.")
    user_id = payload.setdefault("user_id", PROJECT_USER_ID)
    if type(user_id) is not int or user_id != PROJECT_USER_ID:
        raise InputError(f"Submission user_id must be the integer {PROJECT_USER_ID}.")
    datasets = payload.get("datasets")
    if not isinstance(datasets, list) or not datasets or not all(text_value(name) for name in datasets):
        raise InputError("Submission datasets must be a nonempty list of nonempty names.")
    infos = payload.get("eval_infos")
    if not isinstance(infos, list) or not infos:
        raise InputError("Submission config requires a nonempty eval_infos list.")
    names = set()
    for index, info in enumerate(infos, start=1):
        if not isinstance(info, dict):
            raise InputError(f"eval_infos entry {index} must be an object.")
        for field in ("eval_model", "model", "base_model_name", "eval_url"):
            if not text_value(info.get(field)):
                raise InputError(f"eval_infos entry {index} requires a nonempty {field}.")
        if not isinstance(info.get("tokenizer"), str):
            raise InputError(f"eval_infos entry {index} requires a tokenizer string.")
        if not isinstance(info.get("gen_kwargs"), str):
            raise InputError(f"eval_infos entry {index} requires an explicit gen_kwargs string.")
        try:
            validate_chip(info.get("chip"))
        except ValueError as error:
            raise InputError(f"eval_infos entry {index}: {error}") from None
        if info["eval_model"] in names:
            raise InputError("eval_model values must be distinct within a submission.")
        names.add(info["eval_model"])
    secrets = set()
    for index, info in enumerate(infos, start=1):
        if "api_key_env" in info:
            env_name = info.pop("api_key_env")
            if "api_key" in info:
                raise InputError(f"eval_infos entry {index} must choose one API key source.")
            if not isinstance(env_name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", env_name):
                raise InputError(f"eval_infos entry {index} has an invalid API key environment reference.")
            info["api_key"] = os.environ.get(env_name)
            if not text_value(info["api_key"]):
                raise InputError(f"eval_infos entry {index} references an unset or empty API key.")
        if "api_key" in info and not isinstance(info["api_key"], str):
            raise InputError(f"eval_infos entry {index} requires a string API key.")
        if info.get("api_key"):
            secrets.add(info["api_key"])
    return payload, sorted(secrets, key=len, reverse=True)


def accepted_request(item):
    return (isinstance(item, dict) and request_id_valid(item.get("request_id"))
            and type(item.get("batch_id")) is int and type(item.get("rank")) is int
            and text_value(item.get("eval_model")))


def submission_results(response, expected):
    code = response.get("err_code")
    entries = response.get("results", [])
    if not isinstance(entries, list):
        return "unknown", []
    malformed = type(code) is not int or (code == 0 and len(entries) < expected)
    requests = []
    rejected = False
    seen_ids = set()
    for item in entries:
        item_code = item.get("err_code") if isinstance(item, dict) else None
        if type(item_code) is not int:
            malformed = True
        elif item_code != 0:
            rejected = True
        elif not accepted_request(item) or item["request_id"].lower() in seen_ids:
            malformed = True
        else:
            seen_ids.add(item["request_id"].lower())
            requests.append({field: item[field] for field in ("request_id", "batch_id", "eval_model", "rank")})
    if requests:
        return ("partial" if rejected or malformed or code != 0 else "submitted"), requests
    if malformed:
        return "unknown", []
    return ("rejected" if rejected or code != 0 else "unknown"), []


def report(**data):
    print(json.dumps(data, allow_nan=False), flush=True)


def warn(message):
    print(message, file=sys.stderr)


def prepare_formal_submission(payload, contract_path, service_path, url):
    from flageval_gate import validate_submission

    contract, contract_ref = capture_object(contract_path, "formal contract")
    service, service_ref = capture_object(service_path, "starting service manifest")
    if contract.get("api_base_url") != url:
        raise InputError("The FlagEval API base URL must match the frozen formal contract.")
    if len(payload["eval_infos"]) != 1:
        raise InputError("Formal submission requires exactly one eval_infos entry.")
    info = payload["eval_infos"][0]
    info["eval_model"] += "-" + uuid.uuid4().hex
    try:
        validate_submission(contract, service, payload, require_chip=True)
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        raise InputError("Formal submission does not match the frozen contract or starting service manifest.") from None
    return {"contract": contract_ref, "service_before": service_ref,
            "eval_model": info["eval_model"], "eval_url": info["eval_url"]}


def request_snapshot(payload, secrets, *, formal):
    drop_fields = SECRET_FIELDS | {"eval_url"}
    snapshot = redact(payload, secrets, drop_fields)
    # Chip identity is public evaluation metadata, including for ordinary runs.
    for info, saved_info in zip(payload["eval_infos"], snapshot["eval_infos"]):
        saved_info["chip"] = info["chip"]
    if formal:
        # The validated scope and task identities must survive incidental
        # overlap with API key text, just as request UUIDs do.
        for field in ("user_id", "domain", "region", "datasets"):
            snapshot[field] = payload[field]
        info = payload["eval_infos"][0]
        saved_info = redact(info, secrets, drop_fields)
        for field in ("eval_model", "model", "tokenizer", "base_model_name", "gen_kwargs", "cached_only", "chip"):
            saved_info[field] = info[field]
        snapshot["eval_infos"] = [saved_info]
    return snapshot


def submit(client, run_dir, config, *, formal_contract=None, service_manifest=None):
    if formal_contract is not None and service_manifest is None:
        raise InputError("Formal submission requires both --formal-contract and --service-manifest.")
    payload, secrets = submission_payload(config)
    record = {"schema_version": 1, "kind": "submission", "base_url": client.url,
              "domain": payload["domain"], "submission_state": "submitting",
              "chip_policy_version": CHIP_POLICY_VERSION,
              "chip_verification": "explicit_label_only",
              "requests": []}
    if formal_contract is not None:
        formal = prepare_formal_submission(payload, formal_contract, service_manifest, client.url)
        record["formal"] = formal
        record["chip_verification"] = "service_manifest_matched"
    elif service_manifest is not None:
        service, service_ref = capture_object(service_manifest, "chip service manifest")
        if len(payload["eval_infos"]) != 1:
            raise InputError("A chip service manifest must identify exactly one eval_infos entry.")
        info = payload["eval_infos"][0]
        try:
            validate_service_chip(info["chip"], service)
            if info["model"] != service.get("model_name") or info["eval_url"] != service.get("base_url"):
                raise ValueError("chip service manifest identifies a different model or endpoint")
        except ValueError as error:
            raise InputError(str(error)) from None
        record["chip_service"] = service_ref
        record["chip_verification"] = "service_manifest_matched"
    record["request"] = request_snapshot(payload, secrets, formal=formal_contract is not None)
    run_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = run_dir / RECEIPT
    try:
        write_private(path, record, create=True)
    except FileExistsError:
        raise InputError("This run directory already has a FlagEval receipt. Check it before proceeding.") from None
    if formal_contract is not None:
        try:
            checked_object(formal["contract"], "formal contract")
            checked_object(formal["service_before"], "starting service manifest")
        except InputError:
            record["submission_state"] = "rejected"
            write_private(path, record)
            raise
    elif "chip_service" in record:
        try:
            checked_object(record["chip_service"], "chip service manifest")
        except InputError:
            record["submission_state"] = "rejected"
            write_private(path, record)
            raise
    try:
        response = client.post("/evaluation", payload)
    except (FlagEvalError, KeyboardInterrupt):
        record["submission_state"] = "unknown"
        write_private(path, record)
        warn("Submission outcome is unknown. Check the platform for existing requests.")
        raise

    state, requests = submission_results(response, expected=len(payload["eval_infos"]))
    if state == "submitted" and formal_contract is not None:
        if len(requests) != 1 or requests[0]["rank"] != 0 or requests[0]["eval_model"] != record["formal"]["eval_model"]:
            state = "partial"
            warn("Platform acceptance does not match the single formal task identity.")
    safe_requests = [{key: request[key] for key in ("request_id", "batch_id", "rank")} for request in requests]
    receipt_requests = []
    safe_response = redact(response, secrets)
    formal_accepted = state == "submitted" and formal_contract is not None
    for safe, raw in zip(safe_requests, requests):
        model = raw["eval_model"] if formal_accepted else redact(raw["eval_model"], secrets)
        receipt_requests.append({**safe, "eval_model": model, "eval_model_redacted": model != raw["eval_model"]})
    if formal_accepted:
        accepted_item = redact(response["results"][0], secrets)
        safe_response.update(err_code=0, results=[{**accepted_item, **requests[0], "err_code": 0}])
    record.update(submission_state=state, response=safe_response, requests=receipt_requests)
    try:
        write_private(path, record)
    except OSError:
        report(event="submit_receipt_error", requests=safe_requests)
        raise
    report(event="submit", submission_state=state, requests=safe_requests)
    return 0 if state == "submitted" else 1


def select_requests(client, run_dir, request_id, domain):
    if request_id is not None and not request_id_valid(request_id):
        raise InputError("--request-id must be a UUID.")
    if domain is not None and request_id is None:
        raise InputError("Read-only observation requires both --request-id and --domain.")

    path = run_dir / RECEIPT
    if domain is not None:
        run_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        observation = {"schema_version": 1, "kind": "observation", "base_url": client.url,
                       "domain": domain, "request_id": request_id}
        try:
            write_private(path, observation, create=True)
        except FileExistsError:
            pass
    record, ref = capture_object(path, "FlagEval run receipt")
    if record.get("schema_version") != 1 or record.get("domain") not in DOMAINS:
        raise InputError("Unsupported or invalid FlagEval run receipt.")
    if record.get("base_url") != client.url:
        raise InputError("The base URL must match the FlagEval run receipt.")
    if record.get("kind") == "observation":
        if (domain is not None and domain == record["domain"] and request_id == record.get("request_id")):
            return record, ref, [{"request_id": request_id}]
        raise InputError("Use the --request-id and --domain recorded for this observation directory.")
    if record.get("kind") != "submission" or domain is not None:
        raise InputError("Use a separate run directory for read-only observation.")
    requests = record.get("requests")
    if not isinstance(requests, list) or not all(accepted_request(item) for item in requests):
        raise InputError("Invalid request list in FlagEval run receipt.")
    selected = [item for item in requests if request_id is None or item["request_id"] == request_id]
    if not selected:
        raise InputError("No accepted request matches the run receipt. Check the platform for existing requests.")
    return record, ref, selected


def check_code(response, endpoint, *, required=True):
    if "err_code" not in response and not required:
        return
    code = response.get("err_code")
    if type(code) is not int:
        raise FlagEvalError(f"{endpoint} returned an invalid error code.")
    if code != 0:
        raise FlagEvalError(f"{endpoint} returned platform error code {code}.")


def get_progress(client, run_dir, request_id, domain, timeout=HTTP_TIMEOUT):
    data = client.post("/evaluation_progress", {"request_id": request_id, "domain": domain}, timeout)
    write_private(run_dir / f"progress-{request_id}.json", redact(data))
    check_code(data, "/evaluation_progress", required=False)
    status = data.get("status")
    finished = data.get("finished")
    if (status not in STATES or type(finished) is not bool
            or (status == "S" and not finished) or (status == "R" and finished)):
        raise FlagEvalError("/evaluation_progress returned inconsistent or missing status and finished fields.")
    summary = {"request_id": request_id, "status": status, "finished": finished}
    if type(data.get("all_within_threshold")) is bool:
        summary["all_within_threshold"] = data["all_within_threshold"]
    running_dataset = display_label(data.get("running_dataset"))
    if running_dataset is not None:
        summary["running_dataset"] = running_dataset
    for field in ("datasets_progress", "running_progress"):
        value = data.get(field)
        if (type(value) in (int, float)
                or (isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}/[0-9]{1,12}", value))):
            summary[field] = value
    return summary, data


def progress(client, run_dir, domain, requests, *, interval=None, timeout=None):
    remaining = [item["request_id"] for item in requests]
    last = {}
    transient = {}
    failed = False
    deadline = None if timeout is None else time.monotonic() + timeout
    while remaining:
        running = []
        for request_id in remaining:
            request_timeout = HTTP_TIMEOUT
            if deadline is not None:
                left = deadline - time.monotonic()
                if left <= 0:
                    warn("Wait reached its deadline. Run wait again to continue observing.")
                    return 124
                request_timeout = min(request_timeout, left)
            try:
                summary, _ = get_progress(client, run_dir, request_id, domain, request_timeout)
            except FlagEvalError as error:
                if str(error) != transient.get(request_id):
                    warn(f"{request_id} {error}")
                if deadline is not None and time.monotonic() >= deadline:
                    warn("Wait reached its deadline. Run wait again to continue observing.")
                    return 124
                if deadline is not None and isinstance(error, TemporaryAPIError):
                    transient[request_id] = str(error)
                    running.append(request_id)
                    continue
                failed = True
                continue
            transient.pop(request_id, None)
            if summary != last.get(request_id):
                report(event="progress", **summary)
                last[request_id] = summary
            if summary["status"] in ("F", "C"):
                failed = True
            if summary["status"] == "R":
                running.append(request_id)
        if deadline is None or not running:
            break
        remaining = running
        delay = deadline - time.monotonic()
        if delay > 0:
            time.sleep(min(interval, delay))
    return 1 if failed else 0


def report_details(data, expected_model):
    check_code(data, "/evaldiffs")
    models = data.get("eval_results")
    if not isinstance(models, dict) or not models or (expected_model and expected_model not in models):
        raise FlagEvalError("/evaldiffs has no matching ready result. Run collect again to refresh it.")
    rows = []
    complete = True
    thresholds = []
    for model_index, entry in enumerate(models.values(), start=1):
        details = entry.get("details") if isinstance(entry, dict) else None
        if not isinstance(details, list) or not details:
            complete = False
            continue
        if entry.get("status") != "S":
            complete = False
        for dataset_index, row in enumerate(details, start=1):
            if not isinstance(row, dict):
                row = {}
            accuracy = row.get("accuracy")
            scored = type(accuracy) is int or (type(accuracy) is float and math.isfinite(accuracy))
            if row.get("status") != "S" or not text_value(row.get("dataset")) or not scored or row.get("totalCount") == 0:
                complete = False
            summary = {"model_index": model_index, "dataset_index": dataset_index,
                       "dataset": display_label(row.get("dataset")),
                       "accuracy": accuracy if scored else None}
            for field in ("totalCount", "cachedCount"):
                value = row.get(field)
                summary[field] = value if type(value) is int and value >= 0 else None
            rows.append(summary)
        thresholds.append(entry.get("all_within_threshold"))
    within_threshold = None
    if any(value is False for value in thresholds):
        within_threshold = False
    elif len(thresholds) == len(models) and all(value is True for value in thresholds):
        within_threshold = True
    return {"ready": complete, "models": len(models), "dataset_rows": rows,
            "all_within_threshold": within_threshold}


def prepare_formal_collection(run_dir, record, submission_ref, requests, service_path):
    from flageval_gate import validate_service_pair, verify_submission

    receipt_path = run_dir / FORMAL_RECEIPT
    if receipt_path.exists() or receipt_path.is_symlink():
        raise InputError("Formal evidence already exists for this run directory.")
    formal = record["formal"]
    if (not isinstance(formal, dict) or set(formal) != {"contract", "service_before", "eval_model", "eval_url"}
            or not text_value(formal.get("eval_model")) or not text_value(formal.get("eval_url"))
            or record.get("submission_state") != "submitted" or len(record["requests"]) != 1
            or len(requests) != 1 or requests[0]["rank"] != 0 or requests[0]["eval_model"] != formal["eval_model"]):
        raise InputError("Formal collection requires one accepted request with the original formal task identity.")
    contract = checked_object(formal["contract"], "formal contract")
    if contract.get("api_base_url") != record["base_url"]:
        raise InputError("The FlagEval API base URL must match the frozen formal contract.")
    before = checked_object(formal["service_before"], "starting service manifest")
    after, after_ref = capture_object(service_path, "current service manifest")
    if after_ref["path"] == formal["service_before"]["path"]:
        raise InputError("Formal collection requires a separate current service manifest.")
    try:
        verify_submission(record, contract, before, requests[0]["request_id"])
        validate_service_pair(before, after)
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        raise InputError("Frozen submission or current service manifest failed formal identity validation.") from None
    return {"submission": submission_ref, "contract": formal["contract"],
            "service_before": formal["service_before"], "service_after": after_ref}


def finalize_formal_collection(run_dir, request_id, progress_data, result_data, refs):
    from flageval_gate import verify_run_record

    for field, label in (("submission", "submission receipt"), ("contract", "formal contract"),
                         ("service_before", "starting service manifest"), ("service_after", "current service manifest")):
        checked_object(refs[field], label)
    evidence_dir = run_dir / f"formal-evidence-{uuid.uuid4().hex}"
    evidence_dir.mkdir(mode=0o700)
    artifacts = {key: refs[key] for key in ("submission", "service_after")}
    for name, response in (("progress", progress_data), ("results", result_data)):
        evidence = {"schema_version": 1, "kind": f"flageval_{name}", "request_id": request_id, "response": response}
        artifacts[name] = write_private(evidence_dir / f"{name}.json", evidence, create=True)
    final = {"schema_version": 1, "kind": "flageval_formal_run", "request_id": request_id, "artifacts": artifacts}
    try:
        verify_run_record(final)
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        raise FlagEvalError("Collected evidence failed formal run validation. Review the artifacts before collecting again.") from None
    try:
        write_private(run_dir / FORMAL_RECEIPT, final, create=True)
    except FileExistsError:
        raise InputError("Formal evidence already exists for this run directory.") from None


def collect(client, run_dir, record, submission_ref, requests, *, service_manifest=None):
    formal = "formal" in record
    if formal != (service_manifest is not None):
        raise InputError("Use --service-manifest for formal collection and omit it for ordinary collection.")
    formal_refs = prepare_formal_collection(run_dir, record, submission_ref, requests, service_manifest) if formal else None
    domain = record["domain"]
    failed = False
    for item in requests:
        request_id = item["request_id"]
        try:
            summary, progress_data = get_progress(client, run_dir, request_id, domain)
            if summary["status"] != "S":
                raise FlagEvalError(f"Collection requires status S. Current status is {summary['status']}.")
            data = client.post("/evaldiffs", {"request_id": request_id})
            try:
                expected_model = None if item.get("eval_model_redacted") else item.get("eval_model")
                result = report_details(data, expected_model)
            except FlagEvalError:
                write_private(run_dir / f"evaldiffs-{request_id}.incomplete.json", redact(data))
                raise
            extension = ".json" if result["ready"] else ".incomplete.json"
            write_private(run_dir / f"evaldiffs-{request_id}{extension}", redact(data))
            report(event="collect", request_id=request_id, **result)
            if not result["ready"]:
                raise FlagEvalError("/evaldiffs has an incomplete report. Run collect again to refresh it.")
            if formal:
                finalize_formal_collection(run_dir, request_id, progress_data, data, formal_refs)
                report(event="formal_collect", request_id=request_id)
        except FlagEvalError as error:
            warn(f"{request_id} {error}")
            failed = True
    return 1 if failed else 0


def positive_seconds(value):
    try:
        number = json_number(value)
    except ValueError:
        return None
    return number if number > 0 else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.environ.get("FLAGEVAL_BASE_URL"),
                        help="FlagEval API base URL, defaults to FLAGEVAL_BASE_URL")
    commands = parser.add_subparsers(dest="command", required=True)
    submit_parser = commands.add_parser("submit", help="submit a new evaluation batch once")
    submit_parser.add_argument("--config", required=True, type=Path)
    submit_parser.add_argument("--run-dir", required=True, type=Path)
    submit_parser.add_argument("--formal-contract", type=Path, help="frozen formal FlagEval contract")
    submit_parser.add_argument("--service-manifest", type=Path,
                               help="observed service evidence; binds chip/model/endpoint, required for formal")
    for name, purpose in (("progress", "fetch one progress snapshot"),
                          ("wait", "observe until a terminal state or deadline"),
                          ("collect", "collect results after successful progress")):
        command = commands.add_parser(name, help=purpose)
        command.add_argument("--run-dir", required=True, type=Path)
        command.add_argument("--request-id", help="select a single request UUID")
        command.add_argument("--domain", choices=DOMAINS, help="observe a known request in a separate run directory")
        if name == "wait":
            command.add_argument("--interval", default="15", help="seconds between polls, defaults to 15")
            command.add_argument("--timeout", default="3600", help="wait deadline in seconds, defaults to 3600")
        if name == "collect":
            command.add_argument("--service-manifest", type=Path, help="new service evidence for formal collection")
    args = parser.parse_args(argv)
    try:
        client = Client(base_url(args.base_url))
        if args.command == "submit":
            return submit(client, args.run_dir, args.config, formal_contract=args.formal_contract,
                          service_manifest=args.service_manifest)
        interval = timeout = None
        if args.command == "wait":
            interval = positive_seconds(args.interval)
            timeout = positive_seconds(args.timeout)
            if interval is None or timeout is None:
                raise InputError("Wait interval and timeout must be finite positive seconds.")
        if args.command == "collect" and args.domain is not None and args.service_manifest is not None:
            raise InputError("External request observation does not support formal service binding.")
        record, submission_ref, requests = select_requests(client, args.run_dir, args.request_id, args.domain)
        if args.command == "collect":
            return collect(client, args.run_dir, record, submission_ref, requests, service_manifest=args.service_manifest)
        return progress(client, args.run_dir, record["domain"], requests, interval=interval, timeout=timeout)
    except InputError as error:
        warn(str(error))
        return 2
    except FlagEvalError as error:
        warn(str(error))
        return 1
    except OSError:
        warn("Could not access the FlagEval run directory or its artifacts.")
        return 1
    except KeyboardInterrupt:
        warn("Stopped the local FlagEval command.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
