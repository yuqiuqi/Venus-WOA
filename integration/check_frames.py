"""Synthetic frame patterns and assertion-specific fault injection."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from integration import frames as a
from tools.reverse_review import mutant

CODE = ["stp x29, x30, [sp, #0x18]", "add x29, sp, #0x18", "bl 0x8",
        "ldp x29, x30, [sp, #0x18]", "ret"]
META = """Prologue [
  0xe203 ; add fp, sp, #24
  0x43 ; stp x29, x30, [sp, #24]
  0xe4 ; end
]
Epilogue [
  0x43 ; ldp x29, x30, [sp, #24]
]
"""


class Cases(unittest.TestCase):
    def test_offset(self):
        self.assertEqual(a.compare(CODE, META), (24, 1))
        for i in (0, 1, 3):
            altered = CODE.copy()
            altered[i] = altered[i].replace("0x18", "0x10")
            with self.assertRaises(ValueError):
                a.compare(altered, META)
        for pattern in ("add fp", "stp x29", "ldp x29"):
            with self.assertRaises(ValueError):
                a.compare(CODE, META.replace(pattern, "unknown"))
        with self.assertRaises(ValueError):
            a.compare(CODE, META.replace("24", "16"))

    def test_writeback(self):
        code = ["stp x29, x30, [sp, #-0x10]!", "mov x29, sp", "bl 0x8",
                "ldp x29, x30, [sp], #0x10", "ret"]
        meta = META.replace("0xe203 ; add fp, sp, #24", "0xe1 ; mov fp, sp").replace(
            "0x43", "0x81").replace("[sp, #24]", "[sp, #-16]!", 1).replace("[sp, #24]", "[sp], #16")
        self.assertEqual(a.compare(code, meta), (0, 1))
        self.assertEqual(a.compare(code + code[-2:], meta), (0, 2))
        for old in ("!", "-", "mov", "ldp", "x30"):
            with self.assertRaises(ValueError):
                a.compare([x.replace(old, "") for x in code], meta)

    def test_order(self):
        for code in [CODE[1:], CODE[:3], CODE[:2]+CODE[3:], CODE+CODE,
                     [CODE[2]]+CODE, [CODE[3]]+CODE, CODE[:1]+["nop"]+CODE[1:]]:
            with self.assertRaises(ValueError):
                a.compare(code, META)
        with self.assertRaises(ValueError):
            a.compare(CODE, META + META)


class Mutations(unittest.TestCase):
    def test_faults(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "frames.py"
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
                ("pos + 1 < calls[0]", "True", "test_order"),
                ("pos + 1 < loads[0]", "True", "test_order"),
                ("len(stores) == 1", "len(stores) >= 1", "test_order"),
                ("code[pos+1] == setup", "True", "test_offset"),
                ("code[i] == restore", "True", "test_offset"),
                ("ops[:2] == decoded", "True", "test_offset"),
                ("len(groups) == 1", "len(groups) >= 1", "test_order"),
                ("restores and all", "all", "test_offset"),
                ("offset = 0", "offset = 16", "test_writeback"),
                ("len(loads)", "1", "test_writeback"),
            ]:
                with mutant(target, old, new):
                    self.assertIn(name, trial(), old)
            self.assertEqual(target.read_bytes(), source)
            self.assertEqual(trial(), [])
