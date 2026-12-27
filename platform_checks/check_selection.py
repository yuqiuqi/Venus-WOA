"""Independent synthetic phandles, timing fixtures and disposable mutations."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import random
import unittest

from platform_checks import selection as a
from tools.reverse_review import mutant

HOST = "/soc/qcom,dsi-display-primary"
TOUCH = "/soc/spi@a8c000/fts@0"
MDP = "/soc/qcom,mdss_mdp@ae00000"
K2 = MDP + "/qcom,mdss_dsi_k2_38_08_0a_dsc_cmd"
SIM = MDP + "/qcom,mdss_dsi_prim_sim_video"
TIME = "/qcom,mdss-dsi-display-timings/timing@"
DEFAULT = "qcom,dsi-default-panel"


def cell(value):
    return value.to_bytes(4, "big")


def fixture(ids=(41, 6, 68)):
    parent, k2, sim = map(cell, ids)
    tree = {
        HOST: {"label": b"primary\0", "compatible": b"qcom,dsi-display\0",
               "qcom,mdp": parent, DEFAULT: sim},
        TOUCH: {"panel": k2},
        MDP: {"phandle": parent},
        K2: {"phandle": k2, "qcom,mdss-dsi-panel-type": b"dsi_cmd_mode\0"},
        SIM: {"phandle": sim, "qcom,mdss-dsi-panel-type": b"dsi_video_mode\0"},
    }
    for path, w, h, hz in [(K2+TIME+"0", 1440, 3200, 120),
                           (K2+TIME+"1", 1440, 3200, 60),
                           (SIM+TIME+"0", 1080, 1920, 60)]:
        tree[path] = {"qcom,mdss-dsi-panel-width": cell(w),
                      "qcom,mdss-dsi-panel-height": cell(h),
                      "qcom,mdss-dsi-panel-framerate": cell(hz)}
    return tree


class Cases(unittest.TestCase):
    def test_relabel(self):
        rng = random.Random(8350)
        for _ in range(128):
            items = list(fixture(rng.sample(range(1, 2**32-1), 3)).items())
            rng.shuffle(items)
            result = a.compare(dict(items))
            self.assertEqual(result["default"], [SIM, "dsi_video_mode", [[1080, 1920, 60]]])
            self.assertEqual(result["touch"], [K2, "dsi_cmd_mode", [[1440, 3200, 120], [1440, 3200, 60]]])
            self.assertEqual(result["installed"], "UNKNOWN")

    def test_identity(self):
        for node, key, wrong in [
            (HOST, "label", b"secondary\0"), (HOST, "compatible", b"dsi\0"),
            (HOST, "qcom,mdp", cell(68)), (HOST, DEFAULT, cell(6)),
            (TOUCH, "panel", cell(68)), (SIM, "phandle", cell(6)),
            (SIM, "linux,phandle", cell(67)), (SIM, "status", b"disabled\0"),
            (K2, "qcom,mdss-dsi-panel-type", b"dsi_video_mode\0"),
            (SIM, "qcom,mdss-dsi-panel-type", b"dsi_cmd_mode\0"),
        ]:
            tree = fixture()
            tree[node][key] = wrong
            with self.assertRaises(ValueError):
                a.compare(tree)
        for node, key, original in [(HOST, DEFAULT, SIM), (TOUCH, "panel", K2)]:
            tree = fixture()
            decoy = MDP + "/other"
            tree[decoy] = {**tree[original], "phandle": cell(111)}
            tree[node][key] = cell(111)
            for path, props in fixture().items():
                if path.startswith(original + TIME):
                    tree[decoy + path[len(original):]] = props
            with self.assertRaises(ValueError):
                a.compare(tree)
        for word in (b"", cell(68)[:3], cell(68)*2, cell(0), cell(99), cell(0xffffffff)):
            tree = fixture()
            tree[HOST][DEFAULT] = word
            with self.assertRaises(ValueError):
                a.compare(tree)

    def test_timings(self):
        for path, props in fixture().items():
            if TIME not in path:
                continue
            for key, data in props.items():
                for bit in range(32):
                    tree = fixture()
                    tree[path][key] = cell(int.from_bytes(data, "big") ^ (1 << bit))
                    with self.assertRaises(ValueError):
                        a.compare(tree)
            tree = fixture()
            del tree[path]
            with self.assertRaises(ValueError):
                a.compare(tree)
            tree = fixture()
            tree[path+"a"] = props
            with self.assertRaises(ValueError):
                a.compare(tree)

    def test_alias(self):
        for path in (SIM, K2):
            tree = fixture()
            tree["/other/" + path.split("/")[-1] + "@1"] = {}
            with self.assertRaises(ValueError):
                a.compare(tree)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "selection.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ('host["label"] == b"primary\\0"', "True", "test_identity"),
                ('host["compatible"] == b"qcom,dsi-display\\0"', "True", "test_identity"),
                ('host["qcom,mdp"]) == MDP', 'host["qcom,mdp"]) in tree', "test_identity"),
                ('default == SIM', 'default in tree', "test_identity"),
                ('linked == panel.PANEL', 'linked in tree', "test_identity"),
                ('matches == [path]', 'path in matches', "test_alias"),
                ('"status" not in props', 'True', "test_identity"),
                ('== mode,', '!= "",', "test_identity"),
                ('names == set(expected)', 'names <= set(expected)', "test_timings"),
                ('tuple(row) == expected[name]', 'True', "test_timings"),
                ('installed="UNKNOWN"', 'installed="K2"', "test_relabel"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
