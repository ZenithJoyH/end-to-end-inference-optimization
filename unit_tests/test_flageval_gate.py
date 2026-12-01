from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation/accuracy"))
sys.path.insert(0, str(ROOT / "evaluation/performance"))

import acceptance
import flageval_gate
import performance_plan


REQUEST_ID = "11111111-2222-3333-4444-555555555555"
API_BASE_URL = "https://flageval.example.test/api"
EVAL_MODEL = "candidate-00000000000040008000000000000000"
ENDPOINT = "http://model.example.test:8000/v1/chat/completions"


def process_observation(*, time, **identity_fields):
    identity = {"boot_id": REQUEST_ID, "start_ticks": 123, "cmdline_sha256": "b" * 64, **identity_fields}
    return {"kind": "process_identity", "pid": 41, "process_identity": identity,
            "pid_namespace": {"target_pid_namespace": "pid:[4020000001]"},
            "declared_scope": {"host": "host-a", "container": "container-id", "pid_scope": "host"},
            "observed_at": f"2026-11-30T00:{time:02d}:00+00:00"}


def service_manifest(runtime_ref, *, state="cold"):
    hashes = {key: "a" * 64 for key in ("model_sha256", "tokenizer_sha256", "engine_sha256",
                                        "plugin_sha256", "flaggems_sha256")}
    return {"host": "host-a", "optimization_container_name": "isolated", "service_instance_id": "boot-1",
            "model_name": "model-a", "base_url": ENDPOINT, "tokenizer_path": "/served/tokenizer",
            "flageval_tokenizer": "org/tokenizer", "mode": "graph", "api_pid": 41,
            "image_lineage": "verified", "mount_parity": "passed",
            "flaggems_vllm_installed": False, "flaggems_vllm_sha256": None,
            "runtime_evidence_sha256": runtime_ref["sha256"],
            "runtime_evidence_files": {runtime_ref["path"]: runtime_ref["sha256"]},
            "launch_config": {"enable_prefix_caching": True, "launch_args": ["--enable-prefix-caching"]},
            "performance_context": {"platform": "metax", "device_model": "MetaX C550", "device_ids": ["0"],
                                    "driver_version": "driver", "device_runtime_version": "runtime",
                                    "image_id": "image", "prefix_cache_state": state,
                                    "cache_preparation": f"Observed {state} cache"}, **hashes}


class FlagEvalGateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.gate_path = self.root / "gate.json"
        self.run_path = self.root / "formal-run.json"
        self.contract = {"schema_version": 1, "kind": "flageval_accuracy_contract", "metric": "accuracy",
                         "api_base_url": API_BASE_URL, "domain": "NLP", "region": "bj",
                         "base_model_name": "comparison", "gen_kwargs": "temperature=0", "chip": "MetaX-C550",
                         "tokenizer": "org/tokenizer", "datasets": [
                             {"id": "lm_eval-gpqa", "result_name": "GPQA", "expected_samples": 198,
                              "score_scale": "percent", "threshold": 90.5},
                             {"id": "lm_eval-mmlu", "result_name": "MMLU", "expected_samples": 90,
                              "score_scale": "fraction", "threshold": 0.7},
                         ]}
        self.before = service_manifest(self.save("process-before", process_observation(time=1)))
        self.after = service_manifest(self.save("process-after", process_observation(time=2)), state="warm")
        self.after_ref = self.save("service-after", self.after)
        accepted = {"request_id": REQUEST_ID, "eval_model": EVAL_MODEL, "batch_id": 24, "rank": 0}
        self.submission = {
            "schema_version": 1, "kind": "submission", "base_url": API_BASE_URL, "domain": "NLP",
            "chip_policy_version": 1,
            "submission_state": "submitted",
            "formal": {"contract": self.save("contract", self.contract),
                       "service_before": self.save("service-before", self.before), "eval_model": EVAL_MODEL,
                       "eval_url": ENDPOINT},
            "request": {"user_id": 2714, "region": "bj", "domain": "NLP", "doc_ids": "",
                        "datasets": [row["id"] for row in self.contract["datasets"]], "eval_infos": [
                            {"eval_model": EVAL_MODEL, "model": "model-a", "base_model_name": "comparison", "chip": "MetaX-C550",
                             "tokenizer": "org/tokenizer", "gen_kwargs": "temperature=0", "cached_only": False},
                        ]},
            "response": {"err_code": 0, "results": [{**accepted, "err_code": 0}]},
            "requests": [{**accepted, "eval_model_redacted": False}],
        }
        self.progress = {"status": "S", "finished": True, "datasets_progress": "2/2", "all_within_threshold": False}
        self.rows = [{"dataset": "MMLU", "status": "S", "accuracy": 0.75, "totalCount": 90, "cachedCount": 0},
                     {"dataset": "GPQA", "status": "S", "accuracy": 90.5, "totalCount": 198, "cachedCount": 198}]
        self.results = {"err_code": 0, "eval_results": {EVAL_MODEL: {
            "status": "S", "details": self.rows, "all_within_threshold": False}}}
        self.record = {"schema_version": 1, "kind": "flageval_formal_run", "request_id": REQUEST_ID,
                       "artifacts": {"submission": self.save("submission", self.submission),
                                     "progress": self.save_response("progress", self.progress),
                                     "results": self.save_response("results", self.results),
                                     "service_after": self.after_ref}}
        self.save("formal-run", self.record)

    def save(self, name, value):
        path = self.root / f"{name}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return acceptance.artifact(path)

    def save_response(self, name, response, request_id=REQUEST_ID):
        return self.save(name, {"schema_version": 1, "kind": f"flageval_{name}",
                                "request_id": request_id, "response": response})

    def replace(self, name, data):
        ref = self.save_response(name, data) if name in ("progress", "results") else self.save(name, data)
        self.record["artifacts"][name.replace("-", "_")] = ref
        self.save("formal-run", self.record)

    def test_issue_at_threshold_and_formal_performance_consumer(self):
        gate = acceptance.issue_gate(self.run_path, self.gate_path)
        self.assertEqual(gate["schema_version"], 8)
        self.assertEqual((gate["chip"], gate["chip_policy_version"], gate["chip_verification"]),
                         ("MetaX-C550", 1, "service_manifest_matched"))
        self.assertEqual((gate["score"], gate["threshold"], gate["limiting_dataset"]), (90.5, 90.5, "lm_eval-gpqa"))
        self.assertEqual([row["cached_count"] for row in gate["dataset_scores"]], [198, 0])
        target = {"model": "model-a", "host": "model.example.test", "port": 8000, "tokenizer": "/served/tokenizer"}
        performance_plan._gate_check(self.gate_path, self.after_ref["path"], target)
        fresh = service_manifest(self.save("process-later", process_observation(time=3)), state="mixed")
        fresh_ref = self.save("service-later", fresh)
        performance_plan._gate_check(self.gate_path, fresh_ref["path"], target)
        with self.assertRaisesRegex(ValueError, "benchmark model"):
            performance_plan._gate_check(self.gate_path, fresh_ref["path"], dict(target, model="other"))

    def test_complete_below_threshold_fails_despite_platform_flag(self):
        self.rows[0]["accuracy"] = 0.699
        self.results["eval_results"][EVAL_MODEL]["all_within_threshold"] = True
        self.replace("results", self.results)
        _, summary = flageval_gate.verify_run_record(self.record)
        self.assertEqual(summary["limiting_dataset"], "lm_eval-mmlu")
        with self.assertRaisesRegex(ValueError, "below the frozen threshold for: MMLU"):
            acceptance.issue_gate(self.run_path, self.gate_path)
        self.assertFalse(self.gate_path.exists())

    def test_chip_mismatch_cannot_issue_gate_even_with_updated_artifact_hashes(self):
        for chip in (None, "Nvidia-H100", "MetaX-C588", "MetaX-C55", "metax-C550"):
            with self.subTest(chip=chip):
                submission = deepcopy(self.submission)
                if chip is None:
                    submission["request"]["eval_infos"][0].pop("chip")
                else:
                    submission["request"]["eval_infos"][0]["chip"] = chip
                self.replace("submission", submission)
                with self.assertRaisesRegex(acceptance.IncompleteRunError, "chip"):
                    acceptance.issue_gate(self.run_path, self.gate_path)
                self.assertFalse(acceptance.read_json(self.gate_path)["passed"])
                self.gate_path.unlink()
        # New-policy receipts require the contract field as well as the request field.
        submission = deepcopy(self.submission)
        submission["formal"]["contract"] = self.save(
            "contract", {key: value for key, value in self.contract.items() if key != "chip"})
        self.replace("submission", submission)
        with self.assertRaisesRegex(acceptance.IncompleteRunError, "chip"):
            acceptance.issue_gate(self.run_path, self.gate_path)

    def test_legacy_chipless_gate_keeps_original_verdict_and_shape(self):
        legacy = deepcopy(self.submission)
        legacy.pop("chip_policy_version")
        legacy["request"]["eval_infos"][0].pop("chip")
        legacy["formal"]["contract"] = self.save(
            "contract", {key: value for key, value in self.contract.items() if key != "chip"})
        self.replace("submission", legacy)
        before = {path: path.read_bytes() for path in self.root.glob("*.json")}
        gate = acceptance.issue_gate(self.run_path, self.gate_path)
        for key in ("chip", "chip_policy_version", "chip_verification"):
            self.assertNotIn(key, gate)
        self.assertEqual((gate["score"], gate["threshold"]), (90.5, 90.5))
        acceptance.check_gate(self.gate_path, self.after_ref["path"])
        for path, original in before.items():
            self.assertEqual(path.read_bytes(), original)

    def test_incomplete_or_misattributed_count_or_score_never_issues_passing_gate(self):
        for index, changes in enumerate(({"totalCount": 197}, {"cachedCount": 199}, {"accuracy": None},
                                         {"accuracy": 110}, {"dataset": "MMLU"}, {"status": "R"})):
            with self.subTest(changes=changes):
                results = deepcopy(self.results)
                results["eval_results"][EVAL_MODEL]["details"][1].update(changes)
                self.replace("results", results)
                output = self.root / f"gate-{index}.json"
                with self.assertRaises(acceptance.IncompleteRunError):
                    acceptance.issue_gate(self.run_path, output)
                self.assertFalse(acceptance.read_json(output)["passed"])

    def test_rejects_progress_of_different_request_or_incomplete_progress(self):
        self.record["artifacts"]["progress"] = self.save_response(
            "progress", self.progress, "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
        self.save("formal-run", self.record)
        with self.assertRaisesRegex(acceptance.IncompleteRunError, "accepted request"):
            acceptance.issue_gate(self.run_path, self.gate_path)
        self.replace("progress", dict(self.progress, datasets_progress="1/2"))
        with self.assertRaisesRegex(acceptance.IncompleteRunError, "every dataset"):
            acceptance.issue_gate(self.run_path, self.root / "second-gate.json")

    def test_rejects_different_task_or_submission_shape(self):
        for index, changes in enumerate(({"batch_id": 25}, {"request_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"},
                                         {"rank": 1}, {"eval_model": "other"})):
            with self.subTest(changes=changes):
                submission = deepcopy(self.submission)
                submission["response"]["results"][0].update(changes)
                self.replace("submission", submission)
                with self.assertRaisesRegex(acceptance.IncompleteRunError, "task does not match"):
                    acceptance.issue_gate(self.run_path, self.root / f"gate-{index}.json")
        self.submission["request"]["eval_infos"][0]["api_list"] = ["http://another-host.test"]
        self.replace("submission", self.submission)
        with self.assertRaisesRegex(acceptance.IncompleteRunError, "frozen service"):
            acceptance.issue_gate(self.run_path, self.gate_path)

    def test_rejects_source_drift_and_manifest_without_a_fresh_process_observation(self):
        for index, after in enumerate((dict(self.after, plugin_sha256="c" * 64), dict(self.before),
                                       dict(self.after, base_url=ENDPOINT.replace("model.", "other.")),
                                       service_manifest(self.save("restart", process_observation(time=2, start_ticks=124))))):
            with self.subTest(after=after):
                self.replace("service-after", after)
                with self.assertRaisesRegex(acceptance.IncompleteRunError, "changed|fresh"):
                    acceptance.issue_gate(self.run_path, self.root / f"gate-{index}.json")

    def test_check_rehashes_contract_and_source_process_observations(self):
        acceptance.issue_gate(self.run_path, self.gate_path)
        self.save("contract", dict(self.contract, region="different"))
        with self.assertRaisesRegex(ValueError, "artifact content changed"):
            acceptance.check_gate(self.gate_path, self.after_ref["path"])
        self.save("contract", self.contract)
        self.save("process-after", process_observation(time=3))
        with self.assertRaisesRegex(ValueError, "artifact content changed"):
            acceptance.check_gate(self.gate_path, self.after_ref["path"])

    def test_explicit_performance_binding_carries_and_revalidates_dataset_verdicts(self):
        acceptance.issue_gate(self.run_path, self.gate_path)
        current = deepcopy(self.after)
        current.update(service_instance_id="boot-2", api_pid=42)
        current["launch_config"].update(enable_prefix_caching=False, launch_args=["--no-enable-prefix-caching"])
        current["performance_context"].update(prefix_cache_state="disabled", cache_preparation="Verified disabled")
        runtime = {"service_instance_id": "boot-2", "graph_capture_completed": True, "graph_replays": 2,
                   "stable_identity_sha256": acceptance.content_sha256(acceptance.stable_service_identity(current))}
        runtime_ref = self.save("rebind-runtime", runtime)
        current.update(runtime_evidence_sha256=runtime_ref["sha256"],
                       runtime_evidence_files={runtime_ref["path"]: runtime_ref["sha256"]})
        current_ref = self.save("service-perf", current)
        regression = self.save("regression", {"service_sha256": current_ref["sha256"], "status": "passed",
                                              "evidence": runtime_ref})
        comparison = self.save("prefix-cache-regression", {
            "status": "passed", "source_service_sha256": self.after_ref["sha256"],
            "current_service_sha256": current_ref["sha256"], "contract": self.submission["formal"]["contract"],
            "source_result": self.record["artifacts"]["results"], "current_result": runtime_ref})
        evidence = self.save("rebind", {"schema_version": 1, "source_service": self.after_ref,
                                       "current_service": current_ref, "runtime_evidence": runtime_ref,
                                       "minimal_regression": regression, "prefix_cache_regression": comparison})
        bound_path = self.root / "bound.json"
        bound = acceptance.performance_bind_gate(self.gate_path, current_ref["path"], evidence["path"], bound_path)
        self.assertEqual(bound["schema_version"], 7)
        self.assertEqual((bound["chip"], bound["chip_policy_version"], bound["chip_verification"]),
                         ("MetaX-C550", 1, "service_manifest_matched"))
        self.assertEqual(len(bound["dataset_scores"]), 2)
        acceptance.check_gate(bound_path, current_ref["path"])
        changed = dict(bound, chip="MetaX-C588")
        self.save("bound", changed)
        with self.assertRaisesRegex(ValueError, "changed the evaluated verdict"):
            acceptance.check_gate(bound_path, current_ref["path"])
        bound["dataset_scores"][1]["score"] = 0.99
        self.save("bound", bound)
        with self.assertRaisesRegex(ValueError, "changed the evaluated verdict"):
            acceptance.check_gate(bound_path, current_ref["path"])

    def test_cli_issue_and_check(self):
        command = [sys.executable, str(ROOT / "evaluation/accuracy/acceptance.py")]
        result = subprocess.run([*command, "issue", "--run-record", str(self.run_path),
                                 "--output", str(self.gate_path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([*command, "check", "--gate", str(self.gate_path),
                                 "--service-manifest", self.after_ref["path"]], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
