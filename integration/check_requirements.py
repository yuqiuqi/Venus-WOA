"""Dependency ordering, failure propagation and scope checks."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from integration import requirements as a
from tools.reverse_review import mutant


class Graph(unittest.TestCase):
    def setUp(self):
        self.items = {
            "a": dict(symbols=["a"], needs=["b", "c"]),
            "b": dict(symbols=["b"], needs=["c"]),
            "c": dict(symbols=["c"], needs=["__security_cookie"]),
            "extra": dict(symbols=["d"], needs=[]),
        }

    def test_order(self):
        self.assertEqual(a.resolve(self.items, ["a", "b"]), (["c", "b", "a"], ["__security_cookie"]))
        self.assertEqual(a.resolve(self.items, []), ([], []))
        self.assertEqual(a.resolve(self.items, ["extra"]), (["extra"], []))

    def test_failure(self):
        for key, field, values in (("c", "needs", ["a"]), ("a", "needs", ["a"]),
                                   ("a", "needs", ["absent"]), ("extra", "symbols", ["b"]),
                                   ("extra", "symbols", ["__security_cookie"])):
            items = deepcopy(self.items)
            items[key][field] = values
            with self.assertRaises(ValueError):
                a.resolve(items, ["a"])
        with self.assertRaises(ValueError):
            a.resolve(self.items, ["unlisted"])

    def test_missing_dependency(self):
        del self.items["c"]
        with self.assertRaises(ValueError):
            a.resolve(self.items, ["a"])

    def test_symbols(self):
        a.match(self.items["a"], ["a"], ["b", "c"])
        for definitions, refs in (([], ["b", "c"]), (["a"], ["b"]),
                                  (["a", "extra"], ["b", "c"]), (["a"], ["b", "c", "d"])):
            with self.assertRaises(ValueError):
                a.match(self.items["a"], definitions, refs)


class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = a.snapshot()

    def test_all(self):
        data = self.data
        self.assertEqual((len(data["rows"]), len(data["objects"])), (68, 68))
        rows = data["rows"]
        self.assertEqual([k for k, row in rows.items() if row["optional"]], ["P04"])
        self.assertEqual({k for k, row in rows.items() if row["runtime_symbols"]},
                         {"U01", "U02", "U03", "S07"})
        self.assertEqual(rows["C07"]["order"], ["codec", "capture"])
        self.assertEqual(rows["C07"]["helpers"], ["capture"])
        self.assertIn("polarity", rows["A11"]["order"])
        self.assertIn("gpio", rows["U04"]["order"])
        self.assertIn("sensor-models", rows["S06"]["studies"])
        self.assertEqual(rows["P03"]["order"], [])
        self.assertIn("camp", rows["C01"]["helpers"])
        self.assertIn("model", rows["P01"]["helpers"])
        self.assertIn("gpii", rows["V04"]["helpers"])

    def test_selection(self):
        self.assertEqual(a.select(self.data, "C07"), ["codec", "capture"])
        self.assertEqual(a.select(self.data, "P04"), [])
        self.assertEqual(set(a.select(self.data, None)), set(self.data["objects"]))
        for value in ("", "ALL", "c07", "../C07", "C08"):
            with self.assertRaises(ValueError):
                a.select(self.data, value)

    def test_views(self):
        with patch.object(a, "snapshot", side_effect=lambda: deepcopy(self.data)), \
                patch.object(a, "compile_set") as compile_set:
            empty = a.report("P04", True)
            self.assertEqual(empty["helper_check"], "NO_HELPERS")
            self.assertIn("P04 [optional]", a.summary(empty))
            self.assertEqual(empty["objects"], {})
            camera = a.report("C07")
            self.assertEqual(camera["helper_check"], "NOT_RUN")
            self.assertEqual(set(camera["objects"]), {"codec", "capture"})
            self.assertIn("dependency | contracts/codec/codec.c", a.summary(camera))
            self.assertNotIn("docs/research/gpii.md", camera["files"])
            usb = a.report("U03")
            self.assertIn("__security_check_cookie", a.summary(usb))
            compile_set.assert_not_called()
            compile_set.side_effect = ValueError("compile failed")
            with self.assertRaisesRegex(ValueError, "compile failed"):
                a.report("C07", True)

    def test_seal(self):
        for field, value in (("Physical", "PASS"), ("order", ["capture"]),
                             ("optional", True), ("Blocker", "")):
            changed = deepcopy(self.data)
            changed["rows"]["C07"][field] = value
            with self.assertRaises(ValueError):
                a.seal(changed)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "requirements.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Graph)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("name in done", "False", "test_order"),
                ("symbol not in owners", "True", "test_failure"),
                ("symbol not in RUNTIME", "True", "test_failure"),
                ("external.add(symbol)", "pass", "test_order"),
                ("order.append(name)", "order.insert(0, name)", "test_order"),
                ("defined == item", "defined != ['wrong'] and item", "test_symbols"),
                ("needed == item", "needed != ['wrong'] and item", "test_symbols"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
