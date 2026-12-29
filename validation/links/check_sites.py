"""Independent linkage examples and regression checks for the sealed diagnostics."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant
from validation.links import sites as s


LISTING = """a.obj: file format coff-arm64
Disassembly of section .text:
0000000000000000 <first>:
  0: ret
0000000000000004 <second>:
  4: adrp x8, 0x0 <first>
  0000000000000004: IMAGE_REL_ARM64_PAGEBASE_REL21 __security_cookie
  8: ldr x8, [x8]
  0000000000000008: IMAGE_REL_ARM64_PAGEOFFSET_12L __security_cookie
  c: bl 0xc <second+0x8>
  000000000000000c: IMAGE_REL_ARM64_BRANCH26 __security_check_cookie
"""
COOKIE = "__security_cookie"
CHECK = "__security_check_cookie"


class Sites(unittest.TestCase):
    def test_positions(self):
        span = ("second", 4, 12)
        self.assertEqual(s.positions(LISTING, "a.obj", span), [4, 8, 12])
        conditional = LISTING.replace("0: ret", "0: b.eq 0x4 <second>")
        self.assertEqual(s.positions(conditional, "a.obj", span), [4, 8, 12])
        for before, after in [
            ("a.obj", "b.obj"), ("<second>:", "<wrong>:"), ("  8: ldr", "  4: ldr"),
            ("00000004:", "00000008:"), ("adrp x8", "adr x8"), (" bl ", " b "),
            ("12L", "12A"), ("__security_cookie", "__security_check_cookie"),
            ("  c: bl", "  c: bad"), ("  0: ret", "  0: ret\n  0: ret")]:
            with self.assertRaises(ValueError):
                s.positions(LISTING.replace(before, after), "a.obj", span)
        for bad in [("first", 0, 16), ("second", 4, 8), ("second", 8, 12)]:
            with self.assertRaises(ValueError):
                s.positions(LISTING, "a.obj", bad)

    def test_references(self):
        users = [("a.obj", "first"), ("b.obj", "other")]
        a = ">>> referenced by venus.lib(a.obj):(first)\n"
        b = ">>> referenced by venus.lib(b.obj):(other)\n"
        msg = ("lld-link: error: undefined symbol: "+COOKIE+"\n"+a+a+b+
               ">>> referenced 1 more times\n\nlld-link: error: undefined symbol: "+CHECK+"\n"+a+b)
        self.assertEqual(s.references(msg, users), {COOKIE: 4, CHECK: 2})
        for bad in [msg.replace("1 more", "2 more"), msg.replace(a, b), msg.replace(b, ""),
                    msg.replace(CHECK, COOKIE), msg.replace("1 more times", "1 more time"),
                    msg+msg, msg.rstrip(), msg.replace("first", "elsewhere")]:
            with self.assertRaises(ValueError):
                s.references(bad, users)

    def test_streams(self):
        pin = sha256(b"test\n").hexdigest()
        self.assertEqual(s.streams(1, b"", b"test\n", pin), "test\n")
        for rc, out, err in [(0, b"", b"test\n"), (1, b"x", b"test\n"),
                             (1, b"", b"test\r\n"), (1, b"test\n", b"")]:
            with self.assertRaises(ValueError):
                s.streams(rc, out, err, pin)

    def test_mutants(self):
        original = Path(s.__file__).read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"sites.py"
            path.write_bytes(original)
            for name, test, before, after in (
                    ("positions", self.test_positions, "off == cursor-4", "True"),
                    ("positions", self.test_positions, "labels.get(start) == function", "True"),
                    ("positions", self.test_positions, "int(op[1], 16) == cursor", "True"),
                    ("references", self.test_references, 'errors ==', 'True or errors =='),
                    ("streams", self.test_streams, "status == 1", "True"),
                    ("streams", self.test_streams, 'stdout == b""', "True"),
                    ("streams", self.test_streams, "verify(stderr, pin)", "stderr")):
                with mutant(path, before, after):
                    with patch.object(s, name, run_path(str(path))[name]):
                        with self.assertRaisesRegex(AssertionError, "ValueError not raised"):
                            test()
            self.assertEqual(path.read_bytes(), original)
