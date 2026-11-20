"""Native launch registration exercises the real journal lock and preflight."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import agent_step as step
import launch_receipt as launch


class LaunchReceiptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.run = self.root / 'journal'
        self.run.mkdir()
        self.path = self.run / 'run.json'
        self.manifest = self.root / 'service.json'
        self.plan = self.root / 'plan.json'
        self.contract = self.root / 'comparison.json'
        self.native = self.root / 'native' / 'case-001'
        self.log = self.root / 'client.log'
        self.process = self.root / 'process.json'
        service = {'host': 'fixture-host', 'optimization_container_name': 'example-container',
                   'service_instance_id': 'service-fixture', 'model_name': 'model-fixture',
                   'base_url': 'http://127.0.0.1:8000/v1/chat/completions', 'tokenizer_path': '/opt/tokenizer',
                   'flaggems_vllm_installed': False, 'flaggems_vllm_sha256': None,
                   'mode': 'graph', 'image_lineage': 'verified', 'mount_parity': 'passed',
                   'launch_config': {'tensor_parallel_size': 1}}
        service.update({field: 'a' * 64 for field in ('model_sha256', 'tokenizer_sha256',
                       'engine_sha256', 'plugin_sha256', 'flaggems_sha256', 'runtime_evidence_sha256')})
        step.write(self.manifest, service)
        self.plan.write_text('{}')
        self.contract.write_text('{}')
        self.frozen = [self.manifest, self.plan, self.contract]
        self.spec = {'run_id': 'case-001', 'attempt_id': 'try-01', 'host': 'fixture-host',
                     'container': 'example-container', 'cwd': str(ROOT), 'work_root': str(self.root),
                     'argv': ['python3', 'evaluation/performance/vllm_perf.py', '--config', str(self.plan),
                              '--service-manifest', str(self.manifest), '--role', 'baseline',
                              '--run-id', 'case-001', '--output-dir', str(self.native.parent),
                              '--comparison-contract', str(self.contract)],
                     'evidence': {'native_root': str(self.native), 'client_log': str(self.log),
                                  'process_observation': str(self.process)}}
        self.after = [{'kind': 'performance-run', 'contract': str(self.contract), 'plan': str(self.plan),
                       'services': [str(self.manifest)], 'records': [str(self.native / 'run-record.json')]}]
        self.journal()

    def journal(self, state='ready', capability='e2e/performance', selection='targeted', **scope):
        source = 'inference-performance-evaluation' if capability == 'e2e/performance' else 'inference-accuracy-evaluation'
        skill = ROOT / 'skills' / source
        record = {'state': state, 'run_dir': str(self.run), 'context': {str(p): step.sha(p) for p in self.frozen},
                  'started_at': 1, 'observations': [], 'completed_units': 0, 'last_progress_at': 1,
                  'skill_dir': str(skill), 'bundle': step.inspect_bundle(skill),
                  'spec': {'run_id': 'case-001', 'owner': 'fixture', 'capability_id': capability,
                           'scope': {'host': 'fixture-host', 'model': 'model-fixture', **scope},
                           'selection': selection, 'before': [{'kind': 'service', 'manifest': str(self.manifest)}],
                           'after': self.after}}
        step.write(self.path, record)

    def test_concurrent_registration_and_missing_ack_preserve_original(self):
        def register():
            return launch.register_launch(self.run, self.spec)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(register) for _ in range(2)]
            created, existing = sorted((future.result() for future in results), key=lambda report: report['outcome'])
        self.assertEqual((created['outcome'], existing['outcome']), ('created', 'existing'))
        self.assertEqual(created['binding_sha256'], existing['binding_sha256'])
        self.assertEqual(created['execution_state'], 'unknown')
        self.assertFalse(self.native.exists())
        self.assertFalse(self.log.exists())
        self.assertEqual(existing['evidence']['run_record'], str(self.native / 'run-record.json'))
        # An unrelated pause still leaves the original attempt inspectable.
        step.update(self.run, 'pause', note='continue only after checking the original client')
        recovered = launch.launch_status(self.run, 'try-01', self.spec)
        self.assertEqual(recovered['journal_state'], 'paused')
        self.assertEqual(recovered['execution_state'], 'unknown')
        self.assertEqual(recovered['binding_sha256'], existing['binding_sha256'])

    def test_conflicts_unfrozen_changes_and_same_run_retest_fail_closed(self):
        launch.register_launch(self.run, self.spec)
        original = self.path.read_bytes()
        for updates in ({'attempt_id': 'try-02'},
                        {'argv': self.spec['argv'] + ['--client-probe-timeout', '45']},
                        {'container': 'another-container'}, {'host': 'different-host'}):
            with self.subTest(updates=list(updates)):
                conflicting = dict(self.spec, **updates)
                with self.assertRaises(ValueError):
                    launch.register_launch(self.run, conflicting)
                self.assertEqual(self.path.read_bytes(), original)
        self.plan.write_text('{"changed": true}')
        with self.assertRaisesRegex(ValueError, 'input changed'):
            launch.launch_status(self.run, 'try-01', self.spec)
        self.assertEqual(launch.launch_status(self.run, 'try-01')['execution_state'], 'unknown')
        self.assertEqual(self.path.read_bytes(), original)
        with self.assertRaisesRegex(ValueError, 'unknown'):
            launch.launch_status(self.run, 'try-never-registered')

    def test_rejects_old_execution_directories_multi_host_and_dry_run(self):
        self.native.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            launch.register_launch(self.run, self.spec)
        self.native.rmdir()
        self.journal(hosts=['fixture-host', 'other-host'])
        with self.assertRaisesRegex(ValueError, 'multi-host'):
            launch.register_launch(self.run, self.spec)
        self.journal(state='running')
        with self.assertRaisesRegex(ValueError, 'requires a ready run'):
            launch.register_launch(self.run, self.spec)
        self.journal()
        invalid = deepcopy(self.spec)
        invalid['argv'].append('--dry-run')
        with self.assertRaises(ValueError):
            launch.register_launch(self.run, invalid)

    def test_accuracy_binds_dedicated_root_before_native_uuid_exists(self):
        config = self.root / 'accuracy.json'
        inspection = self.root / 'evaluator-inspect.json'
        self.native.mkdir(parents=True)
        step.write(config, {'output_root': str(self.native)})
        inspection.write_text('{}')
        self.frozen.extend([config, inspection])
        self.journal(capability='e2e/accuracy', selection='formal-gate')
        self.spec['argv'] = ['python3', 'evaluation/accuracy/formal_accuracy.py', '--config', str(config),
                             '--contract', str(self.contract), '--service-manifest', str(self.manifest),
                             '--evaluation-inspect', str(inspection)]
        result = launch.register_launch(self.run, self.spec)
        self.assertEqual(result['outcome'], 'created')
        self.assertNotIn('run_record', result['evidence'])
        self.assertFalse(any(self.native.iterdir()))
        self.assertEqual(launch.launch_status(self.run, 'try-01', self.spec)['outcome'], 'observed')


if __name__ == '__main__':
    unittest.main()
