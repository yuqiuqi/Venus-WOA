"""Synthetic routing cases only."""
import unittest

from tools import usb
from test_ufs import words


class Routing(unittest.TestCase):
    def test_translate(self):
        self.assertEqual(usb.pdc((2, 10, 3, 5, 50, 1), 4), 44)
        self.assertEqual(usb.pdc((2, 10, 3, 5, 50, 1), 5), 82)

    def test_bad_range(self):
        for ranges in ((), (0, 1), (1, 0, 1), (0, 3, 0), (0, 8, 3, 0, 10, 1),
                       (0, 988, 1), (0, 987, 2)):
            with self.subTest(ranges=ranges), self.assertRaises(ValueError):
                usb.pdc(ranges, 0)

    def test_mixed(self):
        routes = {1: {"#interrupt-cells": words(3)}, 2: {
            "#interrupt-cells": words(2), "interrupt-parent": words(1),
            "qcom,pdc-ranges": words(0, 40, 4)}}
        self.assertEqual(usb.extended(routes, 1, (2, 3, 1, 1, 0, 5, 4)), [(75, 1), (37, 4)])
        for bad in ((), (1,), (2, 3), (1, 0, 1, 4, 2), (3, 0), (2, 4, 1)):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                usb.extended(routes, 1, bad)
        routes[2]["interrupt-parent"] = words(2)
        with self.assertRaises(ValueError):
            usb.extended(routes, 1, (2, 3, 1))

    def test_missing_dependency(self):
        with self.assertRaises(ValueError):
            usb.asl("Device (UCSI) { Name (LKUP, Zero) }")
