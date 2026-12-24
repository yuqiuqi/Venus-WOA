"""Synthetic touch evidence only."""
import unittest

from tools import touch
from test_ufs import words


class Touch(unittest.TestCase):
    def test_provider(self):
        self.assertEqual(touch.target({1: "/provider"}, words(1)), "/provider")
        for raw in (b"", words(2), words(1, 1), b"xyz"):
            with self.assertRaises(ValueError):
                touch.target({1: "/provider"}, raw)

    def test_panel(self):
        root = "/panel"
        key = root + "/qcom,mdss-dsi-display-timings/timing@"
        tree = {key + str(i): {"qcom,mdss-dsi-panel-width": words(1),
                              "qcom,mdss-dsi-panel-height": words(2),
                              "qcom,mdss-dsi-panel-framerate": words(hz)}
                for i, hz in enumerate([120, 60])}
        self.assertEqual(touch.rates(tree, root, (1, 2)), [60, 120])
        with self.assertRaises(ValueError):
            touch.rates(tree, "/other", (1, 2))
        with self.assertRaises(ValueError):
            touch.rates(tree, root, (2, 1))
        tree[key + "1"] = tree[key + "0"]
        with self.assertRaises(ValueError):
            touch.rates(tree, root, (1, 2))

    def test_hid_alone(self):
        with self.assertRaises(ValueError):
            touch.asl('Device (TSC5) { Name (_HID, "FTCH5452") }')
