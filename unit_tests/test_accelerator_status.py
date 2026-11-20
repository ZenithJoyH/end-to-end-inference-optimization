"""Offline coverage of the accelerator wrapper and native-output parser."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "playbooks" / "filter_plugins"))
from accelerator_status import accelerator_snapshot


class AcceleratorParserTests(unittest.TestCase):
    def snapshot(self, platform, stdout, *, rc=0, stderr=""):
        return accelerator_snapshot(
            {"rc": rc, "stdout": stdout, "stderr": stderr},
            "synthetic-host", platform, "synthetic-query",
        )

    def test_nvidia_process_busy_and_memory_reported_separately(self):
        report = self.snapshot("NVIDIA", """
| NVIDIA-SMI 550.87 Driver Version: 550.87 CUDA Version: 12.4 |
| 0  NVIDIA Example  Off | 00000000:01:00.0 Off | 0 |
| N/A 35C P4 45W / 350W | 800MiB / 16000MiB | 0% Default |
| 1  NVIDIA Example  Off | 00000000:02:00.0 Off | 0 |
| N/A 35C P4 45W / 350W | 700MiB / 16000MiB | 0% Default |
| Processes: |
| GPU GI CI PID Type Process name GPU Memory |
|====|
| 0 N/A N/A 2105 C+G synthetic process 400MiB |
+----+
""")
        self.assertEqual(report["host_alias"], "synthetic-host")
        self.assertEqual(report["query_status"], "succeeded")
        self.assertEqual(report["scope"], "ssh_query_visible_devices_and_processes")
        self.assertEqual(report["format_status"], "recognized")
        self.assertTrue(report["reported_at_utc"].endswith("+00:00"))
        first, second = report["devices"]
        self.assertEqual(first["name"], "NVIDIA Example")
        self.assertEqual(first["pci_bus_id"], "00000000:01:00.0")
        self.assertEqual(first["activity"], "busy")
        self.assertEqual(first["process_status"], "present")
        self.assertEqual(first["observed_pids"], [2105])
        self.assertEqual(first["utilization_percent"], 0)
        self.assertEqual(second["activity"], "no_activity_observed")
        self.assertEqual(second["process_status"], "none_reported")
        self.assertEqual(second["memory_used_mib"], 700)
        self.assertEqual(second["memory_total_mib"], 16000)

    def test_thead_visible_snapshot_with_explicit_empty_table(self):
        report = self.snapshot("T-Head PPU", """
| PPU-SMI 1.28 Driver Version: 1.2.3 |
| 10 PPU-Test N/A | 00000000:87:00.0 | 0 |
| N/A 36C N/A 79W / 440W | 2MiB / 98000MiB | 0% Default |
| 11 PPU-Test N/A | 00000000:88:00.0 | 0 |
| N/A 36C N/A 79W / 440W | N/A | N/A Default |
| Processes: |
|====|
| No running processes found |
+----+
""")
        first, second = report["devices"]
        self.assertEqual((first["index"], first["memory_used_mib"]), (10, 2))
        self.assertEqual(first["activity"], "no_activity_observed")
        self.assertEqual(second["activity"], "unknown")
        self.assertIsNone(second["memory_total_mib"])
        self.assertIsNone(second["utilization_percent"])

    def test_metax_uses_gpu_not_board_index_and_separates_device_inputs(self):
        report = self.snapshot("MetaX", """
| MX-SMI 2.3.1 Kernel Mode Driver Version: 3.8.0 |
| 0 MetaX Example | 2 Off | 0000:15:00.0 | 30% Disabled |
| 69W / 440W | 34C P0 | 312/60000 MiB | Available |
| 0 MetaX Example | 3 Off | 0000:16:00.0 | 0% Disabled |
| 66W / 440W | 34C P0 | 999/60000 MiB | Available |
| Process: |
| GPU PID Process Name GPU Memory |
|====|
| 3 2834 synthetic_process 670 |
+----+
""")
        first, second = report["devices"]
        self.assertEqual([first["index"], second["index"]], [2, 3])
        self.assertEqual((first["activity"], first["memory_used_mib"]), ("busy", 312))
        self.assertEqual((second["activity"], second["observed_pids"]), ("busy", [2834]))

    def test_metax_three_column_table_without_process_data(self):
        report = self.snapshot("MetaX", """
| MX-SMI 2.1.10 Kernel Mode Driver Version: 3.4.0 |
| 4 MetaX Example | 0000:21:00.0 | 0% |
| 34C 60W / 410W | 200/60000 MiB | |
""")
        device, = report["devices"]
        self.assertEqual(device["memory_used_mib"], 200)
        self.assertEqual(device["activity"], "unknown")
        self.assertEqual(device["process_status"], "unknown")

    def test_truncated_malformed_and_unmapped_process_data_stays_unknown(self):
        base = """
| NVIDIA-SMI 550.87 |
| 0 NVIDIA Example Off | 00000000:01:00.0 Off | 0 |
| N/A 35C P4 45W / 350W | 10MiB / 16000MiB | 0% Default |
| Processes: |
|====|
"""
        for tail in (
            "| No running processes found |\n",
            "| Not authorized to view processes |\n+----+",
            "| 9 N/A N/A 2105 C synthetic 3MiB |\n+----+",
        ):
            with self.subTest(tail=tail):
                device, = self.snapshot("NVIDIA", base + tail)["devices"]
                self.assertEqual(device["activity"], "unknown")
                self.assertEqual(device["process_status"], "unknown")

    def test_query_failure_unsupported_format_and_empty_output(self):
        for platform, rc, stdout, stderr, query_status in (
            ("NVIDIA", 127, "", "not found", "failed"),
            ("MetaX", 0, "match asset failed", "", "failed"),
            ("MetaX", 0, "", "未发现匹配的资产", "failed"),
            ("MetaX", 0, "GPU#0 MetaX Example 0000:21:00.0", "", "succeeded"),
            ("Huawei Ascend", 0, "something", "", "succeeded"),
            ("Hygon", 0, "", "", "succeeded"),
            ("Moore Threads", 0, "", "", "succeeded"),
        ):
            with self.subTest(platform=platform, stdout=stdout, stderr=stderr):
                report = self.snapshot(platform, stdout, rc=rc, stderr=stderr)
                self.assertEqual(report["query_status"], query_status)
                self.assertEqual(report["format_status"], "unknown")
                self.assertEqual(report["devices"], [])


if __name__ == "__main__":
    unittest.main()
