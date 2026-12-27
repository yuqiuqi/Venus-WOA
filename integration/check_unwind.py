"""Synthetic LLVM listings and isolated guard mutations. No target execution."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from integration import unwind as a
from tools.reverse_review import mutant


TEXT = """helper.obj: file format coff-arm64
Disassembly of section .text:
0000000000000000 <outer>:
 0: ret
0000000000000004 <inner>:
 4: sub sp, sp, #16
 8: add sp, sp, #16
 c: ret
"""
INFO = """File: helper.obj
Format: COFF-ARM64
Arch: aarch64
AddressSize: 64bit
UnwindInformation [
  RuntimeFunction {
    Function: inner (0x4)
    FunctionLength: 12
  }
]
"""
EMPTY = INFO.split("  RuntimeFunction")[0] + "]\n"


class Listings(unittest.TestCase):
    def accept(self, call, *args):
        try:
            return call(*args)
        except ValueError as error:
            self.fail(str(error))

    def test_stack(self):
        self.assertEqual(self.accept(a.stack, TEXT), [("inner", 4, 12)])
        self.assertEqual(self.accept(a.stack, TEXT.replace("sp,", "x1,")), [])
        for bad in ("", "0: ret", "4: ret"):
            with self.assertRaises(ValueError):
                a.stack(TEXT.replace("8: add sp, sp, #16", bad))
        for key in ("coff-arm64", "<outer>:", "Disassembly", "0000000000000004", "c: ret"):
            with self.assertRaises(ValueError):
                a.stack(TEXT.replace(key, "bad"))

    def test_records(self):
        self.assertEqual(self.accept(a.records, INFO), [("inner", 4, 12)])
        self.assertEqual(self.accept(a.records, EMPTY), [])
        for key in ("COFF-ARM64", "aarch64", "FunctionLength", "Function:", "RuntimeFunction", "]"):
            with self.assertRaises(ValueError):
                a.records(INFO.replace(key, "unexpected"))
        with self.assertRaises(ValueError):
            a.records(INFO.replace("FunctionLength: 12", "FunctionLength: 12\n    FunctionLength: 12"))

    def test_compare(self):
        self.accept(a.compare, TEXT, INFO, True)
        self.accept(a.compare, TEXT, EMPTY, False)
        with self.assertRaises(ValueError):
            a.compare(TEXT, INFO, False)
        for changed in (EMPTY, INFO.replace("inner", "outer"), INFO.replace("0x4", "0x0"),
                        INFO.replace("12", "8"), INFO.replace("12", "16")):
            with self.assertRaises(ValueError):
                a.compare(TEXT, changed, True)
        with self.assertRaises(ValueError):
            a.compare(TEXT.replace("sp,", "x1,"), INFO, True)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "unwind.py"
            source = Path(a.__file__).read_bytes()
            target.write_bytes(source)

            def trial():
                namespace = SimpleNamespace(**run_path(str(target)))
                result = unittest.TestResult()
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(Listings)
                with patch(__name__ + ".a", namespace):
                    suite.run(result)
                self.assertEqual(result.testsRun, 3)
                self.assertFalse(result.errors or result.skipped)
                return [t._testMethodName for t, _ in result.failures]

            self.assertEqual(trial(), [])
            for old, new, name in [
                ("address == offset", "address >= 0", "test_stack"),
                ("offset += 4", "offset += 8", "test_stack"),
                ("offset - start", "offset - start + 4", "test_stack"),
                ("if uses_sp:", "if True:", "test_stack"),
                ("len(lengths) == 1", "len(lengths) >= 1", "test_records"),
                ("actual == required", "len(actual) == len(required)", "test_compare"),
                ("found if enabled else []", "found if True else []", "test_compare"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
