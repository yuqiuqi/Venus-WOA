"""Synthetic LLVM listing checks and disposable mutations."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from integration import registers as reg
from tools.reverse_review import mutant

HEADER = "helper.obj: file format coff-arm64\nDisassembly of section .text:\n"
BODY = HEADER + "0000000000000000 <venus_q1>:\n"


class Registers(unittest.TestCase):
    def test_listing(self):
        for op in ("ldr q0, [sp]", "stp d8, d9, [sp]", "fmov s31, w0",
                   "add v3.4s, v4.4s, v5.4s", "str h9, [x0]", "ldr b1, [x1]",
                   "ld1 { v17.16b }, [x1]"):
            text = BODY + " 0: " + op + "\n 4: ret\n"
            self.assertEqual(reg.inspect(text, False), (2, {"venus_q1": 1}))
            with self.assertRaises(ValueError):
                reg.inspect(text, True)
        text = BODY + " 0: mov x0, x1 // q2 w18\n 4: b 0x8 <q7>\n 8: ret\n"
        self.assertEqual(reg.inspect(text, True), (3, {}))
        for op in ("mov x0, x18", "mov w18, w0", "ldr w9, [x18, #0x40]",
                   "udf <unknown>", "br x18", ".word 0", "<unknown>"):
            with self.assertRaises(ValueError):
                reg.inspect(BODY + " 0: " + op, False)
        for text in ("", BODY, BODY+" 4: ret", BODY+" 0: ret\n 0: ret"):
            with self.assertRaises(ValueError):
                reg.inspect(text, False)

    def test_marker(self):
        a = b"@feat.00" + bytes(4) + b"\xff\xff\0\0\3\0"
        b = a[:11] + b"\x40" + a[12:]
        reg.marker(b"X"+a+b"Y", b"X"+b+b"Y")
        for left, right in [(a, a), (b, a), (a, b[:-1]), (a, b+b), (a+a, b+b),
                            (a+b"X", b+b"Y"), (b"X"+a, b"Y"+b), (a, a[:11]+b"\x41"+a[12:])]:
            with self.assertRaises(ValueError):
                reg.marker(left, right)

    def test_profiles(self):
        a = {"one": {"coff": "1", "uses": {"a": 2}}, "two": {"coff": "2", "uses": {}}}
        b = {"one": {"coff": "3", "uses": {}}, "two": a["two"]}
        self.assertEqual(reg.changes(a, b), ["one"])
        for bad in ({"one": a["one"]}, dict(a, extra=a["one"])):
            with self.assertRaises(ValueError):
                reg.changes(a, bad)

    def test_mutations(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"registers.py"
            original = Path(reg.__file__).read_bytes()
            path.write_bytes(original)
            for before, after in [
                ("[wx]18", "x18"), ("[wx]18", "w18"), ("[bhsdqv]", "[bhsdv]"),
                ("not restricted", "True"), ("'<unknown>' not in line", "True"),
            ]:
                with mutant(path, before, after):
                    with patch.object(reg, "inspect", run_path(str(path))["inspect"]):
                        with self.assertRaises(AssertionError):
                            self.test_listing()
            for before, after in [("left == head", "True"), ("+right[4:]", "+tail[4:]")]:
                with mutant(path, before, after):
                    with patch.object(reg, "marker", run_path(str(path))["marker"]):
                        with self.assertRaises(AssertionError):
                            self.test_marker()
            self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
