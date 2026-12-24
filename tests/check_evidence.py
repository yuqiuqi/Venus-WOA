from hashlib import sha256
import unittest
from unittest.mock import patch

from tools import evidence, ledger


class EvidenceTests(unittest.TestCase):
    def test_scope(self):
        data = evidence.report()
        self.assertEqual(68, len(data["features"]))
        self.assertEqual(8, len(data["helpers"]))
        for row in data["features"]:
            self.assertEqual([row[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")],
                             ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"])
        self.assertEqual(data["features"][3]["helpers"], ["storage", "ufs_clock"])
        self.assertEqual(data["features"][0]["helpers"], [])
        self.assertTrue(all(h["replay"] == "NOT_RUN" for h in data["helpers"]))
        self.assertEqual(data["windows"]["wdk_link"], "NOT_ATTEMPTED")
        self.assertEqual(data["windows"]["toolbox_execution"], "FAILED")

    def test_promotion(self):
        matrix, rows = ledger.load()
        rows[3]["Compile"] = "PASS"
        with patch.object(evidence, "inputs", return_value=(matrix, rows)):
            with self.assertRaises(ValueError):
                evidence.report()

    def test_receipt_corruption(self):
        data = evidence.manifest()
        for changed in (data[:-1], data + b"x", data.replace(b"A04", b"A01"),
                        data.replace(b"storage", b"unknown")):
            with self.assertRaises(ValueError):
                evidence.parse(changed)

    def test_output_integrity(self):
        for profile in evidence.parse(evidence.manifest()):
            with self.assertRaises(ValueError):
                evidence.verify_output(profile, (profile["arm64_coff"] + " " +
                                                     profile["linux_arm64_elf"] + " drift").encode())

    def test_source_drift(self):
        real = evidence.source_hash

        def drift(path):
            return "0"*64 if path == "tools/swr.py" else real(path)

        with patch.object(evidence, "source_hash", side_effect=drift), \
                patch.object(evidence, "execute", return_value=b"") as execute:
            with self.assertRaisesRegex(ValueError, "helper source bundle changed"):
                evidence.report(replay=True)
            execute.assert_not_called()

    def test_abort_on_first_failure(self):
        with patch.object(evidence, "execute", return_value=b"") as execute:
            with self.assertRaises(ValueError):
                evidence.report(replay=True)
            self.assertEqual(execute.call_count, 1)

    def test_artifact_substitution(self):
        for profile in evidence.parse(evidence.manifest()):
            guest, obj = (profile[key].encode() for key in ("linux_arm64_elf", "arm64_coff"))
            for bad in (guest + b" " + guest, obj + b" " + obj):
                replaced = dict(profile, output_sha256=sha256(bad).hexdigest())
                with self.assertRaises(ValueError):
                    evidence.verify_output(replaced, bad)

    def test_late_failure(self):
        for failed in range(8):
            with patch.object(evidence, "execute", return_value=b"") as execute, \
                    patch.object(evidence, "verify_output",
                                 side_effect=[None]*failed + [ValueError("drift")]):
                with self.assertRaisesRegex(ValueError, "drift"):
                    evidence.report(replay=True)
                self.assertEqual(execute.call_count, failed + 1)

    def test_restoration(self):
        with patch.object(evidence, "bundle", side_effect=[evidence.BUNDLE, "0"*64]), \
                patch.object(evidence, "execute"), patch.object(evidence, "verify_output"):
            with self.assertRaisesRegex(ValueError, "changed during replay"):
                evidence.report(replay=True)
