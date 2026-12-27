"""Offline tests of the joined evidence and diagnostic expectations."""
import subprocess
import unittest
from unittest.mock import patch

from integration import joined as j


class Joined(unittest.TestCase):
    def test_inventory(self):
        with patch.object(j, "exercise", side_effect=AssertionError):
            data = j.report()
        self.assertEqual(data["combined"], {"status": "NOT_RUN"})
        helpers = data["helpers"]
        self.assertEqual(len(helpers), 54)
        self.assertEqual(len({h["helper"] for h in helpers}), 54)
        self.assertTrue(all(h["replay"] == "NOT_RUN" for h in helpers))
        rows = data["features"]
        self.assertEqual(len(rows), 68)
        self.assertEqual(len({r["ID"] for r in rows}), 68)
        self.assertEqual([r["ID"] for r in rows if r["optional"]], ["P04"])
        self.assertEqual(sum(bool(r["helpers"]) for r in rows), 49)
        for r in rows:
            self.assertEqual(r["helpers"], [h["helper"] for h in helpers if r["ID"] in h["features"]])
            self.assertEqual([r[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")],
                             ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"])
        assignments = {h["helper"]: h["features"] for h in helpers}
        for name in ("first", "debounce", "mask"):
            self.assertEqual(assignments[name], ["A11"])
        self.assertEqual(assignments["parent"], ["P08"])
        self.assertEqual(assignments["residency"], ["P08", "P09"])
        self.assertEqual(assignments["wired"], ["P02"])

    def test_drift(self):
        for values in [["bad"], [j.BUNDLE, "bad"]]:
            with patch.object(j, "bundle", side_effect=values), self.assertRaises(ValueError):
                j.report()
        with patch.object(j, "exercise", return_value=None), self.assertRaises(ValueError):
            j.report(True)
        old = j.p.report
        n = 0

        def upstream():
            nonlocal n
            result = old()
            n += 1
            if n == 2:
                result["helpers"].clear()
            return result

        with patch.object(j.p, "report", side_effect=upstream), self.assertRaises(ValueError):
            j.report()

    def test_diagnostics(self):
        for name, symbol, count in [("buttons", "venus_button_diff", 1),
                                    ("polarity", "venus_active_both", 3)]:
            msg = ("lld-link: error: undefined symbol: " + symbol + "\n" +
                   ">>> referenced by first.obj:(venus_first_irq)\n" * count).encode()
            j.omission(name, subprocess.CompletedProcess([], 1, b"", msg), False)
            for code, out, err, exists in [(0, b"", msg, False), (1, b"", msg, True),
                                           (1, b"extra", msg, False), (1, b"", msg[:-1], False),
                                           (1, b"", msg.replace(b"first.obj", b"x.obj"), False),
                                           (1, b"", msg.replace(b"symbol:", b"symbol: x"), False),
                                           (1, b"", msg+b"unrelated", False)]:
                with self.assertRaises(ValueError):
                    j.omission(name, subprocess.CompletedProcess([], code, out, err), exists)

    def test_symbols(self):
        names = ["venus_active_both", "venus_button_diff"]
        valid = "00000000 T venus_first_irq"
        j.symbols("first", valid, names)
        for refs in [[], names[:1], names+["other"]]:
            with self.assertRaises(ValueError):
                j.symbols("first", valid, refs)
        for definition in [valid+"x", valid.replace(" T ", " R "), valid+"\n"+valid]:
            with self.assertRaises(ValueError):
                j.symbols("first", definition, names)
        with self.assertRaises(ValueError):
            j.symbols("mask", "00000000 T venus_pm01_support", names)

    def test_partial_receipt(self):
        missing = {k: j.sha256(v).hexdigest() for k, v in j.MISSING.items()}
        win = (j.p.prior.LINK, j.SUBSET, missing, 54, 57, 8, 6)
        linux = (j.HOST, j.GUEST, 37)
        for result in [(win, (j.HOST, j.GUEST, 36)),
                       (win[:2] + ({},) + win[3:], linux),
                       (win[:-1] + (5,), linux), (win, (j.GUEST, j.HOST, 37))]:
            with patch.object(j, "exercise", return_value=result), self.assertRaises(ValueError):
                j.report(True)
