"""Exact statistics and native evidence binding; all measurements are synthetic."""
import copy
from fractions import Fraction
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation/performance'))
import paired_statistics as tool
import compare_performance as native
import test_performance_comparison as fixtures
import test_performance_plan as runner_fixture


class ExactStatisticsTest(unittest.TestCase):
    def test_insufficient_pairs_and_exact_coverage(self):
        self.assertIsNone(tool.describe_pairs([1]*5, [2]*5, 'higher', 0)['interval'])
        for n in range(6, 31):
            result = tool.describe_pairs([1]*n, [2]*n, 'higher', .05)
            rank = result['order_statistic_rank']
            tail = Fraction(sum(math.comb(n, k) for k in range(rank)), 2**n)
            self.assertLessEqual(tail, Fraction(1, 40))
            self.assertGreaterEqual(result['achieved_coverage'], .95)
            self.assertEqual(result['interval'], [2, 2])
            self.assertEqual(result['gate_relation'], 'above')

    def test_direction_threshold_and_invalid_values(self):
        self.assertEqual(tool.describe_pairs([2]*6, [1]*6, 'lower', .5)['gate_relation'], 'straddles')
        self.assertEqual(tool.describe_pairs([2]*6, [1]*6, 'lower', 1)['gate_relation'], 'unreachable')
        self.assertEqual(tool.describe_pairs([1]*6, [1]*6, 'higher', 0)['gate_relation'], 'straddles')
        for bad in (0, -1, True, float('nan'), float('inf')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tool.describe_pairs([bad]*6, [1]*6, 'higher', 0)

    def test_large_finite_ratios_have_finite_median(self):
        result = tool.describe_pairs([1]*6, [1e308]*6, 'higher', .05)
        self.assertTrue(math.isfinite(result['median_speedup']))

    def test_reused_ids_and_non_alternating_design_rejected(self):
        design = {'schema_version': 1, 'kind': 'paired_process_design', 'independence_basis': 'fixture',
                  'pairs': [{'id': '1', 'order': 'AB', 'baseline': 'a', 'candidate': 'b'},
                            {'id': '2', 'order': 'BA', 'baseline': 'c', 'candidate': 'd'}]}
        tool.validate_design(design)
        for key, value in (('order', 'AB'), ('baseline', 'a'), ('id', '1')):
            changed = copy.deepcopy(design)
            changed['pairs'][1][key] = value
            with self.assertRaises(ValueError):
                tool.validate_design(changed)


class StatisticsIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ComparisonTest()
        # Use only its artifact builder, without inheriting/repeating the full native test suite.
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.paths = self.fixture.paths

    def bind_design(self):
        design = {'schema_version': 1, 'kind': 'paired_process_design', 'independence_basis': 'synthetic isolated instances',
                  'pairs': [{'id': 'p0', 'order': 'AB', 'baseline': 'baseline-0', 'candidate': 'candidate-0'},
                            {'id': 'p1', 'order': 'BA', 'baseline': 'baseline-1', 'candidate': 'candidate-1'}]}
        ref = self.fixture.save(self.fixture.root / 'design.json', design)
        order = ['baseline-0', 'candidate-0', 'candidate-1', 'baseline-1', 'revert-0', 'revert-1']
        for path in self.paths:
            record = native.read_json(path)
            plan_path = Path(record['artifacts']['plan']['path'])
            plan = native.read_json(plan_path)
            plan['paired_design'] = ref
            record['artifacts']['plan'] = self.fixture.save(plan_path, plan)
            record['input_artifacts'] = {'paired_design': ref}
            record['artifacts']['paired_design'] = self.fixture.save(path.parent / 'paired_design.json', design)
            t = (order.index(record['run_id']) + 1) * 10
            record['execution_window'] = {'started_unix_ns': t, 'finished_unix_ns': t+5}
            self.fixture.save(path, record)
        return ref

    def result(self):
        return tool.report(self.fixture.contract_path, self.paths)

    def test_legacy_evidence_stays_unpaired_and_native_verdict_unchanged(self):
        before = native.compare(self.fixture.contract_path, self.paths)
        result = self.result()
        self.assertEqual(result['status'], 'described_unpaired')
        self.assertEqual(result['native_comparison'], before)
        self.assertIsNone(result['cases']['short']['output_throughput']['interval'])

    def test_predeclared_pairs_keep_small_sample_limit(self):
        self.bind_design()
        result = self.result()
        self.assertEqual(result['status'], 'described_paired', result['issues'])
        self.assertEqual(result['cases']['short']['output_throughput']['paired']['gate_relation'], 'insufficient_pairs')

    def test_missing_freeze_window_or_wrong_order_is_incomplete(self):
        self.bind_design()
        path = self.paths[0]
        original = native.read_json(path)
        for change in (lambda r: r.pop('input_artifacts'), lambda r: r.pop('execution_window'),
                       lambda r: r['execution_window'].update(started_unix_ns=55, finished_unix_ns=59)):
            record = copy.deepcopy(original)
            change(record)
            self.fixture.save(path, record)
            self.assertEqual(self.result()['status'], 'incomplete')
        self.fixture.save(path, original)

    def test_raw_tamper_is_not_rescued_by_statistics(self):
        self.bind_design()
        record = native.read_json(self.paths[0])
        Path(record['rounds'][-1]['raw_result']['path']).write_text('{}')
        self.assertEqual(self.result()['status'], 'incomplete')

    def test_valid_native_failure_is_preserved_by_descriptive_report(self):
        self.fixture.contract['guardrails'][0]['maximum'] = 1
        ref = self.fixture.save(self.fixture.contract_path, self.fixture.contract)
        for path in self.paths:
            record = native.read_json(path)
            record['artifacts']['comparison_contract'] = ref
            self.fixture.save(path, record)
        result = self.result()
        self.assertEqual(result['status'], 'described_unpaired')
        self.assertEqual(result['native_comparison']['status'], 'failed')
        self.assertTrue(result['report_only'])

    def test_cross_arm_instance_reuse_and_missing_pair_are_rejected(self):
        self.bind_design()
        candidate_path = next(p for p in self.paths if p.parent.name == 'candidate-0')
        baseline_path = next(p for p in self.paths if p.parent.name == 'baseline-0')
        candidate = native.read_json(candidate_path)
        baseline = native.read_json(baseline_path)
        service_path = Path(candidate['artifacts']['service']['path'])
        service = native.read_json(service_path)
        service['service_instance_id'] = native.read_json(baseline['artifacts']['service']['path'])['service_instance_id']
        candidate['artifacts']['service'] = self.fixture.save(service_path, service)
        self.fixture.save(candidate_path, candidate)
        self.assertEqual(self.result()['status'], 'incomplete')
        self.assertEqual(tool.report(self.fixture.contract_path, self.paths[1:])['status'], 'incomplete')


class RunnerPairingTest(unittest.TestCase):
    def test_native_runner_freezes_design_before_benchmark(self):
        fixture = runner_fixture.PlanExecutionTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        design = {'schema_version': 1, 'kind': 'paired_process_design', 'independence_basis': 'synthetic fixture',
                  'pairs': [{'id': 'p1', 'order': 'AB', 'baseline': 'baseline-1', 'candidate': 'candidate-1'}]}
        design_path = fixture.root / 'design.json'
        design_path.write_text(__import__('json').dumps(design))
        plan = native.read_json(fixture.plan_path)
        plan['paired_design'] = native.artifact(design_path)
        fixture.plan_path.write_text(__import__('json').dumps(plan))
        path, record, calls = fixture.execute()
        self.assertEqual(record['status'], 'complete', record['errors'])
        self.assertGreater(calls, 0)
        self.assertEqual(record['input_artifacts']['paired_design'], plan['paired_design'])
        self.assertEqual(record['artifacts']['paired_design']['sha256'], plan['paired_design']['sha256'])
        window = record['execution_window']
        self.assertLess(window['started_unix_ns'], window['finished_unix_ns'])

    def test_bad_design_stops_before_output_or_traffic(self):
        fixture = runner_fixture.PlanExecutionTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        design_path = fixture.root / 'design.json'
        design_path.write_text('{}')
        plan = native.read_json(fixture.plan_path)
        plan['paired_design'] = native.artifact(design_path)
        fixture.plan_path.write_text(__import__('json').dumps(plan))
        with self.assertRaises(ValueError):
            fixture.execute()
        self.assertFalse(Path(fixture.args.output_dir).exists())


if __name__ == '__main__':
    unittest.main()
