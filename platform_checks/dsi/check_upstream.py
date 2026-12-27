"""Interval partitions, synthetic fragments and isolated mutants."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from platform_checks.dsi import upstream as a
from tools.reverse_review import mutant


class Cases(unittest.TestCase):
    def test_partition(self):
        for width in range(1, 9):
            for mask in range(1 << width):
                chunks = [(10+i, 1) for i in reversed(range(width)) if mask & 1 << i]
                missing = set(range(10, 10+width)) - {start for start, _ in chunks}
                gaps = a.gaps((10, width), chunks)
                self.assertEqual({n for start, size in gaps for n in range(start, start+size)}, missing)
                self.assertEqual(sum(n for _, n in gaps), len(missing))
        self.assertEqual(a.gaps((0xfffffff0, 16), [(0xffffffff, 1)]), [(0xfffffff0, 15)])

    def test_bad_ranges(self):
        for region in [(9, 1), (20, 1), (15, 6), (15, 0), (16, -1)]:
            with self.assertRaises(ValueError):
                a.gaps((10, 10), [region])
        for outer in [(-1, 10), (0, 0), (0xffffffff, 2)]:
            with self.assertRaises(ValueError):
                a.gaps(outer, [])
        for ranges in [[(12, 2)]*2, [(10, 7), (13, 1)], [(12, 3), (14, 6)]]:
            with self.assertRaises(ValueError):
                a.gaps((10, 10), ranges)

    def test_join(self):
        parts = [(0xae94400, 512), (0xae94600, 640), (0xae94900, 636)]
        self.assertEqual(a.join(parts), [(0xae94880, 128), (0xae94b7c, 132)])
        for i in range(3):
            for bit in range(32):
                for j in range(2):
                    bad = parts.copy()
                    item = list(bad[i])
                    item[j] ^= 1 << bit
                    bad[i] = tuple(item)
                    with self.assertRaises(ValueError):
                        a.join(bad)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "upstream.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 3)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("pos >= 0", "True", "test_bad_ranges"),
                ("size > 0", "True", "test_bad_ranges"),
                ("end <= 2**32", "True", "test_bad_ranges"),
                ("start >= pos", "True", "test_bad_ranges"),
                ("length > 0", "True", "test_bad_ranges"),
                ("start+length <= end", "True", "test_bad_ranges"),
                ("start-pos", "start-pos+1", "test_partition"),
                ("end-pos", "end-pos-1", "test_partition"),
                ("parts == [", "parts != [] or parts == [", "test_join"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
