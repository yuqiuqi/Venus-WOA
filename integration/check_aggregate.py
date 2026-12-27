"""Fail closed on incomplete aggregate diagnostics."""
import subprocess
import unittest
from unittest.mock import patch

from integration import aggregate as a


class Aggregate(unittest.TestCase):
    def test_static(self):
        with patch.object(a, "exercise", side_effect=AssertionError):
            result = a.report()
        self.assertEqual(result["combined"], {"status": "NOT_RUN"})
        rows, helpers = result["features"], result["helpers"]
        self.assertEqual(len(helpers), 36)
        self.assertEqual(len(rows), 68)
        self.assertEqual(sum(bool(x["helpers"]) for x in rows), 36)
        self.assertEqual([x["ID"] for x in rows if x["optional"]], ["P04"])
        for row in rows:
            self.assertEqual(set(row["helpers"]),
                             {h["helper"] for h in helpers if row["ID"] in h["features"]})
            self.assertEqual([row[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")],
                             ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"])
        self.assertTrue(all(h["replay"] == "NOT_RUN" for h in helpers))

    def test_input_changes(self):
        for values in (["bad"], [a.BUNDLE, "bad"]):
            with patch.object(a, "bundle", side_effect=values), self.assertRaises(ValueError):
                a.report()
        for field in ("c_sha256", "arm64_coff", "features", "command"):
            rows = a.report()["helpers"]
            rows[-1][field] = "wrong"
            with self.assertRaises(ValueError):
                a.validate(rows)
        rows = a.report()["helpers"]
        for broken in (rows[:-1], rows + rows[:1], rows[::-1]):
            with self.assertRaises(ValueError):
                a.validate(broken)

    def test_symbols(self):
        for name, symbols in (("pair", []), ("pair", ["venus_gpio_domain"]*2),
                              ("pair", ["other"]), ("gpio", ["venus_gpio_domain"]),
                              ("usb_irq", []), ("haptic", ["__security_cookie"])):
            with self.assertRaises(ValueError):
                a.dependencies(name, symbols)
        a.dependencies("pair", ["venus_gpio_domain"])
        for data in ("0 R venus_gpio_pair", "0 T unexpected", "0 D venus_gpio_pair",
                     "0 T venus_gpio_pair\n0 T venus_gpio_pair", "0 T venus_gpio_pair\n0 R extra"):
            with self.assertRaises(ValueError):
                a.definitions("pair", data)
        self.assertEqual(a.definitions("pair", "0 T venus_gpio_pair"), ["venus_gpio_pair"])

    def test_link_failure(self):
        for code, out, err, image in [(0, b"", b"", True), (1, b"", b"other", False),
                                      (1, b"extra", b"", False)]:
            with self.assertRaises(ValueError):
                a.probe.blocked(subprocess.CompletedProcess([], code, out, err), image)

    def test_join(self):
        rows = a.report()["features"]
        self.assertEqual(next(r for r in rows if r["ID"] == "V06")["helpers"],
                         ["adreno", "hrv", "revision"])
        self.assertEqual(next(r for r in rows if r["ID"] == "A06")["helpers"],
                         ["banks", "gpio", "pair", "polarity"])
        self.assertEqual(a.definitions("camera", "0 T venus_camera_diff\n" +
                         "\n".join("4 R " + x for x in a.CONSTANTS["camera"])), ["venus_camera_diff"])

    def test_complete(self):
        with patch.object(a, "windows", return_value=(a.LINK, 36, 39, a.SUBLINK, 10, 10)) as win, patch.object(
                a, "linux", return_value=(a.HOST, a.GUEST, 19)) as linux:
            data = a.report(True)
        win.assert_called_once()
        linux.assert_called_once()
        self.assertEqual(data["combined"]["pe_link"], "BLOCKED")
        self.assertEqual(data["combined"]["arm64_objects"], 36)
        self.assertEqual(data["combined"]["contract_only_objects"], 10)
        self.assertEqual(data["combined"]["contract_only_exports"], 10)
        self.assertEqual(data["combined"]["contract_only_pe_sha256"], a.SUBLINK)
        self.assertEqual(data["combined"]["windows"], "NOT_RUN")
        self.assertEqual(data["combined"]["physical"], "NOT_TESTED")
        self.assertTrue(all(h["replay"] == "NOT_RUN" for h in data["helpers"]))

    def test_missing_sublink(self):
        valid = (a.LINK, 36, 39, a.SUBLINK, 10, 10)
        bad = [a.LINK, valid[:3], valid[:-1]]
        for i, replacement in enumerate(("bad", 35, 38, "bad", 9, 9)):
            bad.append(valid[:i] + (replacement,) + valid[i+1:])
        for result in bad:
            with self.subTest(result=result), patch.object(a, "windows", return_value=result), \
                    patch.object(a, "linux", return_value=(a.HOST, a.GUEST, 19)), \
                    self.assertRaises(ValueError):
                a.report(True)

    def test_receipt(self):
        with patch.object(a, "exercise", return_value=None), self.assertRaises(ValueError):
            a.report(True)
        with patch.object(a, "exercise", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            a.report(True)
        for bad in (None, (), ("bad", a.GUEST, 19), (a.HOST, a.GUEST, 18)):
            with patch.object(a, "linux", return_value=bad), patch.object(
                    a, "windows", return_value=(a.LINK, 36, 39, a.SUBLINK, 10, 10)), self.assertRaises(ValueError):
                a.exercise([])
        for bad in (None, "", "unexpected"):
            with patch.object(a, "linux", return_value=(a.HOST, a.GUEST, 19)), patch.object(
                    a, "windows", return_value=bad), self.assertRaises(ValueError):
                a.exercise([])
