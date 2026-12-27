"""Synthetic selector tests. Keep captured command lines out of the suite."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from platform_checks import selector as a
from tools.reverse_review import mutant


def chosen(raw):
    return {"/chosen": {"bootargs": raw}, a.MP: {}}


KEY = b"msm_drm.dsi_display0"
VALUE = b"qcom,mdss_dsi_k2_38_08_0a_mp_dsc_cmd:"
ITEM = KEY + b"=" + VALUE


class Cases(unittest.TestCase):
    def test_profile(self):
        for left in (b"", b" ", b"other=abc   "):
            for right in (b"", b" ", b"  other=xyz"):
                self.assertEqual(a.observe(chosen(left+ITEM+right+b"\0")), "MP_REFERENCE")
        for token in (b"another=1", b"prefix."+ITEM, KEY+b"1=other", b"other="+ITEM):
            self.assertEqual(a.observe(chosen(token+b"\0")), "ABSENT")

    def test_invalid(self):
        for raw in (b"", b"\0", ITEM, ITEM+b"x", ITEM+b"\0\0", ITEM+b"\0extra\0", b"x"*4096+b"\0",
                    b"\t"+ITEM+b"\0", ITEM+b" \xff\0", b'"'+ITEM+b'"\0', b"\\ "+ITEM+b"\0",
                    ITEM+b" --\0", b"-- "+ITEM+b"\0", KEY+b"\0", KEY+b"=\0",
                    ITEM+b" "+ITEM+b"\0", ITEM+b" "+KEY.replace(b"_", b"-")+b"=x\0",
                    ITEM.replace(b"_", b"-", 1)+b"\0", ITEM[:-1]+b"\0",
                    ITEM+b"extra\0", ITEM.replace(b"_mp_", b"_")+b"\0"):
            with self.assertRaises(ValueError):
                a.observe(chosen(raw))
        self.assertEqual(a.observe(chosen(b"a"*4095+b"\0")), "ABSENT")

    def test_nodes(self):
        duplicate = "/elsewhere/"+VALUE[:-1].decode()+"@0"
        with self.assertRaises(ValueError):
            a.observe({**chosen(b"x=1\0"), duplicate: {}})
        for path in ("/chosen@0", "/elsewhere/"+VALUE[:-1].decode()+"@0"):
            with self.assertRaises(ValueError):
                a.observe({**chosen(ITEM+b"\0"), path: {}})
        with self.assertRaises(ValueError):
            a.observe({"/chosen": {"bootargs": ITEM+b"\0"}})
        with self.assertRaises(ValueError):
            a.observe({"/chosen": {}})

    def test_tree(self):
        def cell(n):
            return n.to_bytes(4, "big")

        dsi, dsc = "qcom,mdss-dsi-", "qcom,mdss-dsc-"
        base = {dsi+f"lane-{i}-state": b"" for i in range(4)}
        base.update({dsi+"lane-map": b"lane_map_0123\0", dsi+"bpp": cell(30)})
        tree = {a.MP: base}
        for i, (hz, mdp) in enumerate(((120, 6800), (60, 14000), (90, 9500))):
            path = a.MP+a.TIMES+f"/timing@{i}"
            tree[path] = {
                dsi+"panel-width": cell(1440), dsi+"panel-height": cell(3200),
                dsi+"panel-clockrate": cell(1360000000), dsi+"panel-framerate": cell(hz),
                dsi+"cmd-mode": b"", "qcom,compression-mode": b"dsc\0",
                dsc+"bit-per-component": cell(10), dsc+"bit-per-pixel": cell(8),
                dsc+"slice-width": cell(720), dsc+"slice-height": cell(50),
                dsc+"slice-per-pkt": cell(2), "qcom,mdss-mdp-transfer-time-us": cell(mdp)}
        self.assertEqual(a.timings(tree)[90], dict(minimum_hz=837504000, dsi_us=6842, mdp_us=9500))
        for node, key, value in [(a.MP, dsi+"lane-4-state", b""),
                                 (a.MP, "qcom,panel-cphy-mode", b""),
                                 (path, dsc+"bit-per-component", cell(8)),
                                 (path, dsi+"panel-framerate", cell(120)),
                                 (path, "qcom,mdss-mdp-transfer-time-us", cell(6842))]:
            with self.assertRaises(ValueError):
                a.timings({**tree, node: {**tree[node], key: value}})

    def test_budget(self):
        for hz, mdp, minimum in [(60, 14000, 558336000), (90, 9500, 837504000),
                                 (120, 6800, 1116672000)]:
            self.assertEqual(a.budget(hz, mdp), (minimum, 6842, mdp))
            with self.assertRaises(ValueError):
                a.budget(hz, mdp+1)
        with self.assertRaises(ValueError):
            a.budget(30, 0)


class Mutation(unittest.TestCase):
    def test_guards(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"selector.py"
            original = Path(a.__file__).read_bytes()
            target.write_bytes(original)

            def trial():
                result = unittest.TestResult()
                with patch(__name__+".a", SimpleNamespace(**run_path(str(target)))):
                    unittest.defaultTestLoader.loadTestsFromTestCase(Cases).run(result)
                self.assertEqual(result.testsRun, 5)
                self.assertFalse(result.errors or result.skipped)
                return [test._testMethodName for test, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("<= 4096", "<= 4097", "invalid"),
                (r'raw.endswith(b"\0")', "True", "invalid"),
                ('b"--" not in tokens', "True", "invalid"),
                ('key.replace(b"-", b"_")', "key", "invalid"),
                ("not present and", "True and", "invalid"),
                ("value == expected", "value.startswith(expected)", "invalid"),
                ('== ["/chosen"]', '!= []', "nodes"),
                ("== [MP]", "!= []", "nodes"),
                ('"qcom,panel-cphy-mode" not in props', "True", "tree"),
                ("== panel.word(10)", "!= b''", "tree"),
                ("mdp == MDP[hz]", "mdp > 0", "budget"),
                ("dsi, mdp", "dsi, dsi", "budget"),
            ]:
                with mutant(target, old, new):
                    self.assertIn("test_"+name, trial(), old)
            self.assertEqual(original, target.read_bytes())
            self.assertEqual(trial(), [])
