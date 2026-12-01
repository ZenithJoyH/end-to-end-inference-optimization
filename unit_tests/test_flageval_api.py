"""FlagEval CLI protocol regressions with an in-process HTTP transport double."""

import contextlib
import hashlib
import io
import json
import os
import stat
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation" / "accuracy"))
import acceptance
import flageval_api as api
import flageval_gate


BASE = "https://flageval.example.test/api"
FIRST = "11111111-2222-3333-4444-555555555555"
SECOND = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
SECRET = "test-secret\n以下:$`&!?"
SIGNED_URL = "https://reports.example.test/samples?signature=private-signature"


def accepted(request_id=FIRST, model="candidate", rank=1):
    return {"request_id": request_id, "eval_model": model, "rank": rank,
            "batch_id": 31, "err_code": 0, "err_msg": ""}


def submission(*items, code=0):
    return {"err_code": code, "err_msg": "", "results": list(items)}


def running():
    return {"status": "R", "finished": False, "running_progress": "596/1192",
            "datasets_progress": "0/2", "running_dataset": "MMBench"}


def success():
    return {"status": "S", "finished": True, "datasets_progress": "2/2",
            "all_within_threshold": None}


def result(*, second_score=78.3, second_count=100):
    return {"err_code": 0, "eval_results": {"candidate": {
        "status": "S", "all_within_threshold": False, "evallogUrl": SIGNED_URL,
        "details": [
            {"status": "S", "dataset": "MMBench", "accuracy": 90.9, "totalCount": 1000,
             "cachedCount": 1000, "samplesUrl": SIGNED_URL, "rawDetails": {"score": 90.9}},
            {"status": "S", "dataset": "MMStar", "accuracy": second_score,
             "totalCount": second_count, "cachedCount": 0},
        ],
    }}}


class FlagEvalAPITest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = self.root / "config.json"
        self.run_dir = self.root / "run"
        self.receipt = self.run_dir / api.RECEIPT
        self.write_config()

    def write_config(self, names=("candidate",)):
        self.config.write_text(json.dumps({
            "domain": "MM", "mode": "FlagRelease", "region": "bj", "datasets": ["MMBench", "MMStar"],
            "eval_infos": [{"eval_model": name, "model": "served-model", "tokenizer": "",
                            "chip": "Nvidia-H100",
                            "base_model_name": "comparison-model",
                            "eval_url": "https://model.example.test/v1", "api_key_env": "TEST_MODEL_API_KEY",
                            "gen_kwargs": 'temperature=0,until=["中文:$`"]'} for name in names],
        }))

    def cli(self, command, *args, responses=(), base=BASE, run_dir=None):
        response_queue = iter(responses)
        calls = []

        def open_request(request, *, timeout):
            self.assertEqual(request.get_method(), "POST")
            self.assertEqual(request.headers["Content-type"], "application/json")
            calls.append((request.full_url, json.loads(request.data), timeout))
            response = next(response_queue)
            if callable(response):
                response = response(calls[-1][1])
            if isinstance(response, Exception):
                raise response
            body = response if isinstance(response, bytes) else json.dumps(response).encode()
            return io.BytesIO(body)

        stdout = io.StringIO()
        stderr = io.StringIO()
        argv = (["--base-url", base] if base is not None else []) + [
            command, "--run-dir", str(run_dir or self.run_dir), *args,
        ]
        with patch("urllib.request.OpenerDirector.open", side_effect=open_request), \
                patch.dict(os.environ, {"TEST_MODEL_API_KEY": SECRET, "FLAGEVAL_BASE_URL": BASE}), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = api.main(argv)
        self.assertIs(next(response_queue, None), None, "an expected HTTP response was unused")
        self.assertNotIn(SECRET, stdout.getvalue() + stderr.getvalue())
        self.assertNotIn("private-signature", stdout.getvalue() + stderr.getvalue())
        return code, [json.loads(line) for line in stdout.getvalue().splitlines()], stderr.getvalue(), calls

    def submit(self, *responses, base=BASE):
        return self.cli("submit", "--config", str(self.config), responses=responses, base=base)

    def assert_private(self, path):
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def formal_inputs(self, *, threshold=95):
        config = json.loads(self.config.read_text())
        info = config["eval_infos"][0]
        info.update(eval_url="https://model.example.test/v1/chat/completions", tokenizer="/tokenizer",
                    cached_only=False, api_list="")
        self.config.write_text(json.dumps(config))
        contract = {"schema_version": 1, "kind": "flageval_accuracy_contract", "metric": "accuracy",
                    "region": "bj", "domain": "MM", "api_base_url": BASE, "tokenizer": info["tokenizer"],
                    "base_model_name": info["base_model_name"], "gen_kwargs": info["gen_kwargs"], "chip": info["chip"],
                    "datasets": [
                        {"id": "MMBench", "result_name": "MMBench", "expected_samples": 1000,
                         "score_scale": "percent", "threshold": threshold},
                        {"id": "MMStar", "result_name": "MMStar", "expected_samples": 100,
                         "score_scale": "percent", "threshold": 78.3},
                    ]}
        contract_path = self.root / "formal-contract.json"
        contract_path.write_text(json.dumps(contract))
        service = {"model_name": info["model"], "tokenizer_path": info["tokenizer"], "base_url": info["eval_url"],
                   "host": "example-host", "optimization_container_name": "example-container",
                   "service_instance_id": "observed-instance", "mode": "graph", "image_lineage": "verified",
                   "mount_parity": "passed", "flaggems_vllm_installed": False, "flaggems_vllm_sha256": None,
                   "launch_config": {"enable_prefix_caching": True, "launch_args": ["--enable-prefix-caching"]},
                   "performance_context": {"platform": "nvidia", "device_model": "NVIDIA H100 80GB HBM3", "image_id": "fixture",
                                           "driver_version": "fixture", "device_runtime_version": "fixture",
                                           "device_ids": ["0"], "prefix_cache_state": "cold", "cache_preparation": "fixture"},
                   **{key: "a" * 64 for key in ("model_sha256", "tokenizer_sha256", "engine_sha256",
                                                  "plugin_sha256", "flaggems_sha256")}}
        manifests = []
        for index in (1, 2):
            runtime = {"kind": "process_identity", "pid": 123, "observed_at": f"2026-11-30T01:00:0{index}+00:00",
                       "process_identity": {"boot_id": FIRST, "start_ticks": 100, "cmdline_sha256": "b" * 64},
                       "pid_namespace": {"target_pid_namespace": "pid:[100]"},
                       "declared_scope": {"host": service["host"], "container": "container-id", "pid_scope": "host"}}
            runtime_path = self.root / f"runtime-{index}.json"
            runtime_path.write_text(json.dumps(runtime))
            digest = hashlib.sha256(runtime_path.read_bytes()).hexdigest()
            manifest = self.root / f"service-{index}.json"
            manifest.write_text(json.dumps({**service, "runtime_evidence_sha256": digest,
                                            "runtime_evidence_files": {str(runtime_path.resolve()): digest}}))
            manifests.append(manifest)
        return contract_path, manifests[0], manifests[1]

    def formal_submit(self, contract, before, response):
        return self.cli("submit", "--config", str(self.config), "--formal-contract", str(contract),
                        "--service-manifest", str(before), responses=[response])

    @staticmethod
    def formal_accept(payload):
        return submission(accepted(model=payload["eval_infos"][0]["eval_model"], rank=0))

    def formal_results(self, *, second_count=100):
        model = json.loads(self.receipt.read_text())["formal"]["eval_model"]
        data = result(second_count=second_count)
        data["eval_results"][model] = data["eval_results"].pop("candidate")
        return data

    def test_lifecycle_reuses_request_receipt_and_preserves_private_native_data(self):
        raw = submission(accepted())
        raw["results"][0]["err_msg"] = f"echo {SECRET}"
        raw["results"][0]["api_key"] = SECRET
        code, output, _, calls = self.submit(raw, base=None)
        self.assertEqual(code, 0)
        self.assertEqual(output[0]["requests"], [{"request_id": FIRST, "batch_id": 31, "rank": 1}])
        self.assertEqual(calls[0][0], BASE + "/evaluation")
        payload = calls[0][1]
        source = json.loads(self.config.read_text())
        source["user_id"] = 2714
        source["eval_infos"][0].pop("api_key_env")
        source["eval_infos"][0]["api_key"] = SECRET
        self.assertEqual(payload, source)
        record = json.loads(self.receipt.read_text())
        self.assertEqual(record["submission_state"], "submitted")
        self.assertEqual(record["chip_policy_version"], 1)
        self.assertEqual(record["chip_verification"], "explicit_label_only")
        self.assertEqual(record["request"]["eval_infos"][0]["chip"], "Nvidia-H100")
        self.assertEqual(record["response"]["results"][0]["err_msg"], "echo [redacted]")
        self.assertNotIn("test-secret", self.receipt.read_text())
        self.assertNotIn("api_key", self.receipt.read_text())
        self.assert_private(self.receipt)

        code, output, _, calls = self.cli("progress", responses=[running()])
        self.assertEqual(code, 0)
        self.assertEqual(output[0]["running_progress"], "596/1192")
        self.assertEqual(output[0]["running_dataset"], "MMBench")
        self.assertEqual(output[0]["datasets_progress"], "0/2")
        self.assertEqual(calls[0][:2], (BASE + "/evaluation_progress", {"request_id": FIRST, "domain": "MM"}))
        code, output, _, _ = self.cli("wait", "--interval", "0.001", responses=[running(), running(), success()])
        self.assertEqual(code, 0)
        self.assertEqual([event["status"] for event in output], ["R", "S"])
        progress = self.run_dir / f"progress-{FIRST}.json"
        self.assertEqual(json.loads(progress.read_text()), success())
        self.assert_private(progress)

        code, output, _, calls = self.cli("collect", responses=[success(), result()])
        self.assertEqual(code, 0)
        self.assertEqual(calls[-1][:2], (BASE + "/evaldiffs", {"request_id": FIRST}))
        self.assertFalse(output[0]["all_within_threshold"])
        self.assertEqual(output[0]["dataset_rows"][0]["dataset"], "MMBench")
        report = self.run_dir / f"evaldiffs-{FIRST}.json"
        self.assertEqual(json.loads(report.read_text()), result())
        self.assert_private(report)

    def test_explicit_project_user_and_empty_gen_kwargs_are_sent_as_confirmed(self):
        config = json.loads(self.config.read_text())
        config["user_id"] = 2714
        config["eval_infos"][0]["gen_kwargs"] = ""
        self.config.write_text(json.dumps(config))
        code, _, _, calls = self.submit(submission(accepted()))
        self.assertEqual(code, 0)
        payload = calls[0][1]
        self.assertEqual(payload["user_id"], 2714)
        self.assertEqual(payload["eval_infos"][0]["gen_kwargs"], "")

    def test_invalid_submission_scope_leaves_run_directory_and_platform_untouched(self):
        missing = object()
        cases = {
            "datasets": (missing, [], "MMBench", [""], ["  "], ["MMBench", 1]),
            "base_model_name": (missing, "", "  ", None, 17),
            "gen_kwargs": (missing, None, {"temperature": 0}, 0),
            "chip": (missing, "", " ", None, 17, True, "Nvidia", "hygon", "T-Head",
                     "Nvidia H100", "Nvidia-", "-H100", "Nvidia-H100\n", "Vendor-<Chip>"),
            "user_id": (0, 2713, "2714", 2714.0, True, None),
        }
        for field, invalid_values in cases.items():
            for value in invalid_values:
                with self.subTest(field=field, value=value):
                    self.write_config(("candidate", "second"))
                    config = json.loads(self.config.read_text())
                    target = config if field in ("datasets", "user_id") else config["eval_infos"][1]
                    if value is missing:
                        target.pop(field)
                    else:
                        target[field] = value
                    self.config.write_text(json.dumps(config))
                    code, _, error, calls = self.submit()
                    self.assertEqual(code, 2)
                    self.assertIn(field, error)
                    self.assertEqual(calls, [])
                    self.assertFalse(self.run_dir.exists())

    def test_existing_receipt_does_not_require_current_submission_fields(self):
        self.config.unlink()
        self.run_dir.mkdir()
        old_request = {"user_id": 0, "domain": "MM", "eval_infos": [{"eval_model": "candidate"}]}
        old_receipt = {"schema_version": 1, "kind": "submission", "base_url": BASE, "domain": "MM",
                       "submission_state": "submitted", "request": old_request, "requests": [accepted()]}
        self.receipt.write_text(json.dumps(old_receipt))
        self.assertEqual(self.cli("progress", responses=[running()])[0], 0)
        self.assertEqual(self.cli("wait", responses=[success()])[0], 0)
        self.assertEqual(self.cli("collect", responses=[success(), result()])[0], 0)
        self.assertEqual(json.loads(self.receipt.read_text()), old_receipt)

    def test_partial_batch_preserves_all_receipts_and_selects_accepted_requests(self):
        self.write_config(("candidate", "second", "rejected"))
        rejected = {"err_code": 8, "err_msg": "rejected", "eval_model": "rejected", "rank": 1}
        raw = submission(accepted(), accepted(SECOND, "second", 2), rejected)
        code, output, _, _ = self.submit(raw)
        self.assertEqual(code, 1)
        self.assertEqual(output[0]["submission_state"], "partial")
        self.assertEqual(json.loads(self.receipt.read_text())["response"], raw)
        code, output, _, calls = self.cli("progress", responses=[success(), running()])
        self.assertEqual(code, 0)
        self.assertEqual([entry["request_id"] for entry in output], [FIRST, SECOND])
        self.assertEqual([request[1]["request_id"] for request in calls], [FIRST, SECOND])
        code, _, _, calls = self.cli("progress", "--request-id", SECOND, responses=[success()])
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][1]["request_id"], SECOND)
        self.assertEqual(self.cli("progress", base="https://elsewhere.example.test")[0], 2)

    def test_unknown_submission_is_never_retried_and_blocks_duplicate(self):
        code, _, error, calls = self.submit(urllib.error.URLError(SECRET))
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 1)
        self.assertIn("unknown", error)
        self.assertEqual(json.loads(self.receipt.read_text())["submission_state"], "unknown")
        self.assertEqual(self.submit()[0], 2)
        self.assertEqual(self.cli("wait")[0], 2)

    def test_short_api_key_does_not_corrupt_request_id_or_prevent_collection(self):
        config = json.loads(self.config.read_text())
        info = config["eval_infos"][0]
        info.pop("api_key_env")
        info["api_key"] = "1111"
        self.config.write_text(json.dumps(config))
        raw = submission(accepted(model="candidate1111"))
        self.assertEqual(self.submit(raw)[0], 0)
        receipt = json.loads(self.receipt.read_text())["requests"][0]
        self.assertEqual(receipt["request_id"], FIRST)
        self.assertEqual(receipt["eval_model"], "candidate[redacted]")
        data = result()
        data["eval_results"]["candidate1111"] = data["eval_results"].pop("candidate")
        self.assertEqual(self.cli("collect", responses=[success(), data])[0], 0)

    def test_success_without_enough_submission_entries_is_not_confirmed(self):
        self.write_config(("candidate", "second"))
        code, output, _, _ = self.submit(submission(accepted()))
        self.assertEqual(code, 1)
        self.assertEqual(output[0]["submission_state"], "partial")
        self.assertEqual(self.submit()[0], 2)

    def test_external_read_only_recovery_binds_id_domain_and_url(self):
        options = ("--request-id", FIRST, "--domain", "MM")
        self.assertEqual(self.cli("progress", "--request-id", FIRST)[0], 2)
        code, _, _, calls = self.cli("collect", *options, responses=[success(), result()])
        self.assertEqual(code, 0)
        self.assertEqual([call[0] for call in calls], [BASE + "/evaluation_progress", BASE + "/evaldiffs"])
        self.assertEqual(json.loads(self.receipt.read_text())["kind"], "observation")
        self.assertEqual(self.cli("progress", "--request-id", SECOND, "--domain", "MM")[0], 2)
        self.assertEqual(self.cli("progress", *options, base="https://elsewhere.example.test")[0], 2)
        self.assertEqual(self.submit()[0], 2)

    def test_wait_retries_transient_failures_and_aggregates_terminal_failure(self):
        self.write_config(("candidate", "second"))
        self.assertEqual(self.submit(submission(accepted(), accepted(SECOND, "second")))[0], 0)
        upstream = urllib.error.HTTPError(BASE, 503, SECRET, {}, io.BytesIO(b""))
        failed = {"status": "F", "finished": False}
        code, output, error, calls = self.cli("wait", "--interval", "0.001",
                                             responses=[failed, upstream, running(), success()])
        self.assertEqual(code, 1)
        self.assertEqual([event["status"] for event in output], ["F", "R", "S"])
        self.assertIn("HTTP 503", error)
        self.assertEqual([call[1]["request_id"] for call in calls], [FIRST, SECOND, SECOND, SECOND])

    def test_wait_deadline_avoids_resubmitting_and_preserves_progress(self):
        self.assertEqual(self.submit(submission(accepted()))[0], 0)
        with patch.object(api.time, "monotonic", side_effect=[0, 0, 0.1, 1.0]), \
                patch.object(api.time, "sleep") as sleep:
            code, _, _, calls = self.cli("wait", "--timeout", "1", responses=[running()])
        self.assertEqual(code, 124)
        self.assertAlmostEqual(sleep.call_args.args[0], 0.9)
        self.assertEqual(len(calls), 1)
        self.assertTrue((self.run_dir / f"progress-{FIRST}.json").exists())

    def test_platform_error_cancellation_and_inconsistent_progress_prevent_collection(self):
        self.assertEqual(self.submit(submission(accepted()))[0], 0)
        for progress in ({"err_code": 9, "err_msg": SECRET}, {"status": "C", "finished": True},
                         {"status": "S", "finished": False}, running()):
            with self.subTest(progress=progress.get("status")):
                code, _, _, calls = self.cli("collect", responses=[progress])
                self.assertEqual(code, 1)
                self.assertEqual(len(calls), 1)
        self.assertFalse((self.run_dir / f"evaldiffs-{FIRST}.json").exists())

    def test_successful_progress_with_missing_score_is_incomplete_and_recollectable(self):
        self.assertEqual(self.submit(submission(accepted()))[0], 0)
        missing = result(second_score=None, second_count=0)
        code, output, error, _ = self.cli("collect", responses=[success(), missing])
        self.assertEqual(code, 1)
        self.assertIn("incomplete", error)
        self.assertFalse(output[0]["ready"])
        rows = output[0]["dataset_rows"]
        self.assertEqual((rows[0]["dataset"], rows[0]["accuracy"]), ("MMBench", 90.9))
        self.assertEqual((rows[1]["dataset"], rows[1]["accuracy"], rows[1]["totalCount"]), ("MMStar", None, 0))
        incomplete = self.run_dir / f"evaldiffs-{FIRST}.incomplete.json"
        self.assertEqual(json.loads(incomplete.read_text()), missing)
        self.assert_private(incomplete)
        ready = self.run_dir / f"evaldiffs-{FIRST}.json"
        self.assertFalse(ready.exists())
        self.assertEqual(self.cli("collect", responses=[success(), result()])[0], 0)
        self.assertEqual(self.cli("collect", responses=[success(), {"err_code": 0, "eval_results": {}}])[0], 1)
        self.assertEqual(json.loads(ready.read_text()), result())

    def test_formal_cli_captures_immutable_exact_request_evidence(self):
        contract, before, after = self.formal_inputs(threshold=90.9)

        def respond(payload):
            record = json.loads(self.receipt.read_text())
            observed = record["formal"]
            self.assertEqual(record["submission_state"], "submitting")
            self.assertEqual(observed["eval_model"], payload["eval_infos"][0]["eval_model"])
            self.assertRegex(observed["eval_model"], r"^candidate-[0-9a-f]{32}$")
            self.assertEqual(observed["eval_url"], payload["eval_infos"][0]["eval_url"])
            self.assertNotIn("eval_url", record["request"]["eval_infos"][0])
            self.assertNotIn("api_key", self.receipt.read_text())
            self.assertEqual(observed["contract"]["sha256"], hashlib.sha256(contract.read_bytes()).hexdigest())
            self.assertEqual(observed["service_before"]["path"], str(before.resolve()))
            return self.formal_accept(payload)

        self.assertEqual(self.formal_submit(contract, before, respond)[0], 0)
        self.assertEqual(self.cli("collect")[0], 2)
        data = self.formal_results()
        code, output, _, calls = self.cli("collect", "--service-manifest", str(after), responses=[success(), data])
        self.assertEqual(code, 0)
        self.assertEqual([call[1]["request_id"] for call in calls], [FIRST, FIRST])
        self.assertEqual(output[-1], {"event": "formal_collect", "request_id": FIRST})
        path = self.run_dir / api.FORMAL_RECEIPT
        record = json.loads(path.read_text())
        artifacts = record["artifacts"]
        self.assertEqual(record, {"schema_version": 1, "kind": "flageval_formal_run", "request_id": FIRST,
                                  "artifacts": artifacts})
        self.assertEqual(set(artifacts), {"submission", "progress", "results", "service_after"})
        self.assert_private(path)
        for name, raw in (("progress", success()), ("results", data)):
            ref = artifacts[name]
            snapshot = Path(ref["path"])
            self.assert_private(snapshot)
            self.assertEqual(ref["sha256"], hashlib.sha256(snapshot.read_bytes()).hexdigest())
            self.assertEqual(json.loads(snapshot.read_text()), {"schema_version": 1, "kind": f"flageval_{name}",
                                                              "request_id": FIRST, "response": raw})
        _, summary = flageval_gate.verify_run_record(record)
        self.assertEqual(summary["dataset_scores"][0]["score"], summary["dataset_scores"][0]["threshold"])
        gate_path = self.run_dir / "accuracy-gate.json"
        self.assertTrue(acceptance.issue_gate(path, gate_path)["passed"])
        self.assertTrue(acceptance.check_gate(gate_path, after)["passed"])
        self.assertEqual(self.cli("collect", "--service-manifest", str(after))[0], 2)
        self.assertEqual(self.cli("progress", responses=[success()])[0], 0)
        self.assertEqual(json.loads(path.read_text()), record)

    def test_ordinary_submission_binds_chip_to_service_manifest(self):
        _, before, _ = self.formal_inputs()
        code, _, _, calls = self.cli("submit", "--config", str(self.config),
                                    "--service-manifest", str(before), responses=[submission(accepted())])
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][1]["eval_infos"][0]["chip"], "Nvidia-H100")
        receipt = json.loads(self.receipt.read_text())
        self.assertEqual(receipt["chip_verification"], "service_manifest_matched")
        self.assertEqual(receipt["chip_service"], acceptance.artifact(before))
        self.assertNotIn("formal", receipt)

    def test_ordinary_chip_manifest_mismatch_rejected_before_side_effects(self):
        _, before, _ = self.formal_inputs()
        original = json.loads(before.read_text())
        variants = [
            {**original, "model_name": "other"},
            {**original, "base_url": "https://other.example.test/v1"},
            {**original, "performance_context": {"platform": "metax", "device_model": "C550"}},
            {**original, "performance_context": {"platform": "nvidia", "device_model": "H200"}},
            {**original, "performance_context": {"platform": "nvidia"}},
        ]
        for service in variants:
            with self.subTest(service=service):
                before.write_text(json.dumps(service))
                code, _, _, calls = self.cli("submit", "--config", str(self.config),
                                            "--service-manifest", str(before))
                self.assertEqual((code, calls), (2, []))
                self.assertFalse(self.run_dir.exists())
        before.write_text(json.dumps(original))
        config = json.loads(self.config.read_text())
        config["eval_infos"].append({**config["eval_infos"][0], "eval_model": "second"})
        self.config.write_text(json.dumps(config))
        self.assertEqual(self.cli("submit", "--config", str(self.config), "--service-manifest", str(before))[0], 2)
        self.assertFalse(self.run_dir.exists())

    def test_new_formal_submit_requires_frozen_matching_chip(self):
        contract, before, _ = self.formal_inputs()
        original_contract = json.loads(contract.read_text())
        missing_chip = {key: value for key, value in original_contract.items() if key != "chip"}
        for frozen in (missing_chip, {**original_contract, "chip": "Nvidia-H200"},
                       {**original_contract, "chip": "nvidia-H100"}):
            with self.subTest(frozen=frozen):
                contract.write_text(json.dumps(frozen))
                code, _, _, calls = self.cli("submit", "--config", str(self.config),
                                            "--formal-contract", str(contract), "--service-manifest", str(before))
                self.assertEqual((code, calls), (2, []))
                self.assertFalse(self.run_dir.exists())
        # A consistently mislabeled request/contract must still fail hardware binding.
        config = json.loads(self.config.read_text())
        config["eval_infos"][0]["chip"] = "MetaX-C550"
        self.config.write_text(json.dumps(config))
        contract.write_text(json.dumps({**original_contract, "chip": "MetaX-C550"}))
        self.assertEqual(self.cli("submit", "--config", str(self.config),
                                  "--formal-contract", str(contract), "--service-manifest", str(before))[0], 2)
        self.assertFalse(self.run_dir.exists())

    def test_chip_identity_survives_incidental_secret_text_overlap(self):
        payload = json.loads(self.config.read_text())
        snapshot = api.request_snapshot(payload, ["Nvidia"], formal=False)
        self.assertEqual(snapshot["eval_infos"][0]["chip"], "Nvidia-H100")
        self.assertNotIn("eval_url", snapshot["eval_infos"][0])

    def test_legacy_receipt_without_chip_can_still_be_observed(self):
        self.assertEqual(self.submit(submission(accepted()))[0], 0)
        record = json.loads(self.receipt.read_text())
        record.pop("chip_policy_version")
        record.pop("chip_verification")
        record["request"]["eval_infos"][0].pop("chip")
        self.receipt.write_text(json.dumps(record))
        old_receipt = self.receipt.read_bytes()
        self.assertEqual(self.cli("collect", responses=[success(), result()])[0], 0)
        self.assertEqual(self.receipt.read_bytes(), old_receipt)

    def test_formal_submission_inputs_and_wrong_acceptance_are_rejected(self):
        contract, before, after = self.formal_inputs()
        submit = ("--config", str(self.config), "--formal-contract", str(contract))
        self.assertEqual(self.cli("submit", *submit)[0], 2)
        self.assertEqual(self.cli("submit", *submit, "--service-manifest", str(before),
                                  base="https://different.example.test")[0], 2)
        original = self.config.read_text()
        for override in ({"api_list": ["https://other.example.test"]}, {"doc_ids": [1]}, {"cached_only": True}):
            with self.subTest(override=override):
                config = json.loads(original)
                config["eval_infos"][0].update(override)
                self.config.write_text(json.dumps(config))
                self.assertEqual(self.cli("submit", *submit, "--service-manifest", str(before))[0], 2)
                self.assertFalse(self.run_dir.exists())
        self.config.write_text(original)
        original_service = before.read_text()
        invalid_service = json.loads(original_service)
        invalid_service["runtime_evidence_files"] = {str(self.root / "missing.json"): invalid_service["runtime_evidence_sha256"]}
        before.write_text(json.dumps(invalid_service))
        self.assertEqual(self.cli("submit", *submit, "--service-manifest", str(before))[0], 2)
        self.assertFalse(self.run_dir.exists())
        before.write_text(original_service)

        def wrong_rank(payload):
            return submission(accepted(model=payload["eval_infos"][0]["eval_model"], rank=1))

        self.assertEqual(self.formal_submit(contract, before, wrong_rank)[0], 1)
        self.assertEqual(json.loads(self.receipt.read_text())["submission_state"], "partial")
        self.assertEqual(self.cli("collect", "--service-manifest", str(after))[0], 2)

    def test_formal_collection_rejects_reference_drift_and_allows_recollect(self):
        contract, before, after = self.formal_inputs()
        self.assertEqual(self.formal_submit(contract, before, self.formal_accept)[0], 0)
        args = ("--service-manifest", str(after))
        self.assertEqual(self.cli("collect", "--service-manifest", str(before))[0], 2)
        original_contract = contract.read_bytes()
        contract.write_bytes(original_contract + b"\n")
        self.assertEqual(self.cli("collect", *args)[0], 2)
        contract.write_bytes(original_contract)
        original_after = after.read_bytes()

        def change_after(_payload):
            after.write_bytes(original_after + b"\n")
            return self.formal_results()

        code, _, error, _ = self.cli("collect", *args, responses=[success(), change_after])
        self.assertEqual(code, 1)
        self.assertIn("Frozen current service manifest has changed.", error)
        self.assertNotIn(str(after), error)
        final = self.run_dir / api.FORMAL_RECEIPT
        self.assertFalse(final.exists())
        after.write_bytes(original_after)
        short_report = self.formal_results(second_count=99)
        self.assertEqual(self.cli("collect", *args, responses=[success(), short_report])[0], 1)
        self.assertFalse(final.exists())
        self.assertEqual(self.cli("collect", *args, responses=[success(), self.formal_results()])[0], 0)
        self.assertTrue(final.exists())
        gate_path = self.run_dir / "accuracy-gate.json"
        with self.assertRaisesRegex(ValueError, "below the frozen threshold"):
            acceptance.issue_gate(final, gate_path)
        self.assertFalse(gate_path.exists())


if __name__ == "__main__":
    unittest.main()
