"""Synthetic PDC translations and interval complements."""
from itertools import combinations, permutations
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant
from platform_checks.spmi import audit as a


class Route(unittest.TestCase):
    def test_edges(self):
        ranges = [(0, 9, 2), (3, 21, 1)]
        self.assertEqual([a.number(ranges, x) for x in (0, 1, 3)], [41, 42, 53])
        for pin in (2, 4):
            with self.assertRaises(ValueError):
                a.number(ranges, pin)
        with self.assertRaises(ValueError):
            a.number(ranges + [(1, 13, 1)], 1)

    def test_intervals(self):
        for n in range(1, 4):
            for subset in combinations(range(3, 9), n):
                for order in permutations(subset):
                    holes = a.gaps((3, 6), [(x, 1) for x in order])
                    points = [x for base, size in holes for x in range(base, base+size)]
                    self.assertEqual(points, sorted(set(range(3, 9))-set(subset)))
                    self.assertTrue(all(size > 0 for _, size in holes))
        self.assertEqual(a.gaps((4, 8), [(8, 4), (4, 4)]), [])
        self.assertEqual(a.gaps((2**32-2, 2), [(2**32-1, 1)]), [(2**32-2, 1)])

    def test_bad(self):
        for regs in ([], [(3, 0)], [(2, 2)], [(8, 2)], [(3, 4), (6, 3)],
                     [(4, 2), (4, 2)], [(6, -1)]):
            with self.assertRaises(ValueError):
                a.gaps((3, 6), regs)
        for span in ((-1, 3), (2**32-1, 2)):
            with self.assertRaises(ValueError):
                a.gaps(span, [(span[0], 1)])

    def test_source(self):
        from platform_checks.pdc.replay import RANGES
        self.assertEqual(a.number(RANGES, 1), 513)
        self.assertEqual(a.gaps((0xc400000, 0x2800000), a.WINDOWS),
                         [(0xc400000, 0xa000), (0xc430000, 0x10000),
                          (0xc441100, 0x1bef00), (0xe7a0000, 0x460000)])


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "audit.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Route)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("hits[0] + 32", "hits[0] + 31", "test_edges"),
                ("spi + pin - start", "spi + pin", "test_edges"),
                ("len(hits) == 1", "len(hits) >= 1", "test_edges"),
                ("pin < start + size", "pin <= start + size", "test_edges"),
                ("regions and 0", "True and 0", "test_bad"),
                ("end <= 2**32", "end <= 2**33", "test_bad"),
                ("cursor <= start", "True", "test_bad"),
                ("length > 0", "length >= 0", "test_bad"),
                ("start + length <= end", "start <= end", "test_bad"),
                ("start > cursor", "start >= cursor", "test_intervals"),
                ("cursor < end:", "cursor <= end:", "test_intervals"),
                ("end - cursor", "end - cursor + 1", "test_intervals"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
