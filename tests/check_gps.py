"""Synthetic client profiles and deliberately incomplete, non-installable text."""
from itertools import product
import unittest

from platform_checks.gps import gps


class GPS(unittest.TestCase):
    def test_client(self):
        for build, minimum, inbox in [(15063, False, False), (16299, True, False),
                                      (19045, True, False), (22000, True, True),
                                      (22621, True, True), (22631, True, True),
                                      (26100, True, True)]:
            for arch, hid in product(("arm64", "amd64"), ("QCOM1A6C", "QCOM1A6D")):
                self.assertEqual(gps.client(arch, hid, build),
                                 (minimum and arch == "arm64" and hid == "QCOM1A6C", inbox))
        for value in (16298, 21999, 26101, "26100", 26100.0, True, None, []):
            with self.assertRaises(ValueError):
                gps.client("arm64", "QCOM1A6C", value)

    def test_sections(self):
        example = "[A]\r\nKey = Other ; note\r\n[b]\nKey = Goal\n"
        data = gps.sections(example)
        self.assertEqual(gps.fields(data, "b", "key"), ["goal"])
        self.assertEqual(gps.fields(data, "a", "key"), ["other"])
        for extra in ("[a]", "[B] garbage", "[", "Key = goal", "key = bad", "key =", "\0"):
            with self.assertRaises(ValueError):
                gps.fields(gps.sections(example + extra), "b", "key")
        for key in ("needs", "include"):
            with self.assertRaises(ValueError):
                gps.fields(data, "b", key)
        with self.assertRaises(ValueError):
            gps.fields(data, "c", "key")
