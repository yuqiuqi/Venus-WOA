"""Synthetic host-side identifier and inventory checks."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant

from platform_checks.sensor import audit as a


class Sensor(unittest.TestCase):
    def test_ids(self):
        short, long = a.identifiers("QCOM1A93", "QCOM1A67", "MTP08350")
        self.assertEqual(short, r"acpi\qcom1a67")
        self.assertEqual(long, r"acpi\ven_qcom&dev_1a93&subsys_mtp08350")
        for field in range(3):
            for value in ("", "QCOM1A9Z", "QCOM1A93\n", "QCOM1A930", "qcom1a93", "QCOM1A9０"):
                parts = ["QCOM1A93", "QCOM1A67", "MTP08350"]
                parts[field] = value
                with self.assertRaises(ValueError):
                    a.identifiers(*parts)

    def test_models(self):
        text = ["%x% = one, alpha", "%x% = two, beta"]
        self.assertEqual(a.models(text), {"alpha": "one", "beta": "two"})
        for row in ("bad", "x=one, beta", "x=one, beta, gamma", "x=, gamma", "x=one,"):
            with self.assertRaises(ValueError):
                a.models(text + [row])

    def test_inventory(self):
        data = {"model.nt": ["copyfiles=copy"], "destinationdirs": ["copy=13"],
                "sourcedisksfiles": ["a.dll=1,", "b.json=1"], "copy": ["b.json", "a.dll"]}
        self.assertEqual(a.inventory(data, "model.nt", ["copy"]), {"a.dll", "b.json"})
        for key, value in [("sourcedisksfiles", ["a.dll=1"]),
                           ("sourcedisksfiles", ["a.dll=1", "b.json=1", "a.dll=1"]), ("copy", ["a.dll", "a.dll"]),
                           ("copy", ["a.dll", "b.json", "b.json"]),
                           ("destinationdirs", ["copy=12"]), ("model.nt", ["copyfiles=other"])]:
            with self.assertRaises(ValueError):
                a.inventory({**data, key: value}, "model.nt", ["copy"])

    def test_build(self):
        for arch in ("arm64", "x64", "arm64ec"):
            for build, pair in [(15063, (False, False)), (16299, (False, True)),
                                (17134, (True, True)), (26100, (True, True))]:
                self.assertEqual(a.filters(arch, build), pair if arch == "arm64" else (False, False))
        for bad in (True, 26100.0, 99999):
            with self.assertRaises(ValueError):
                a.filters("arm64", bad)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "audit.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Sensor)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("primary[:4]", "primary[:3]", "test_ids"),
                ("compatible.lower()", "primary.lower()", "test_ids"),
                ("[0-9A-F]", "[0-9A-Z]", "test_ids"),
                ("build >= 17134", "build > 17134", "test_build"),
                ("build >= 16299", "build > 16299", "test_build"),
                ("type(build) is int", "True", "test_build"),
                ("identity not in found", "True", "test_models"),
                ('== ["13"]', '!= []', "test_inventory"),
                ("sorted(copied) == sorted(sources)", "True", "test_inventory"),
            ]:
                with mutant(target, old, new):
                    self.assertEqual(trial(), [name])
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
