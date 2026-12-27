"""Synthetic structural tests. No vendor payloads or device I/O."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from runpy import run_path
from struct import pack
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from platform_checks import refresh as r
from tools.reverse_review import mutant


def synthetic(size, value):
    return pack(">5xH", size) + bytes([value]) * size


def fixture():
    modes = {}
    pins = {}
    for rate, tag in ((60, 11), (120, 22)):
        blob = b"".join(synthetic(n, tag) for n in (3, 2, 2, 3))
        modes[rate] = {r.KEY: blob, r.KEY+"-state": b"dsi_lp_mode\0"}
        pins[rate] = sha256(blob).hexdigest()
    return modes, pins


class Cases(unittest.TestCase):
    def test_flag(self):
        allowed = {(False, False, False, False, change, splash)
                   for change, splash in [(False, False), (False, True), (True, True)]}
        for bits in product((False, True), repeat=6):
            self.assertIs(r.adds_dms(*bits), bits in allowed)
        for i in range(6):
            bits = [False]*6
            bits[i] = 0
            with self.assertRaises(ValueError):
                r.adds_dms(*bits)

    def test_lengths(self):
        for n in (1, 2, 3, 127, 128, 255, 256, 257, 409):
            data = synthetic(n, 23)
            self.assertEqual(r.sizes(data), [n])
            for cut in range(len(data)):
                with self.assertRaises(ValueError):
                    r.sizes(data[:cut])
            for tail in range(1, 7):
                with self.assertRaises(ValueError):
                    r.sizes(data + bytes(tail))
        for data in (synthetic(0, 0), bytes(1025), synthetic(1018, 0)):
            with self.assertRaises(ValueError):
                r.sizes(data)
        self.assertEqual(r.sizes(synthetic(1017, 0)), [1017])

    def test_modes(self):
        modes, pins = fixture()
        self.assertEqual(r.verify(dict(reversed(list(modes.items()))), pins), [60, 120])
        for bad in ({60: modes[60]}, {**modes, 90: modes[60]},
                    {60: modes[120], 120: modes[60]}):
            with self.assertRaises(ValueError):
                r.verify(bad, pins)
        for hz in (60, 120):
            for key in (r.KEY, r.KEY+"-state"):
                reduced = modes[hz].copy()
                del reduced[key]
                with self.assertRaises(ValueError):
                    r.verify({**modes, hz: reduced}, pins)
            for key, replacement in ((r.KEY, modes[hz][r.KEY][:-1] + b"x"),
                                     (r.KEY+"-state", b"dsi_hs_mode\0")):
                altered = {**modes, hz: {**modes[hz], key: replacement}}
                with self.assertRaises(ValueError):
                    r.verify(altered, pins)
            wrong = synthetic(31, 12)
            altered = {**modes, hz: {**modes[hz], r.KEY: wrong}}
            with self.assertRaises(ValueError):
                r.verify(altered, {**pins, hz: sha256(wrong).hexdigest()})

    def test_caps(self):
        base = {"qcom,mdss-dsi-panel-mode-switch": b""}
        r.capabilities(base)
        with self.assertRaises(ValueError):
            r.capabilities({})
        for key in ("qcom,dynamic-mode-switch-enabled", "qcom,mdss-dsi-pan-enable-dynamic-fps",
                    "qcom,dsi-dyn-clk-enable", "qcom,mdss-dsi-qsync-min-refresh-rate",
                    "mi,mdss-dsi-panel-bl-dfps-enabled"):
            with self.assertRaises(ValueError):
                r.capabilities({**base, key: b""})


class Mutation(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"refresh.py"
            original = Path(r.__file__).read_bytes()
            path.write_bytes(original)

            def trial():
                result = unittest.TestResult()
                with patch(__name__ + ".r", SimpleNamespace(**run_path(str(path)))):
                    unittest.defaultTestLoader.loadTestsFromTestCase(Cases).run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [test._testMethodName for test, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("equal or vrr", "vrr", "flag"),
                ("equal or vrr", "equal", "flag"),
                ("vrr or poms", "vrr", "flag"),
                ("poms or dynamic", "poms", "flag"),
                ("not changed or splash", "not changed", "flag"),
                ("type(x) is bool", "isinstance(x, int)", "flag"),
                ("<= 1024", "<= 1025", "lengths"),
                ("pos < len(data)", "pos + 6 < len(data)", "lengths"),
                ("0 < size", "0 <= size", "lengths"),
                ('props.get(KEY+"-state")', 'props.get(KEY+"-state", b"dsi_lp_mode\\0")', "modes"),
                ("== pins[hz]", "in pins.values()", "modes"),
                ("== [3, 2, 2, 3]", "!= []", "modes"),
                ('"qcom,dsi-dyn-clk-enable",', "", "caps"),
            ]:
                with mutant(path, old, new):
                    self.assertIn("test_"+name, trial(), old)
            self.assertEqual(original, path.read_bytes())
            self.assertEqual(trial(), [])
