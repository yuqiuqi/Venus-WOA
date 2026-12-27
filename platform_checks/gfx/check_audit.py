"""Artificial graphics maps. No live interfaces."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant
from platform_checks.gfx import audit as a


class Maps(unittest.TestCase):
    def test_pairs(self):
        self.assertEqual(a.join([7, 9, 4, 7, 1, 6],
                                [(7, 6, 1, 255, 1, 2, 3, 4), (7, 4, 9, 255, 0, 8, 4, 0)]),
                         {9: (8, 1024), 1: (258, 772)})

    def test_bounds(self):
        row = (7, 4, 9, 255, 0, 8, 4, 0)
        for field in (True, 256, -1):
            with self.assertRaises(ValueError):
                a.join([7, field, 4], [(7, 4, field)+row[3:]])
        with self.assertRaises(ValueError):
            a.join([7, 9, 4, 8, 2, 1], [row, (8, 1, 2, 255, 0, 1, 4, 0)])
        for bad in (row[:-1], row+(9,), row[:-1]+(256,), row[:-1]+(-1,), row[:-1]+(True,),
                    (8,)+row[1:], (7, 2)+row[2:], (7, 4, 8)+row[3:], row[:3]+(0,)+row[4:]):
            with self.assertRaises(ValueError):
                a.join([7, 9, 4], [bad])

    def test_inventory(self):
        r = (7, 4, 9, 255, 0, 8, 4, 0)
        for table, rows in [([], []), ([7, 9], [r]), ([7, 9, 4], []), ([7, 9, 4], [r, r]),
                            ([7, 9, 4], [r, r[:-1]+(1,)]), ([7, 9, 4]*2, [r]), ([7, 9, 4, 7, 8, 4], [r]),
                            ([7, 9, 4, 7, 8, 4], [r, (7, 4, 8)+r[3:]])]:
            with self.assertRaises(ValueError):
                a.join(table, rows)

    def test_projection(self):
        self.assertEqual(a.reverse_pairs({1: (0x1234, 1024)}), {1: (0x3412, 4)})
        dt = {"one": (7, 256), "two": (3, 256)}
        self.assertEqual(a.project({1:(7, 256), 0:(3, 256), 2:(1, 512)}, dt),
                         ({"one": 1, "two": 0}, [2]))
        for bad in [{1:(7, 0), 0:(3, 256)}, {1:(7, 256)}, {1:(7, 256), 0:(3, 256), 2:(7, 256)}]:
            with self.assertRaises(ValueError):
                a.project(bad, dt)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "audit.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Maps)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("hi * 256 + lo", "lo * 256 + hi", "test_pairs"),
                ("mh * 256 + ml", "ml * 256 + mh", "test_pairs"),
                ("type(x) is int and 0 <= x <= 255 for x in row", "True for x in row", "test_bounds"),
                ("entry == 255", "True", "test_bounds"),
                ("expected.get(bank) == (client, vm)", "True", "test_bounds"),
                ("client == table[0]", "True", "test_bounds"),
                ("bank not in expected", "True", "test_inventory"),
                ("bank not in result", "True", "test_inventory"),
                ("pair not in result.values()", "True", "test_inventory"),
                ("result.keys() == expected.keys()", "True", "test_inventory"),
                ("len(inverse) == len(banks)", "True", "test_projection"),
                ('"little"', '"big"', "test_projection"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
