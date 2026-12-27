"""Public synthetic witnesses for the pinned text checks."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant
from . import audit as a


class Evidence(unittest.TestCase):
    def test_order(self):
        entry = "INF board.inf"
        for depth in range(10):
            rows = ["APRIORI DXE {"] + ["FILE DRIVER = example {"] * depth
            rows += [entry] + ["}"] * (depth + 1)
            if depth:
                with self.assertRaises(ValueError):
                    a.apriori(rows, entry)
            else:
                a.apriori(rows, entry)
        for rows in ([], ["APRIORI DXE {", entry, "FILE X {", "}"], ["APRIORI PEI {", entry, "}"],
                     ["APRIORI DXE {", entry, entry, "}"],
                     ["APRIORI DXE {", entry], ["APRIORI DXE {", "}", entry, "}"],
                     ["APRIORI DXE {", "}", "APRIORI DXE {", entry, "}"]):
            with self.assertRaises(ValueError):
                a.apriori(rows, entry)

    def test_identity(self):
        rows = a.lines("[Defines]\nFILE_GUID = abc # ignored\nMODULE_TYPE = BASE\n[Other]")
        a.identity(rows, "ABC", "BASE")
        for altered in (rows + rows, rows[:2] + rows[1:], rows[:1] + rows[2:],
                        rows[:2] + ["MODULE_TYPE = DXE_DRIVER"], rows[:1] + ["[Other]"] + rows[1:]):
            with self.assertRaises(ValueError):
                a.identity(altered, "ABC", "BASE")
        with self.assertRaises(ValueError):
            a.identity(rows, "ABD", "BASE")

    def test_conflict(self):
        a.exclude(a.lines("# ResetSystemRuntimeDxe\nINF board.inf"))
        for term in ("RESETSYSTEMRUNTIMEDXE.inf", "4b28e4c7-ff36-4e10-93cf-a82159e777c5",
                     "3ae17db7-3cc5-4b89-9304-9549211057ef"):
            with self.assertRaises(ValueError):
                a.exclude(["FILE " + term])

    def test_volume(self):
        rows = ["[FD.SM8350_EFI]", "FV = FVMAIN_COMPACT", "[FV.FvMain]"]
        board = "!include $(PACKAGE_NAME)/Device/$(TARGET_DEVICE)/"
        includes = [board + "APRIORI.inc", board + "DXE.inc",
                    "!include $(PACKAGE_NAME)/Include/ACPI.inc",
                    "!include $(PACKAGE_NAME)/Include/FDT.inc",
                    "!include AndromedaPkg/Frontpage.fdf.inc"]
        end = ["[FV.FVMAIN_COMPACT]", "SECTION FV_IMAGE = FVMAIN",
               "!include AndromedaPkg/Andromeda.fdf.inc"]
        a.volume(rows + includes + end)
        for wrong in (includes[::-1], includes[1:], includes * 2, includes + ["!include X"]):
            with self.assertRaises(ValueError):
                a.volume(rows + wrong + end)
        with self.assertRaises(ValueError):
            a.volume(rows + end + includes)

    def test_calls(self):
        text = "\n".join("case EfiReset%s:\nReset%s ();" % (x, x)
                         for x in ("Warm", "Cold", "Shutdown"))
        a.dispatch(text)
        with self.assertRaises(ValueError):
            a.dispatch("/* " + text + " */")
        for wrong in ("ResetCold ();", "// ResetShutdown ();", "/* ResetShutdown (); */"):
            with self.assertRaises(ValueError):
                a.dispatch(text.replace("ResetShutdown ();", wrong))

    def test_seal(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.tsv"
            path.write_bytes(b"key\tblob\n")
            with self.assertRaises(ValueError):
                a.inputs(Path(tmp), path, "0" * 64)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "audit.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Evidence)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 6)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("depth == 1", "depth >= 1", "test_order"),
                ("hits == 1", "hits >= 1", "test_order"),
                ("depth == 0", "True", "test_order"),
                ("== guid.upper()", "!= 'XYZ'", "test_identity"),
                ("== module", "!= 'XYZ'", "test_identity"),
                ("token.lower() not in", "'absent' not in", "test_conflict"),
                ("== expected", "!= []", "test_volume"),
                ("strip_comments(text)", "text", "test_calls"),
                ("== seal", "!= ''", "test_seal"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
