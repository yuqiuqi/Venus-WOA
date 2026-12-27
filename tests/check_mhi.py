from itertools import product
from struct import pack
import unittest

from tools import mhi


def sample():
    tree = {}
    for i, (msi, priority, kind) in enumerate([(1, 0, 1), (2, 1, None), (0, 2, 3)]):
        row = {"mhi,msi": pack(">I", msi), "mhi,priority": pack(">I", priority)}
        if kind is not None:
            row["mhi,data-type"] = pack(">I", kind)
        tree[mhi.EVENT + str(i)] = row
    return tree


class Plan(unittest.TestCase):
    def test_reference(self):
        rows = mhi.events(sample())
        self.assertEqual(rows, [(1, 0, 1), (2, 1, 0), (0, 2, 3)])
        self.assertEqual(mhi.plan(rows, 3), dict(generic_count=4, allocated=3,
                                              requests=[0, 1, 2], special=[2],
                                              count_agreement=False, count_rejected=False))
        self.assertEqual(mhi.partition([("MHI", 3, 0), ("CE", 10, 3),
                                        ("WAKE", 1, 13), ("DP", 18, 14)]), 3)

    def test_counts(self):
        for allocation in range(33):
            for rings in range(33):
                self.assertEqual(mhi.count_rejected(allocation, rings),
                                 allocation in range(rings))
        for args in [(-1, 3), (33, 3), (3, -1), (3, 33)]:
            with self.assertRaises(ValueError):
                mhi.count_rejected(*args)

    def test_vector_space(self):
        # A separate set oracle for the three-slot allocation and BHI reservation.
        for a, b, c, priority in product(range(4), range(4), range(4), range(4)):
            rows = [(a, 0, 1), (b, 1, 0), (c, priority, 3)]
            valid = {a, b} == {1, 2} and c in {0, 1, 2} and priority in {2, 3}
            if valid:
                try:
                    actual = mhi.plan(rows, 3)
                except ValueError as exc:
                    self.fail(f"Rejected valid profile {rows}: {exc}")
                self.assertEqual(actual["requests"], [0, a, b])
            else:
                with self.assertRaises(ValueError):
                    mhi.plan(rows, 3)

    def test_properties(self):
        for key, value in [("mhi,msi", b""), ("mhi,priority", bytes(8)),
                           ("mhi,offload", b""), ("status", b"disabled\0"),
                           ("mhi,data-type", pack(">I", 4))]:
            tree = sample()
            tree[mhi.EVENT + "0"][key] = value
            with self.assertRaises(ValueError):
                mhi.events(tree)
        tree = sample()
        del tree[mhi.EVENT + "1"]["mhi,msi"]
        with self.assertRaises(ValueError):
            mhi.events(tree)
        with self.assertRaises(ValueError):
            mhi.events(dict(reversed(list(sample().items()))))

    def test_partition(self):
        for name, count, base in [("DP", 18, 13), ("DP", 17, 14), ("DP", 19, 14),
                                  ("DP", 0, 14), ("CE", 18, 14)]:
            with self.assertRaises(ValueError):
                mhi.partition([("MHI", 3, 0), ("CE", 10, 3), ("WAKE", 1, 13),
                               (name, count, base)])
