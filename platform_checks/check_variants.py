"""Synthetic identity collisions, relabelled phandles and supply drift."""
from hashlib import sha256
from pathlib import Path
import random
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from platform_checks import variants as a
from tools.reverse_review import mutant


def word(n):
    return n.to_bytes(4, "big")


def fixture(seed=0):
    rng = random.Random(seed)
    refs = iter(map(word, rng.sample(range(1, 2**32-1), 5)))
    host = "/soc/qcom,dsi-display-primary"
    root = "/soc/dsi_panel_pwr_supply_k2"
    tree = {host: {}}
    for name, provider, label in [
        ("vddd", "/soc/display_panel_vddd", "display_panel_vddd"),
        ("vdd", "/soc/rsc@18200000/rpmh-regulator-ldoc13/regulator-pm8350c-l13", "pm8350c_l13"),
        ("vddio", "/soc/rsc@18200000/rpmh-regulator-ldoc12/regulator-pm8350c-l12", "pm8350c_l12"),
    ]:
        ref = next(refs)
        tree[provider] = {"phandle": ref, "regulator-name": label.encode()+b"\0"}
        tree[host][name+"-supply"] = ref
    for suffix, names in [("", ["vddio", "vdd"]), ("b", ["vddio", "vdd", "vddd"])]:
        tree[root+suffix] = {"phandle": next(refs)}
        for i, name in enumerate(names):
            tree[root+suffix+f"/qcom,panel-supply-entry@{i}"] = {"qcom,supply-name": name.encode()+b"\0"}
    pins = {}
    for path, suffix, rates in [(a.BASE, "", [120, 60]), (a.MP, "", [120, 60, 90]),
                                (a.B, "b", [120, 60, 90])]:
        tree[path] = {"mi,panel-id": bytes.fromhex("00004a3200380800"),
                      "qcom,mdss-dsi-panel-name": b"xiaomi 38 08 0a cmd mode dsc dsi panel\0",
                      "qcom,mdss-dsi-panel-type": b"dsi_cmd_mode\0",
                      "qcom,panel-supply-entries": tree[root+suffix]["phandle"]}
        tree[path+a.TIMES] = {}
        pins[path] = {}
        for i, rate in enumerate(rates):
            blob = bytes([int(path == a.BASE), rate])
            pins[path][rate] = sha256(blob).hexdigest()
            tree[path+a.TIMES+f"/timing@{i}"] = {
                **{"qcom,mdss-dsi-panel-"+k: word(v) for k, v in
                   zip(("width", "height", "framerate", "clockrate"), (1440, 3200, rate, 1360000000))},
                "qcom,mdss-dsi-timing-switch-command": blob,
                "qcom,mdss-dsi-timing-switch-command-state": b"dsi_lp_mode\0"}
    items = list(tree.items())
    rng.shuffle(items)
    return dict(items), pins


class Cases(unittest.TestCase):
    def test_order(self):
        for seed in range(64):
            tree, pins = fixture(seed)
            rows = a.compare(tree, pins)
            self.assertEqual(rows[a.BASE]["rates"], [60, 120])
            self.assertEqual(rows[a.MP]["rates"], [60, 90, 120])
            self.assertEqual(rows[a.B]["rates"], [60, 90, 120])
            self.assertEqual(rows[a.MP]["supplies"], ["vddio", "vdd"])
            self.assertEqual(rows[a.B]["supplies"], ["vddio", "vdd", "vddd"])

    def test_identity(self):
        tree, pins = fixture()
        for path in ("/unexpected", a.B+"@1"):
            with self.assertRaises(ValueError):
                a.compare({**tree, path: tree[a.B]}, pins)
        for key, value in [("mi,panel-id", word(0x380800)),
                           ("mi,panel-id", bytes.fromhex("00004a3200380801")), ("mi,panel-id", word(0)*2),
                           ("qcom,mdss-dsi-panel-name", b"other\0"), ("status", b"disabled\0")]:
            with self.assertRaises(ValueError):
                a.compare({**tree, a.MP: {**tree[a.MP], key: value}}, pins)

    def test_supply(self):
        tree, pins = fixture()
        supply = "qcom,panel-supply-entries"
        host = "/soc/qcom,dsi-display-primary"
        rail = "/soc/display_panel_vddd"
        for path, key, value in [(a.B, supply, tree[a.MP][supply]), (a.MP, supply, word(0)),
                                 (host, "vddd-supply", tree[host]["vdd-supply"]),
                                 (rail, "regulator-name", b"wrong\0"), (rail, "status", b"disabled\0"),
                                 ("/soc/dsi_panel_pwr_supply_k2b/qcom,panel-supply-entry@2",
                                  "qcom,supply-name", b"vdd\0")]:
            with self.assertRaises(ValueError):
                a.compare({**tree, path: {**tree[path], key: value}}, pins)
        for path in (rail, a.B, "/soc/dsi_panel_pwr_supply_k2b/qcom,panel-supply-entry@2"):
            with self.assertRaises(ValueError):
                a.compare({p: v for p, v in tree.items() if p != path}, pins)
        for path in (a.BASE+"/"+supply+"@0", "/soc/dsi_panel_pwr_supply_k2/extra"):
            with self.assertRaises(ValueError):
                a.compare({**tree, path: {}}, pins)

    def test_modes(self):
        tree, pins = fixture()
        prefix = a.MP+a.TIMES
        path = prefix+"/timing@2"
        for k, v in [("panel-framerate", word(60)), ("panel-width", word(1080)),
                     ("timing-switch-command-state", b"dsi_hs_mode\0"),
                     ("timing-switch-command", bytes([0, 60]))]:
            with self.assertRaises(ValueError):
                a.compare({**tree, path: {**tree[path], "qcom,mdss-dsi-"+k: v}}, pins)
        with self.assertRaises(ValueError):
            a.compare({**tree, prefix+"/timing@3": tree[path]}, pins)


class Mutation(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"variants.py"
            original = Path(a.__file__).read_bytes()
            path.write_bytes(original)

            def trial():
                result = unittest.TestResult()
                with patch(__name__ + ".a", SimpleNamespace(**run_path(str(path)))):
                    unittest.defaultTestLoader.loadTestsFromTestCase(Cases).run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ('v.get("mi,panel-id") == ID', 'v.get("mi,panel-id", b"")[:7] == ID[:7]', "identity"),
                ("matches == set(PATHS)", "matches >= set(PATHS)", "identity"),
                ("== LABEL", "!= b''", "identity"),
                ('"status" not in props', "True", "identity"),
                ("== expected_root", "!= ''", "supply"),
                ("== provider", "!= ''", "supply"),
                ("== label", "!= b''", "supply"),
                ("== rail", "!= b''", "supply"),
                ("not any(", "True or any(", "supply"),
                ("== expected_children", ">= expected_children", "modes"),
                ("== pins[rate]", "in pins.values()", "modes"),
            ]:
                with mutant(path, old, new):
                    self.assertIn("test_"+name, trial(), old)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(trial(), [])
