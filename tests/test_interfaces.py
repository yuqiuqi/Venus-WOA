"""Synthetic interface fixtures. No vendor data."""
import unittest

from tools import interfaces as api
from test_ufs import words


class Interfaces(unittest.TestCase):
    def test_namespace(self):
        sample = r"""
[Version]
Id=Example,ACPI\XYZ0001
[Test.NTamd64]
%name%=Install,ACPI\XYZ0001
[Test.NTARM64.10.0...99]
; ignored=Install,ACPI\XYZ0001
%name%=Install,DEMO\XYZ0001 ; ACPI\XYZ0001
"""
        self.assertEqual(api.models(sample), {r"DEMO\XYZ0001"})

    def test_non_models(self):
        for text in ("", "[Test.NTARM64.Services]\nx=y,z", "[ARM64]\nx=y,z",
                     "[X.NTARM64]\n; x=y,z"):
            with self.assertRaises(ValueError):
                api.models(text)

    def test_pairing(self):
        self.assertEqual(api.pairs(b"a\0b\0", words(1, 2), {1: "p", 2: "q"}), {"a": "p", "b": "q"})
        for names in (b"", b"a", b"a\0", b"a\0a\0", b"a\0\0"):
            with self.assertRaises(ValueError):
                api.pairs(names, words(1, 2), {1: "p", 2: "q"})
        with self.assertRaises(ValueError):
            api.pairs(b"a\0", words(3), {})

    def test_scoped_status(self):
        sample = "Device (DEMO) { Name (X, One) } Device (NEXT) { Return (Zero) }"
        self.assertNotIn("Return", api.block(sample, "Device", "DEMO"))
        for text in ("", sample * 2, "Device (DEMO) { { }"):
            with self.assertRaises(ValueError):
                api.block(text, "Device", "DEMO")

    def test_channels(self):
        for data in ([], [(0, 0), (0, 1)], [(30, 0)], [(1, 3)], [(1, -1)]):
            with self.assertRaises(ValueError):
                api.channels(data, 30, {0, 1, 2})
        self.assertEqual(api.channels([(1, 0)], 30, {0}), {1: 0})
