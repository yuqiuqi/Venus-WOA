"""Synthetic display pin groups. Never request a line."""
from pathlib import Path
import random
from runpy import run_path
from struct import pack
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from platform_checks import signals as a
from platform_checks import variants, selection
from tools.reverse_review import mutant

TLMM = "/soc/pinctrl@f000000"
HOST = selection.HOST
GOODIX = "/soc/fingerprint_goodix"
RESET = "qcom,platform-reset-gpio"
TE = "qcom,platform-te-gpio"
ESD = "mi,esd-err-irq-gpio"


def fixture(seed=0):
    rng = random.Random(seed)
    gpio, *ids = rng.sample(range(1, 2**32-1), 5)
    reset = pack(">III", gpio, 24, 0)
    te = pack(">III", gpio, 82, 0)
    tree = {
        TLMM: {"phandle": pack(">I", gpio), "compatible": b"qcom,lahaina-pinctrl\0",
               "gpio-controller": b"", "#gpio-cells": pack(">I", 2)},
        GOODIX: {"compatible": b"goodix,fingerprint\0", "status": b"ok\0",
                 "goodix,gpio-irq": pack(">III", gpio, 38, 0)},
        HOST: {TE: te, "qcom,panel-te-source": bytes(4),
               "pinctrl-names": b"panel_active\0panel_suspend\0"},
        selection.SIM: {RESET: reset},
    }
    for path in variants.PATHS:
        tree[path] = {RESET: reset, TE: te, ESD: pack(">III", gpio, 75, 8193)}
    for state, name in enumerate(["active", "suspend"]):
        tree[HOST][f"pinctrl-{state}"] = pack(">II", *ids[2*state:2*state+2])
        for index, (prefix, function, pins) in enumerate([
            ("pmx_sde/sde_dsi_", b"gpio\0", b"gpio24\0gpio74\0gpio75\0"),
            ("pmx_sde_te/sde_te_", b"mdp_vsync\0", b"gpio82\0")
        ]):
            path = TLMM+"/"+prefix+name
            tree[path] = {"phandle": pack(">I", ids[2*state+index])}
            tree[path+"/mux"] = {"function": function, "pins": pins}
            tree[path+"/config"] = {"pins": pins}
    items = list(tree.items())
    rng.shuffle(items)
    return dict(items)


class Cases(unittest.TestCase):
    def test_order(self):
        for seed in range(64):
            self.assertEqual(a.check_tree(fixture(seed)), (24, 82, 75, 38))

    def test_specifiers(self):
        t = fixture()
        for path, key in ([(p, k) for p in variants.PATHS for k in (RESET, TE, ESD)] +
                          [(selection.SIM, RESET), (HOST, TE), (GOODIX, "goodix,gpio-irq")]):
            blob = t[path][key]
            for wrong in [blob[:-4], blob+bytes(4), t[HOST]["pinctrl-0"][:4]+blob[4:],
                          blob[:4]+pack(">I", 31)+blob[8:], blob[:-1]+bytes([blob[-1]^1])]:
                with self.assertRaises(ValueError):
                    a.check_tree({**t, path: {**t[path], key: wrong}})
        for path, key, value in [(TLMM, "#gpio-cells", pack(">I", 3)),
                                 (GOODIX, "status", b"disabled\0"), (HOST, "qcom,panel-te-source", pack(">I", 1))]:
            with self.assertRaises(ValueError):
                a.check_tree({**t, path: {**t[path], key: value}})

    def test_states(self):
        tree = fixture()
        for field, value in [("pinctrl-0", tree[HOST]["pinctrl-1"]), ("pinctrl-2", b""),
                             ("pinctrl-names", b"panel_suspend\0panel_active\0")]:
            with self.assertRaises(ValueError):
                a.check_tree({**tree, HOST: {**tree[HOST], field: value}})
        for path, props in tree.items():
            for field in ("pins", "function"):
                if field in props:
                    for value in [b"gpio38\0", props[field][:-1]]:
                        with self.assertRaises(ValueError):
                            a.check_tree({**tree, path: {**props, field: value}})
        path = TLMM+"/pmx_sde/sde_dsi_active"
        with self.assertRaises(ValueError):
            a.check_tree({**tree, path+"/extra": {}})


class Mutation(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"signals.py"
            original = Path(a.__file__).read_bytes()
            target.write_bytes(original)

            def trial():
                result = unittest.TestResult()
                with patch(__name__+".a", SimpleNamespace(**run_path(str(target)))):
                    unittest.defaultTestLoader.loadTestsFromTestCase(Cases).run(result)
                self.assertEqual(result.testsRun, 3)
                self.assertFalse(result.errors or result.skipped)
                return [case._testMethodName for case, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("refs.get(handle) == TLMM", "handle in refs", "specifiers"),
                ("pin == line", "pin >= 0", "specifiers"),
                ("flags == raw", "flags >= 0", "specifiers"),
                ("for path in variants.PATHS:", "for path in variants.PATHS[:1]:", "specifiers"),
                ("== (2,)", "!= ()", "specifiers"),
                ("== paths", "!= []", "states"),
                ("== pins", "!= b''", "states"),
                ("== function", "!= b''", "states"),
                ("== expected_keys", ">= expected_keys", "states"),
                ('== {"mux", "config"}', '>= {"mux", "config"}', "states"),
            ]:
                with mutant(target, old, new):
                    self.assertIn("test_"+name, trial(), old)
            self.assertEqual(original, target.read_bytes())
            self.assertEqual(trial(), [])
