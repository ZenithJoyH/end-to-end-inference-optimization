import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import case_records
spec = importlib.util.spec_from_file_location('records', ROOT / 'scripts/check-project-records.py')
records = importlib.util.module_from_spec(spec)
spec.loader.exec_module(records)


class RecordsTest(unittest.TestCase):
    def test_duplicate_yaml_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'state.yml'
            path.write_text('schema_version: 3\nstatus: passed\nstatus: failed\n')
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                records.load_state(path)

    def test_explicit_document_alias_and_duplicate_ids(self):
        state = {'experiments': [{'experiment_id': 'op-001-name', 'document': 'op-001.md'}]}
        self.assertEqual(records.point_links(state), {'op-001-name': 'op-001.md'})
        state['experiments'] *= 2
        with self.assertRaises(ValueError):
            records.point_links(state)

    def test_missing_document_and_new_process_file_are_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            optimize = root / 'models/model/platform/optimize'
            optimize.mkdir(parents=True)
            (optimize / 'state.yml').write_text('schema_version: 3\nexperiments:\n  - experiment_id: op-001\n')
            (optimize / 'README.md').write_text('[point](op-001.md)')
            (optimize / 'run.sh').write_text('true')
            history = optimize / 'history'
            history.mkdir()
            (history / 'old.sh').write_text('true')
            errors, _ = records.check(root)
            self.assertTrue(any('missing op-001.md' in s for s in errors))
            self.assertTrue(any('run.sh' in s for s in errors))
            self.assertFalse(any('old.sh' in s for s in errors))
            self.assertTrue(any('new history directory' in s for s in errors))
            (optimize / 'op-001.md').write_text('# existing point')
            errors, _ = records.check(root)
            self.assertFalse(any('missing op-001.md' in s for s in errors))

    def test_script_detection_is_recursive_and_does_not_depend_on_dates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            nested = root / 'scripts/glm'
            nested.mkdir(parents=True)
            (root / 'scripts/run-glm53.sh').write_text('true')
            (nested / 'run-glm53-20260921.sh').write_text('true')
            found = records.process_files(root)
            self.assertIn('scripts/run-glm53.sh', found)
            self.assertIn('scripts/glm/run-glm53-20260921.sh', found)

    def test_only_explicit_public_scripts_are_excluded(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scripts = root / 'scripts'
            scripts.mkdir()
            (scripts / 'validated-entry').write_text('#!/bin/sh')
            (scripts / 'temporary-entry').write_text('#!/bin/sh')
            found = records.process_files(root, ['scripts/validated-entry'])
            self.assertNotIn('scripts/validated-entry', found)
            self.assertIn('scripts/temporary-entry', found)

    def _case(self, root, *, scope, extra_state=None, docs=()):
        case = root / 'models/model/platform/case-001'
        identity = dict(case_id='case-001', model='model', platform='platform', host='host-1',
                        baseline_id='anchor-001', topology='TP8:device0-device7')
        remote = {'scope': scope}
        if scope == 'remote':
            remote.update(work_root='/public-flash/user/work', authorized_by='user',
                          authorized_at='2026-11-23')
        case_records.init_case(case, identity, remote=remote)
        if extra_state:
            for stage in case_records.STAGES:
                path = case / stage / 'state.yml'
                value = case_records.load(path)
                value.update(extra_state)
                path.write_text(yaml.safe_dump(value, allow_unicode=True, sort_keys=False))
        for relative, text in docs:
            target = case / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        return case

    def test_local_only_case_may_not_reference_remote_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            case = self._case(root, scope='local-only',
                              docs=[('optimize/notes.md', 'artifacts live in /public-flash/user/work/x\n')])
            errors, _ = records.check(root)
            self.assertTrue(any('remote_scope: local-only' in s for s in errors))
            (case / 'optimize/notes.md').unlink()
            errors, _ = records.check(root)
            self.assertFalse(any('remote_scope: local-only' in s for s in errors))

    def test_remote_case_without_authorization_fails_to_load(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            case = self._case(root, scope='remote', extra_state={'remote_authorized_by': 'agent'})
            errors, _ = records.check(root)
            self.assertTrue(any('remote_authorized_by' in s for s in errors))
            self.assertTrue(case.is_dir())

    def test_inherited_remote_root_is_reported_for_user_confirmation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self._case(root, scope='remote',
                       extra_state={'remote_authorized_by': 'inherited',
                                    'remote_inherited_from': 'case-000'})
            _, warnings = records.check(root)
            self.assertTrue(any('confirm with the user' in s for s in warnings))


if __name__ == '__main__':
    unittest.main()
