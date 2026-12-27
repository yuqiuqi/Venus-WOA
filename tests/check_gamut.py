import unittest
from struct import pack

from tools import gamut


def fixture():
    parent = gamut.PANEL.rpartition("/")[0] + "/qcom,mdss_dsi_"
    names = ["sim_cmd", "sim_video", "prim_sim_video", "sec_sim_video"]
    paths = [gamut.PANEL] + [parent + name for name in names + list(map(str, range(19)))]
    data = bytes.fromhex("000038a4 00003c8c 00007d00 00004268 00003c8c 00007530 00001f40 00000bb8")
    return {k: dict(zip(gamut.KEYS, (b"", data, pack(">I", 4200000), pack(">I", 3230)))) for k in paths}


class Gamut(unittest.TestCase):
    def test_geometry(self):
        for w, expected in [((1, 1), True), ((0, 0), False), ((2, 2), False), ((2, 3), False)]:
            self.assertEqual(gamut.inside(pack(">8I", *w, 0, 0, 0, 4, 4, 0)), expected)

    def test_profile(self):
        tree = fixture()
        data, aliases = gamut.profile(tree, gamut.PANEL)
        self.assertTrue(gamut.inside(data))
        self.assertEqual(len(aliases), 24)
        for field in gamut.KEYS:
            bad = fixture()
            del bad[gamut.PANEL][field]
            with self.assertRaisesRegex(ValueError, "fields"):
                gamut.profile(bad, gamut.PANEL)
        sim = next(k for k in tree if k.endswith("_sim_cmd"))
        with self.assertRaisesRegex(ValueError, "linked panel"):
            gamut.profile(tree, sim)
        tree[gamut.PANEL + "_alt"] = tree.pop(sim)
        with self.assertRaisesRegex(ValueError, "inventory"):
            gamut.profile(tree, gamut.PANEL)
