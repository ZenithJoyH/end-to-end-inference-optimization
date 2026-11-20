"""Compatibility and wire bounds for journal decisions and native progress."""
import base64
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import agent_status as status
import agent_step as step


class AgentStatusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.run = Path(temp.name)

    def invoke(self, *argv):
        output = StringIO()
        with redirect_stdout(output):
            code = status.main(list(argv))
        result = output.getvalue()
        return code, json.loads(result), result

    def test_existing_journal_check_observe_and_full(self):
        skill = ROOT / 'skills/inference-accuracy-evaluation'
        note = '用户接管' + '长' * 6000
        context = {str(p): step.sha(p) for p in (Path(step.__file__), *step.source_files(ROOT))}
        journal = {'schema_version': 1, 'spec': {'run_id': 'exact', 'owner': 'runner',
                   'scope': {'host': 'sample', 'model': 'example', 'site_detail': note}},
                   'context': context, 'skill_dir': str(skill), 'bundle': step.inspect_bundle(skill),
                   'started_at': 1.0, 'last_progress_at': 1.0, 'completed_units': 0, 'observations': [],
                   'state': 'ready', 'interventions': []}
        step.write(self.run / 'run.json', journal)
        snapshot = self.run / 'snapshot.txt'
        snapshot.write_text('completed=1')
        code, brief, wire = self.invoke('observe', '--run-dir', str(self.run), '--evidence', str(snapshot),
                                        '--completed', '1', '--note', note)
        self.assertEqual(code, 0)
        self.assertEqual(brief['completed_units'], 1)
        self.assertEqual(brief['last_observation'][0]['sha256'], step.sha(snapshot))
        self.assertTrue(brief['automation_allowed'])
        self.assertLessEqual(len(wire.encode()), status.MAX_STATUS_BYTES)
        code, full, _ = self.invoke('check', '--full', '--run-dir', str(self.run))
        self.assertEqual(code, 0)
        self.assertEqual(full, step.update(self.run, 'check'))
        self.assertEqual(full['last_observation'][0]['note'], note)
        step.update(self.run, 'takeover', actor='human', note=note)
        code, brief, _ = self.invoke('check', '--run-dir', str(self.run))
        self.assertEqual(code, 0)
        self.assertFalse(brief['automation_allowed'])
        self.assertEqual(brief['last_intervention'][0]['operation'], 'takeover')
        self.assertEqual(brief['last_intervention'][0]['actor'], 'human')
        actual = step.read(self.run / 'run.json')
        actual['context'][str(Path(step.__file__))] = 'invalid-sha'
        step.write(self.run / 'run.json', actual)
        code, brief, _ = self.invoke('check', '--run-dir', str(self.run))
        self.assertEqual(code, 2)
        self.assertTrue(brief['review_reasons'])

    def test_json_escaping_falls_back_with_review(self):
        text = '\0' * 20000
        event = dict(at=1.0, completed_units=3, sha256='a' * 64, error_signature=text,
                     operation='pause', actor=text, evidence=text, note=text)
        result = {'status': 'incomplete', 'state': 'paused', 'completed_units': 3,
                  'automation_allowed': False, 'run_id': text, 'scope': dict.fromkeys(
                      ('case_id', 'baseline_id', 'host', 'model'), text),
                  'review_reasons': [text] * 4, 'last_observation': [event],
                  'control_owner': text, 'last_intervention': [event], 'next_action': None}
        encoded = status.short_status(result)
        summary = json.loads(encoded)
        self.assertLessEqual(len(encoded.encode()) + 1, status.MAX_STATUS_BYTES)
        self.assertTrue(summary['truncated'])
        self.assertFalse(summary['automation_allowed'])
        self.assertTrue(summary['review_reasons'])
        self.assertEqual(summary['last_intervention'][0]['operation'], 'pause')

    def test_byte_pages_preserve_split_utf8(self):
        path = self.run / 'log.txt'
        data = 'a中b\nmore\n'.encode()
        path.write_bytes(data)
        first = status.log_page(path, 0, 2, 'bytes')
        second = status.log_page(path, first['next_offset'], len(data), 'bytes')
        self.assertEqual(base64.b64decode(first['base64']) + base64.b64decode(second['base64']), data)
        self.assertTrue(first['has_more_at_open'])
        self.assertEqual(second['inode'], first['inode'])
        with self.assertRaisesRegex(ValueError, 'beyond'):
            status.log_page(path, len(data) + 1, 4)

    def test_reads_only_complete_native_lines_and_round_validation(self):
        path = self.run / 'score.log'
        scoreline = '[timestamp] [SCORE] completed=40/198, matched=32, timeouts=1, strict=1/32\n'
        path.write_text(scoreline + scoreline.replace('40', '90').strip())
        progress = status.log_page(path, 0, 500, 'accuracy')['progress']
        self.assertEqual(progress, {'completed': 40, 'total': 198, 'matched': 32, 'timeouts': 1})
        self.assertIsNone(status.log_page(path, 1, 500, 'accuracy')['progress'])
        profile = self.run / 'rounds.csv'
        profile.write_text('Prefill,Decode,Conc,Num Prompts,Run,Successful Requests\n'
                           '1024,2048,64,128,measured-3-profile=True,126,123.0\r\n')
        progress = status.log_page(profile, None, 1024, 'profiling')['progress']
        self.assertEqual(progress, {'case': [1024, 2048, 64, 128], 'phase': 'measured', 'round': 3,
                                    'profile_requested': True, 'successful_requests': 126})
        benchmark = self.run / 'short-case-r7.validation.json'
        benchmark.write_text('{"valid": ')
        code, report, _ = self.invoke('log', '--format', 'benchmark', '--path', str(benchmark))
        self.assertEqual((code, report['status']), (2, 'incomplete'))
        benchmark.write_text('{"valid": false, "returncode": 2, "output": {}}')
        code, report, _ = self.invoke('log', '--format', 'benchmark', '--path', str(benchmark))
        self.assertEqual((code, report['progress']), (0, {'case': 'short-case', 'round': 7,
                                                         'valid': False, 'returncode': 2}))


if __name__ == '__main__':
    unittest.main()
