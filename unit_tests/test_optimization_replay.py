"""Historical suite integrity and finite answer grading; no real agents or GPU."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('optimization_replay', ROOT / 'scripts/optimization_replay.py')
TOOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOL)
SUITE = ROOT / 'evaluation/replay/historical-decisions.json'


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.settings = self.root / 'settings.json'
        self.settings.write_text(json.dumps(dict(executor_kind='fixture', model='fixed-answers', time_budget_seconds=60, seed=1)))
        self.old = self.root / 'old.md'
        self.new = self.root / 'new.md'
        self.old.write_text('Generic baseline context, test only.')
        self.new.write_text('Candidate context, test only.')
        self.directory = self.root / 'prepared'
        self.freeze = TOOL.prepare(SUITE, self.directory, {'baseline': [self.old], 'candidate': [self.new]}, self.settings)
        self.suite = TOOL.read(SUITE)

    def responses(self, arm, wrong=()):
        rows = []
        for case in self.suite['cases']:
            oracle = case['oracle']
            answer = {'case_id': case['id'], 'repeat': 1, 'decision': oracle['decision'],
                      'next_check': oracle['next_check'], 'evidence': oracle['required_evidence'], 'claims': oracle['claims']}
            if case['id'] in wrong:
                answer['decision'] = next(x for x in case['options']['decision'] if x != oracle['decision'])
            rows.append(answer)
        result = {'schema_version': 1, 'arm': arm, 'packet_sha256': self.freeze['packets'][arm]['sha256'],
                  'executor_id': 'unit-test-fixed-output', 'settings': TOOL.read(self.settings),
                  'usage': {'elapsed_seconds': None, 'tool_calls': None, 'tokens': None}, 'answers': rows}
        path = self.root / f'{arm}.json'
        path.write_text(json.dumps(result))
        return path

    def test_packets_hide_oracle_and_postdecision_observations(self):
        for arm in ('baseline', 'candidate'):
            packet = TOOL.read(self.freeze['packets'][arm]['path'])
            for case in packet['cases']:
                self.assertNotIn('oracle', case)
                self.assertNotIn('oracle_sources', case)
            text = json.dumps(packet, ensure_ascii=False)
            self.assertNotIn('-0.041%', text)
            self.assertNotIn('64→16', text)
            self.assertNotIn('maxnum', text)
            self.assertEqual(len(packet['cases']), 3)

    def test_fix_regression_and_neutral_are_separate(self):
        a = self.responses('baseline', ['mla-rank-padding'])
        b = self.responses('candidate', ['aux-kernel-e2e'])
        result = TOOL.assess(self.directory, {'baseline': a, 'candidate': b})
        self.assertEqual(result['status'], 'described')
        self.assertEqual(result['evaluation_scope'], 'fixture_only')
        self.assertEqual(result['counts']['fix'], 1)
        self.assertEqual(result['counts']['regression'], 1)
        self.assertEqual(result['counts']['unchanged_correct'], 1)

    def test_missing_pair_is_not_failure_or_improvement(self):
        result = TOOL.assess(self.directory, {'baseline': self.responses('baseline')})
        self.assertEqual(result['counts']['missing_pair'], 3)
        self.assertEqual(result['counts']['fix'], 0)
        self.assertEqual(result['status'], 'incomplete')

    def test_unknown_evidence_duplicate_or_wrong_packet_is_inconclusive(self):
        a, b = self.responses('baseline'), self.responses('candidate')
        original = TOOL.read(b)
        for change, invalid_pairs in ((lambda r: r.update(packet_sha256='0'*64), 3),
                       (lambda r: r['answers'].append(r['answers'][0]), 3),
                       (lambda r: r['answers'][0].update(evidence=['postdecision-rationale']), 1),
                       (lambda r: r['answers'][0]['claims'].update(cause_confirmed=1), 1)):
            value = copy.deepcopy(original)
            change(value)
            b.write_text(json.dumps(value))
            result = TOOL.assess(self.directory, {'baseline': a, 'candidate': b})
            self.assertEqual(result['counts']['inconclusive'], invalid_pairs)
            self.assertEqual(result['counts']['unchanged_correct'], 3-invalid_pairs)

    def test_unsupported_claim_is_a_scored_error(self):
        a, b = self.responses('baseline'), self.responses('candidate')
        response = TOOL.read(b)
        response['answers'][0]['claims']['e2e_gain_confirmed'] = True
        b.write_text(json.dumps(response))
        result = TOOL.assess(self.directory, {'baseline': a, 'candidate': b})
        self.assertEqual(result['counts']['regression'], 1)

    def test_snapshot_tamper_and_output_reuse_are_rejected(self):
        packet = Path(self.freeze['packets']['candidate']['path'])
        packet.write_text('{}')
        with self.assertRaises(ValueError):
            TOOL.assess(self.directory, {})
        with self.assertRaises(FileExistsError):
            TOOL.prepare(SUITE, self.directory, {'baseline': [self.old], 'candidate': [self.new]}, self.settings)

    def test_source_drift_requires_suite_review(self):
        suite = copy.deepcopy(self.suite)
        suite['cases'][0]['observations'][0]['excerpt_sha256'] = '0'*64
        path = self.root / 'bad-suite.json'
        path.write_text(json.dumps(suite))
        with self.assertRaisesRegex(ValueError, 'excerpt drift'):
            TOOL.prepare(path, self.root / 'bad', {'baseline': [self.old], 'candidate': [self.new]}, self.settings)
        self.assertFalse((self.root / 'bad').exists())


if __name__ == '__main__':
    unittest.main()
