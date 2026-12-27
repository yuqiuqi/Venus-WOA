"""Synthetic GPU model and revision boundary checks."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant
from platform_checks.gpu_models import audit as a


class Graphics(unittest.TestCase):
    def test_ranges(self):
        raw, masked = a.images()
        self.assertEqual(raw, set(range(256)) | set(range(6144, 6400)))
        self.assertEqual(masked, set(range(16)) | set(range(6144, 6160)))

    def test_generic(self):
        model = ["%device%=main, " + a.KEY]
        self.assertEqual(a.index(model), ("main", {}))
        for suffix in ("", "&rev_0", "&rev_18000", "&rev_zzzz", "&subsys_mtp08350"):
            with self.assertRaises(ValueError):
                a.index(model + [model[0] + suffix])
        with self.assertRaises(ValueError):
            a.index([model[0]+"&rev_1800"])

    def test_revision(self):
        rows = ["%device%=base, " + a.KEY, "%x%=alternate, "+a.KEY+"&rev_180f",
                "%y%=base, "+a.KEY+"&rev_00ff", "%z%=extra, "+a.KEY+"&rev_1810",
                "%w%=outside, "+a.KEY+"&rev_0d13"]
        generic, revisions = a.index(rows)
        self.assertEqual(generic, "base")
        self.assertEqual(revisions, {6159:"alternate", 255:"base", 6160:"extra", 3347:"outside"})
        self.assertEqual(a.partition(revisions), ([6159], [255, 6160], [3347]))

    def test_ids(self):
        self.assertEqual(a.KEY, r"acpi\ven_qcom&dev_1a36")
        self.assertEqual(a.SUB, r"acpi\ven_qcom&dev_1a36&subsys_mtp08350")



class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "audit.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Graphics)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 4)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("tier in range(16)", "tier in range(15)", "test_ranges"),
                ("nibble << 28", "nibble << 24", "test_ranges"),
                ("0xfffff, family", "0xffffffff, family", "test_ranges"),
                ("(0, 105)", "(0, 106)", "test_ranges"),
                ("[0-9a-f]{4}", "[0-9a-f]{1,5}", "test_generic"),
                ("keys & masked", "keys & raw", "test_revision"),
                ("keys - raw", "keys - masked", "test_revision"),
                ("(keys & raw) - masked", "keys & raw", "test_revision"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial())
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
