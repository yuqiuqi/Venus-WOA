"""Regression gates for the platform integration report."""
import subprocess
import unittest
from unittest.mock import patch

from integration import platforms as p


class Platforms(unittest.TestCase):
    def test_join(self):
        with patch.object(p, "exercise", side_effect=AssertionError):
            data = p.report()
        self.assertEqual(data["combined"], {"status": "NOT_RUN"})
        rows = data["features"]
        helpers = data["helpers"]
        self.assertEqual((len(rows), len(helpers)), (68, 48))
        self.assertEqual(len({h["helper"] for h in helpers}), 48)
        self.assertEqual(sum(bool(r["helpers"]) for r in rows), 46)
        self.assertEqual([r["ID"] for r in rows if r["optional"]], ["P04"])
        assignments = {h["helper"]: h["features"] for h in helpers}
        self.assertEqual(assignments["epss"], ["A02"])
        self.assertEqual(assignments["amps"], ["R01", "R03"])
        self.assertEqual(assignments["ipa"], ["N04"])
        self.assertEqual(assignments["smmu"], ["A09", "V06"])
        for r in rows:
            self.assertEqual(r["helpers"], [h["helper"] for h in helpers if r["ID"] in h["features"]])
            self.assertEqual([r[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")],
                             ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"])
        self.assertTrue(all(h["replay"] == "NOT_RUN" for h in helpers))

    def test_drift(self):
        for values in [["bad"], [p.BUNDLE, "bad"]]:
            with patch.object(p, "bundle", side_effect=values), self.assertRaises(ValueError):
                p.report()
        with patch.object(p, "exercise", return_value=None), self.assertRaises(ValueError):
            p.report(True)

    def test_missing_provider(self):
        for rc, out, err, exists in [(0, b"", p.MISSING, False), (1, b"extra", p.MISSING, False),
                                     (1, b"", p.MISSING, True), (1, b"", b"", False),
                                     (1, b"", p.MISSING + b"extra", False)]:
            with self.assertRaises(ValueError):
                p.missing(subprocess.CompletedProcess([], rc, out, err), exists)
        p.missing(subprocess.CompletedProcess([], 1, b"", p.MISSING), False)

    def test_symbols(self):
        for name, code, refs in [("capacity", "venus_capacity_consensus", []),
                                 ("capacity", "venus_capacity_consensus", ["other"]),
                                 ("dsp", "venus_dsp_map", ["venus_battery_sample"]),
                                 ("events", "venus_dsp_map", [])]:
            with self.assertRaises(ValueError):
                p.symbols(name, "00000000 T " + code, refs)
        for text in ["", "00000000 R venus_ipcc_key", "0 T venus_ipcc_key\n0 T unexpected"]:
            with self.assertRaises(ValueError):
                p.symbols("ipcc", text, [])
        p.symbols("capacity", "00000000 T venus_capacity_consensus", ["venus_battery_sample"])

    def test_missing_observation(self):
        incomplete = ((p.prior.LINK, p.SUBSET), (p.HOST, p.GUEST, 31))
        with patch.object(p, "exercise", return_value=incomplete), self.assertRaises(ValueError):
            p.report(True)
        result = subprocess.CompletedProcess([], 1, b"", p.MISSING)
        self.assertEqual(p.missing(result, False),
                         "bc086537977e8936adc7149b1f3a79fcd8086440c6fd5290f04b77b1d9c2b4d7")

    def test_prior_changed_during_execution(self):
        original = p.prior.report
        receipt = ((p.prior.LINK, p.SUBSET,
                    "bc086537977e8936adc7149b1f3a79fcd8086440c6fd5290f04b77b1d9c2b4d7",
                    48, 51, 13, 12), (p.HOST, p.GUEST, 31))
        with patch.object(p, "exercise", return_value=receipt):
            self.assertEqual(p.report(True)["combined"]["arm64_objects"], 48)
            changed = original()
            changed["helpers"][0]["c_sha256"] = "bad"
            with patch.object(p.prior, "report", side_effect=[original(), changed]):
                with self.assertRaises(ValueError):
                    p.report(True)

    def test_pin_drift(self):
        for index in range(6):
            altered = list(p.PINS["ipa"])
            altered[index] = ["A01", "amps.md", "venus_amp_pair", "0"*64, "1"*64, "2"*64][index]
            with patch.dict(p.PINS, ipa=tuple(altered)), self.assertRaises(ValueError):
                p.report()

    def test_stale_receipts(self):
        digest = "bc086537977e8936adc7149b1f3a79fcd8086440c6fd5290f04b77b1d9c2b4d7"
        valid = (p.prior.LINK, p.SUBSET, digest, 48, 51, 13, 12)
        linux = (p.HOST, p.GUEST, 31)
        for i, stale in enumerate(["stale", "old", None, 44, 47, 9, 8]):
            receipt = (valid[:i] + (stale,) + valid[i+1:], linux)
            with patch.object(p, "exercise", return_value=receipt), self.assertRaises(ValueError):
                p.report(True)
        for stale in [("bad", p.GUEST, 31), (p.HOST, "bad", 31), (p.HOST, p.GUEST, 27)]:
            with patch.object(p, "exercise", return_value=(valid, stale)), self.assertRaises(ValueError):
                p.report(True)
