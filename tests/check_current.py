"""Faults in the public helper replay and its ledger join."""
import unittest
from unittest.mock import patch
from hashlib import sha256

from tools import current as c


class Current(unittest.TestCase):
    def test_snapshot(self):
        with patch.object(c.subprocess, "run", side_effect=AssertionError):
            report = c.report()
        self.assertEqual(len(report["helpers"]), 18)
        self.assertEqual({h["replay"] for h in report["helpers"]}, {"NOT_RUN"})
        self.assertEqual(report["integration"]["replay"], "NOT_RUN")
        rows = {r["ID"]: r for r in report["features"]}
        self.assertEqual(len(rows), 68)
        self.assertEqual([k for k in rows if rows[k]["optional"]], ["P04"])
        self.assertEqual(rows["V07"]["helpers"], ["gamut"])
        self.assertEqual(set(rows["S07"]["helpers"]), {"gpi", "haptic"})
        for r in rows.values():
            self.assertEqual((r["Compile"], r["Virtual"], r["WindowsRuntime"], r["Physical"]),
                             ("NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"))

    def test_coverage(self):
        with patch.object(c, "PINS", dict(list(c.PINS.items())[:-1])):
            with self.assertRaisesRegex(ValueError, "matrix coverage"):
                c.report()

    def test_source(self):
        with patch.object(c, "bundle", side_effect=["bad", c.BUNDLE]):
            with self.assertRaisesRegex(ValueError, "source inventory"):
                c.report()

    def test_output(self):
        digest = b"a" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            c.validate(digest + b"!", sha256(digest).hexdigest(), digest.decode())

    def test_elf(self):
        data = b"b" * 64
        with self.assertRaisesRegex(ValueError, "missing ELF"):
            c.validate(data, sha256(data).hexdigest(), "a" * 64)

    def test_after(self):
        with patch.object(c, "bundle", side_effect=[c.BUNDLE, "bad"]):
            with self.assertRaisesRegex(ValueError, "changed during"):
                c.report()

    def test_integration(self):
        with patch.object(c, "execute", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                c.integration()

    def test_partial(self):
        with patch.object(c, "execute", side_effect=TimeoutError), \
             patch.object(c.evidence, "execute", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                c.report(True)
