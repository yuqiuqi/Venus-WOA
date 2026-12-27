"""Synthetic suite receipt boundaries."""
import unittest
from unittest.mock import patch

from audits import suite


REFS = ("\n>>> referenced by usb_irq.obj:(venus_usb_irq_diff)" * 2 +
        "\n>>> referenced by haptic.obj:(venus_haptic_diff)\n>>> referenced 1 more times")
DIAGNOSTIC = "\n\n".join("lld-link: error: undefined symbol: " + name + REFS
                         for name in ("__security_cookie", "__security_check_cookie")) + "\n"


class Suite(unittest.TestCase):
    def test_static(self):
        with patch.object(suite, "combined", side_effect=AssertionError):
            data = suite.report()
        self.assertEqual(data["combined"], {"status": "NOT_RUN"})
        self.assertEqual(len(data["helpers"]), 26)
        rows = data["features"]
        self.assertEqual(len(rows), 68)
        self.assertEqual(sum(bool(r["helpers"]) for r in rows), 33)
        self.assertEqual([r["ID"] for r in rows if r["optional"]], ["P04"])
        for r in rows:
            self.assertEqual([r[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")],
                             ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"])
            self.assertEqual(set(r["helpers"]),
                             {h["helper"] for h in data["helpers"] if r["ID"] in h["features"]})
        self.assertEqual({h["replay"] for h in data["helpers"]}, {"NOT_RUN"})

    def test_drift(self):
        for values in [("bad",), (suite.BUNDLE, "bad")]:
            with patch.object(suite, "bundle", side_effect=values), self.assertRaises(ValueError):
                suite.report()

    def test_inventory(self):
        for change in ("missing", "extra", "coff", "feature"):
            rows = suite.report()["helpers"]
            if change == "missing":
                rows.pop()
            elif change == "extra":
                rows.append(rows[-1])
            elif change == "coff":
                rows[-1]["arm64_coff"] = "0"*64
            else:
                rows[-1]["features"] = ["P04"]
            with self.assertRaises(ValueError):
                suite.validate(rows)

    def test_objects(self):
        for name, symbols in [("haptic", set()), ("usb_irq", {b"__security_cookie"}),
                              ("clone", {b"other"})]:
            with self.assertRaises(ValueError):
                suite.undefined(name, symbols)

    @patch.object(suite, "windows", return_value=(DIAGNOSTIC, 26, 29))
    def test_incomplete(self, windows):
        for result in [None, (suite.HOST, suite.GUEST, 8), ("bad", suite.GUEST, 9),
                       (suite.HOST, "bad", 9)]:
            with patch.object(suite, "linux", return_value=result), self.assertRaises(ValueError):
                suite.report(True)
        with patch.object(suite, "linux", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            suite.report(True)

    @patch.object(suite, "windows", return_value=(DIAGNOSTIC, 26, 29))
    def test_dispatch(self, windows):
        with patch.object(suite, "linux", return_value=(suite.HOST, suite.GUEST, 9)) as called:
            combined = suite.report(True)["combined"]
        called.assert_called_once()
        windows.assert_called_once()
        self.assertEqual(combined["killed"], 9)

    @patch.object(suite, "linux", return_value=(suite.HOST, suite.GUEST, 9))
    def test_missing_link(self, linux):
        for result in [None, (None, 26, 29), ("", 26, 29), (DIAGNOSTIC + "extra", 26, 29),
                       (DIAGNOSTIC, 25, 29), (DIAGNOSTIC, 26, 28)]:
            with patch.object(suite, "windows", return_value=result), self.assertRaises(ValueError):
                suite.report(True)
