"""Negative and scope tests for the extended offline report."""
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

from integration import portfolio as p


class Portfolio(unittest.TestCase):
    def test_static(self):
        with patch.object(p, "exercise", side_effect=AssertionError):
            data = p.report()
        self.assertEqual(data["combined"], {"status": "NOT_RUN"})
        self.assertEqual(len(data["helpers"]), 59)
        self.assertEqual(len({h["helper"] for h in data["helpers"]}), 59)
        self.assertTrue(all(h["replay"] == "NOT_RUN" for h in data["helpers"]))
        self.assertEqual(len(data["features"]), 68)
        rows = {r["ID"]: r for r in data["features"]}
        self.assertEqual(len(rows), 68)
        self.assertEqual([k for k, r in rows.items() if r["optional"]], ["P04"])
        for key, row in rows.items():
            self.assertEqual(row["helpers"], [h["helper"] for h in data["helpers"]
                                              if key in h["features"]])
            self.assertEqual([row[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")],
                             ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"])
        self.assertEqual(rows["N08"]["helpers"], ["satellite"])
        self.assertEqual(rows["N08"]["audits"], ["abi", "gps"])
        self.assertEqual(rows["E04"]["audits"], ["hyp"])
        self.assertFalse(rows["E04"]["helpers"])
        self.assertEqual(rows["P06"]["helpers"][-2:], ["temperature", "wait"])
        self.assertEqual(rows["P07"]["helpers"][-2:], ["thermal", "wait"])
        self.assertEqual(rows["P10"]["helpers"][-1], "notify")
        self.assertEqual(set(data["audits"]), {"gps", "hyp", "abi"})
        self.assertTrue(all(a["replay"] == "NOT_RUN" for a in data["audits"].values()))

    def test_pins(self):
        for calls in [("bad",), (p.BUNDLE, "bad")]:
            with patch.object(p, "bundle", side_effect=calls), self.assertRaises(ValueError):
                p.report()
        with patch.object(p.j, "report", return_value={}), self.assertRaises(ValueError):
            p.report()
        with patch.object(p, "exercise", return_value=None), self.assertRaises(ValueError):
            p.report(True)

    def test_provider(self):
        observed = p.provider(CompletedProcess([], 1, b"", p.MISSING), False)
        self.assertEqual(observed, p.sha256(p.MISSING).hexdigest())
        for rc, out, err, exists in [(0, b"", p.MISSING, False), (1, b"extra", p.MISSING, False),
                                     (1, b"", p.MISSING, True), (1, b"", p.MISSING+b"x", False),
                                     (1, b"", b"", False)]:
            with self.assertRaises(ValueError):
                p.provider(CompletedProcess([], rc, out, err), exists)


    def test_missing_observation(self):
        old = (p.j.p.prior.LINK, p.SUBSET, 59, 62, 6, 5)
        for value in (old, old + ("altered",)):
            with patch.object(p, "exercise", return_value=(value, (p.HOST, p.GUEST, 42))):
                with self.assertRaises(ValueError):
                    p.report(True)

    def test_combined_receipts(self):
        win = (p.j.p.prior.LINK, p.SUBSET, 59, 62, 6, 5, p.sha256(p.MISSING).hexdigest())
        linux = (p.HOST, p.GUEST, 42)
        with patch.object(p, "exercise", return_value=(win, linux)):
            data = p.report(True)
        self.assertEqual(data["combined"]["providers"]["thermal"], ["zones"])
        self.assertEqual(data["combined"]["pe_link"], "BLOCKED")
        for key, expected in [("windows", "NOT_RUN"), ("physical", "NOT_TESTED"),
                              ("wdk", "NOT_ATTEMPTED")]:
            self.assertEqual(data["combined"][key], expected)
        for i in range(len(win) + len(linux)):
            values = list(win + linux)
            values[i] = None
            receipt = tuple(values[:len(win)]), tuple(values[len(win):])
            with patch.object(p, "exercise", return_value=receipt), self.assertRaises(ValueError):
                p.report(True)
