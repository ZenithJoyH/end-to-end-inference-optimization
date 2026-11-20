"""Offline evidence scope, selected mappings and PID reuse tests."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import runtime_evidence as runtime


class RuntimeEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.proc = Path(temp.name)
        self.pid = 381
        self.directory = self.proc / str(self.pid)
        (self.directory / 'ns').mkdir(parents=True)
        (self.proc / 'self/ns').mkdir(parents=True)
        (self.directory / 'ns/pid').symlink_to('pid:[4001]')
        (self.proc / 'self/ns/pid').symlink_to('pid:[4000]')
        (self.proc / 'sys/kernel/random').mkdir(parents=True)
        (self.proc / 'sys/kernel/random/boot_id').write_text('aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee')
        (self.directory / 'stat').write_text('381 (native client (worker)) S ' + '0 ' * 18 + '148 0\n')
        (self.directory / 'cmdline').write_bytes(b'python\0--synthetic\0')
        (self.directory / 'status').write_text('Name:\tfake\nNSpid:\t381\t19\n')
        (self.directory / 'environ').write_bytes(b'UNRELATED=private\0RANK=9\0LOCAL_RANK=1\0WORLD_SIZE=16\0')
        self.identity = runtime.read_process_identity(self.proc, self.pid)

    def test_host_namespace_mapping_and_rank_are_labelled(self):
        result = runtime.observe_process(self.pid, proc_root=self.proc)
        self.assertEqual(result['process_identity'], self.identity)
        self.assertEqual(self.identity['start_ticks'], 148)
        self.assertEqual(result['pid_namespace']['pids_from_procfs_to_innermost'], [381, 19])
        self.assertEqual(result['pid_namespace']['target_pid_namespace'], 'pid:[4001]')
        self.assertEqual(result['rank_environment_hints'], {'RANK': 9, 'LOCAL_RANK': 1, 'WORLD_SIZE': 16})
        self.assertNotIn('private', str(result))
        (self.directory / 'status').write_text('NSpid:\t777\t19\n')
        (self.directory / 'environ').write_bytes(b'RANK=foo\0LOCAL_RANK=1\0LOCAL_RANK=2\0')
        result = runtime.observe_process(self.pid, proc_root=self.proc)
        self.assertIsNone(result['pid_namespace']['pids_from_procfs_to_innermost'])
        self.assertEqual(result['rank_environment_hints'], {})

    def test_matches_same_mapped_inode_and_refuses_reused_identity(self):
        path = self.directory / 'root/opt/lib/libsample.so'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'fixture')
        stat = path.stat()
        device = f'{os.major(stat.st_dev):02x}:{os.minor(stat.st_dev):02x}'
        (self.directory / 'maps').write_text(
            f'0001-0002 r-xp 00000 {device} {stat.st_ino} /opt/lib/libsample.so\n'
            f'0002-0003 r--p 01000 {device} {stat.st_ino} /opt/lib/libsample.so\n'
            f'0003-0004 r-xp 02000 {device} {stat.st_ino} /opt/lib/libgone.so (deleted)\n')
        args = (self.pid, self.identity, 'pid:[4001]', ['libsample.so', 'libgone.so', 'libmissing.so'])
        report = runtime.process_mappings(*args, proc_root=self.proc)
        exact, deleted, missing = report['libraries']
        self.assertEqual(exact['mappings'], [{'path': '/opt/lib/libsample.so', 'deleted': False,
                                             'path_visibility': 'visible'}])
        self.assertEqual(deleted['mappings'][0]['path_visibility'], 'deleted')
        self.assertEqual(missing['status'], 'not_observed')
        self.assertIn('dispatch unverified', report['observation_boundary'])
        with patch.object(runtime, 'read_process_identity', side_effect=[
                self.identity, dict(self.identity, start_ticks=249)]):
            with self.assertRaisesRegex(ValueError, 'after'):
                runtime.process_mappings(*args, proc_root=self.proc)
        with self.assertRaisesRegex(ValueError, 'before'):
            runtime.process_mappings(self.pid, self.identity, 'pid:[7777]', args[-1], proc_root=self.proc)

    def test_python_candidates_do_not_imply_process_mapping(self):
        result = runtime.python_evidence(['missing-distribution-fixture'], ['json', 'missing_module_fixture'])
        self.assertEqual(result['distributions'][0]['status'], 'unknown')
        self.assertEqual(result['module_candidates'][0]['status'], 'candidate')
        self.assertEqual(result['module_candidates'][1]['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
