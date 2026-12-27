"""Synthetic phandle graphs only. No temperatures or control settings."""
from itertools import permutations
from struct import pack
import unittest

from tools import cooling_graph as graph


def word(*values):
    return pack(f">{len(values)}I", *values)


A = "/soc/thermal-zones/a"
B = "/soc/thermal-zones/b"
MAP = A + "/cooling-maps/link"
TRIP = A + "/trips/one"


def fixture(ids):
    sensor, trip, target = ids
    zone = {"thermal-sensors": word(sensor, 68)}
    return {
        "/sensor": {"phandle": word(sensor), "#thermal-sensor-cells": word(1)},
        "/target": {"phandle": word(target), "#cooling-cells": word(2)},
        A: zone, B: zone.copy(), TRIP: {"phandle": word(trip)},
        MAP: {"trip": word(trip), "cooling-device": word(target, 0, 0)},
    }


class Cooling(unittest.TestCase):
    def test_identity(self):
        expected = [(MAP, "/sensor", (68,), TRIP, "/target")]
        for ids in permutations((1, 7, 0xfffffffe)):
            tree = fixture(ids)
            self.assertEqual(graph.edges(tree), expected)
            self.assertEqual(graph.aliases(tree, "/sensor", 68), [A, B])
            reverse = dict(reversed(list(tree.items())))
            self.assertEqual(graph.edges(reverse), expected)
            self.assertEqual(graph.aliases(reverse, "/sensor", 68), [B, A])
            self.assertEqual(graph.aliases(tree, "/sensor", 324), [])
            self.assertEqual(graph.aliases(tree, "/target", 68), [])

    def test_invalid(self):
        for path, key, bad in [
            (MAP, "trip", word(2, 3)), (MAP, "trip", word(1)),
            (MAP, "cooling-device", word(3, 0)), (MAP, "cooling-device", word(3, 0, 0, 0)),
            (MAP, "cooling-device", word(4, 0, 0)), (A, "thermal-sensors", word(1)),
            (A, "thermal-sensors", word(1, 68, 68)), (A, "thermal-sensors", word(5, 68)),
            ("/sensor", "#thermal-sensor-cells", word(0)), ("/target", "#cooling-cells", word(1)),
            ("/target", "status", b"disabled\0"), (TRIP, "status", b"disabled\0"),
            (MAP, "status", b"disabled\0"), ("/target", "phandle", word(1)),
        ]:
            tree = fixture((1, 2, 3))
            tree[path][key] = bad
            with self.assertRaises(ValueError):
                graph.edges(tree)

    def test_foreign(self):
        tree = fixture((1, 2, 3))
        tree[B + "/trips/one"] = tree.pop(TRIP)
        with self.assertRaisesRegex(ValueError, "local trip"):
            graph.edges(tree)
