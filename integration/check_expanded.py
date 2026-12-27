"""Build inventory drift, scope and fault tests."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from integration import requirements as r
from tools.reverse_review import mutant


class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r.snapshot()
        cls.full = r.expand(deepcopy(cls.base))

    def test_scope(self):
        self.assertEqual(len(self.base["objects"]), 68)
        self.assertEqual(len(self.full["objects"]), 71)
        for helper, expected in (("history", {"P01", "P06"}), ("dsi", {"V01", "V03"}),
                                 ("winusb", {"U01"})):
            self.assertEqual({k for k, row in self.full["rows"].items()
                              if helper in row["helpers"]}, expected)
        for key, row in self.full["rows"].items():
            baseline = self.base["rows"][key]
            for field in baseline.keys() - {"helpers", "order", "studies", "runtime_symbols"}:
                self.assertEqual(row[field], baseline[field])
            expected = list(r.RUNTIME) if key in ("P01", "P06") else baseline["runtime_symbols"]
            self.assertEqual(row["runtime_symbols"], expected)
        self.assertEqual(self.full["objects"]["history"]["needs"], [*r.RUNTIME, "venus_battery_sample"])
        for key in ("P01", "P06"):
            order = r.select(self.full, key)
            self.assertLess(order.index("battery"), order.index("history"))

    def test_projection(self):
        with patch.object(r, "snapshot", side_effect=lambda: deepcopy(self.base)), \
                patch.object(r, "compile_set") as compile_set:
            usb = r.report("U01", True, expanded=True)
            self.assertEqual(compile_set.call_args.args[3], r.EXPANDED_HEADER)
            self.assertIn(r.EXPANDED_HEADER, usb["files"])
            self.assertIn("docs/research/urs-models.md", usb["files"])
            self.assertNotIn("docs/research/dsi-route.md", usb["files"])
            self.assertIn("winusb", usb["build_order"])
            self.assertIn("__security_cookie", usb["rows"]["U01"]["runtime_symbols"])
            self.assertEqual(r.report("P04", True, expanded=True)["helper_check"], "NO_HELPERS")
            compile_set.assert_called_once()
            compile_set.side_effect = ValueError("compile failed")
            with self.assertRaisesRegex(ValueError, "compile failed"):
                r.report("V03", True, expanded=True)

    def test_pin(self):
        with patch.object(r, "EXPANDED_PIN", "0" * 64):
            with self.assertRaisesRegex(ValueError, "expanded drift"):
                r.expand(deepcopy(self.base))

    def test_unregistered(self):
        original = r.sources

        def extra(path):
            return original(path) | ({"new.c"} if path.name == "tools" else set())

        with patch.object(r, "sources", extra):
            with self.assertRaisesRegex(ValueError, "expanded drift"):
                r.expand(deepcopy(self.base))

    def test_inventory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "check.c"
            path.touch()
            self.assertEqual(r.sources(root), {"check.c"})
            link = root / "alias"
            link.symlink_to(root)
            with self.assertRaisesRegex(ValueError, "symlink"):
                r.sources(root)

    def test_mutants(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "requirements.py"
            original = Path(r.__file__).read_bytes()
            target.write_bytes(original)
            for old, new in [
                ('[*RUNTIME, "venus_battery_sample"],', '["venus_battery_sample"],'),
                ('[*RUNTIME, "venus_battery_sample"],', '[*RUNTIME],'),
                ('"V01 V03", "venus_dsi_ranges"', '"V01", "venus_dsi_ranges"'),
                ('"urs-models": "U01 U02 U03"', '"urs-models": "U01"'),
                ('"winusb", "U01",', '"winusb", "U02",'),
            ]:
                with mutant(target, old, new):
                    with self.assertRaisesRegex(ValueError, "expanded drift"):
                        run_path(str(target))["expand"](deepcopy(self.base))
            self.assertEqual(original, target.read_bytes())
            self.assertEqual(run_path(str(target))["expand"](deepcopy(self.base)), self.full)
