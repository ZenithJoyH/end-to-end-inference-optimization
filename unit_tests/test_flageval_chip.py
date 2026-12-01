"""Chip metadata validation; fixtures do not represent hardware test results."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation/accuracy"))
from flageval_chip import validate_chip, validate_service_chip


class FlagEvalChipTest(unittest.TestCase):
    @staticmethod
    def service(platform, device):
        return {"performance_context": {"platform": platform, "device_model": device}}

    def test_actual_model_tokens_bind_all_six_project_platforms(self):
        cases = [
            ("NVIDIA", "NVIDIA H100 80GB HBM3", "Nvidia-H100"),
            ("MetaX", "MetaX C550", "MetaX-C550"),
            ("metax", "C588 128GB", "MetaX-C588"),
            ("T-Head PPU", "PPU-ZW810E", "T-Head-ZW810E"),
            ("Huawei Ascend", "Ascend 910B", "Huawei-Ascend910B"),
            ("Moore Threads", "MTT S4000", "MooreThreads-MTTS4000"),
            ("Hygon", "DCU K100", "Hygon-DCUK100"),
        ]
        for platform, raw, chip in cases:
            with self.subTest(platform=platform, chip=chip):
                self.assertEqual(validate_service_chip(chip, self.service(platform, raw)), chip)

    def test_bad_vendor_wrong_chip_and_partial_chip_substrings_are_rejected(self):
        for chip in ("Nvidia-H100", "MetaX-C588", "MetaX-C55", "MetaX-MetaX"):
            with self.subTest(chip=chip), self.assertRaises(ValueError):
                validate_service_chip(chip, self.service("metax", "MetaX C550 64GB"))
        with self.assertRaisesRegex(ValueError, "contradicts"):
            validate_service_chip("MetaX-H100", self.service("metax", "NVIDIA H100"))
        for chip in ("Nvidia-80GB", "Nvidia-HBM3", "Nvidia-PCIe"):
            with self.subTest(chip=chip), self.assertRaises(ValueError):
                validate_service_chip(chip, self.service("nvidia", "NVIDIA H100 PCIe 80GB HBM3"))

    def test_missing_or_unknown_hardware_never_defaults_to_h100(self):
        for platform, device in (("", "C550"), ("metax", ""), ("unknown", "C550")):
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                validate_service_chip("MetaX-C550", self.service(platform, device))

    def test_vendor_chip_format_is_not_a_fabricated_official_chip_enumeration(self):
        self.assertEqual(validate_chip("OtherVendor-X1"), "OtherVendor-X1")
        for chip in (None, "Nvidia", "hygon", "T-Head", "Nvidia-H100 ", "Nvidia\n-H100", "Vendor-<Chip>"):
            with self.subTest(chip=chip), self.assertRaises(ValueError):
                validate_chip(chip)
