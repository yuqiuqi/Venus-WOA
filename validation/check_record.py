"""Exercise structural checks using only our own Clang-generated layout object."""
import contextlib
import json
import subprocess
import sys
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import unittest

from validation import inspect_record as m
from validation.abi import replay as r
from tools.reverse_review import mutant, run


class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name).resolve()
        with contextlib.redirect_stdout(None):
            r.replay(root)
        cls.work = root / "validation/abi"
        cls.data = (cls.work / "synthetic.obj").read_bytes()
        cls.section = 20 + 4*40
        cls.symbol = 516 + 18*18

    def test_reference(self):
        receipt = m.inspect(self.data, "synthetic")
        self.assertEqual(receipt["object_sha256"], r.COFF)
        self.assertEqual(receipt["record_sha256"],
                         "2527b46559d23de3eb8c941aa5ba7d1e8780ef4c186b417edbf83c7d88cc1109")
        self.assertEqual(receipt["section"], 5)
        self.assertEqual(receipt["headers"], "UNVERIFIED")
        self.assertEqual(receipt["marker"], "venus_synthetic_layout")
        with self.assertRaises(ValueError):
            m.inspect(self.data, "installed")
        with self.assertRaises(ValueError):
            m.inspect(self.data, "unknown")
        # Equal-length marker substitution illustrates the provenance limit.
        renamed = self.data.replace(b"venus_synthetic_layout", b"venus_installed_layout")
        with self.assertRaisesRegex(ValueError, "external inventory"):
            m.inspect(renamed, "installed")
        # Removing the other external names can still imitate the marker
        # inventory. Never infer provenance even after structural checks.
        disguised = bytearray(renamed)
        for i in (15, 16, 17):
            disguised[516+18*i+16] = 3
        self.assertEqual(m.inspect(bytes(disguised), "installed")["headers"], "UNVERIFIED")
        with self.assertRaises(ValueError):
            m.inspect(renamed, "synthetic")

    def test_truncations(self):
        for length in range(len(self.data)):
            with self.assertRaises(ValueError):
                m.inspect(self.data[:length], "synthetic")
        for blob in (self.data+b"X", bytes(m.MAX_BYTES+1)):
            with self.assertRaises(ValueError):
                m.inspect(blob, "synthetic")

    def test_fields(self):
        s, y = self.section, self.symbol
        for off, value in [
            (0, b"\x64\x86"), (2, b"\0\0"), (8, pack("<I", 375)),
            (12, b"\xff"*4), (16, b"\x01"), (18, b"\x02"), (19, b"\x20"),
            (s, b".other"),
            (20, b".vabi\0\0\0"), (s+16, b"["), (s+20, pack("<I", 300)),
            (s+20, b"\xff"*4), (s+24, b"\x01"), (s+32, b"\x01"),
            (s+39, b"\xc0"), (s+39, b"\x60"), (s+39, b"\0"),
            (s+36, b"\x20"), (s+37, b"\x10"), (y+4, b"\xff"*4),
            (y+8, b"\x01"), (y+12, b"\x04"), (y+14, b"\x20"),
            (y+16, b"\x03"), (y+17, b"\xff"), (516+17, b"\xff"),
            (516+15*18+12, b"\x05"), (516+15*18+12, b"\x00"),
            (894, b"\x04"), (965, b"_"), (20+6*40, b"/9999999"),
        ]:
            changed = bytearray(self.data)
            changed[off:off+len(value)] = value
            with self.subTest(off=off, value=value), self.assertRaises(ValueError):
                m.inspect(bytes(changed), "synthetic")
        for off in range(376, 468):
            changed = bytearray(self.data)
            changed[off] ^= 1
            with self.assertRaises(ValueError):
                m.inspect(bytes(changed), "synthetic")

    def test_independent_observations(self):
        # LLVM still lists the marker and extracts the correct bytes when
        # the marker itself points into a different section.
        changed = bytearray(self.data)
        changed[self.symbol+12] = 4
        (self.work / "wrong.obj").write_bytes(changed)
        names = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                     "wrong.obj"], self.work).split()
        self.assertIn("venus_synthetic_layout", names)
        run(["llvm-objcopy", "--dump-section=.vabi=wrong.bin", "wrong.obj", "out.obj"], self.work)
        self.assertEqual((self.work / "wrong.bin").read_bytes(), r.expected())
        with self.assertRaisesRegex(ValueError, "marker binding"):
            m.inspect(bytes(changed), "synthetic")


    def test_cli(self):
        def invoke(data, marker="synthetic"):
            return subprocess.run([sys.executable, "-B", "-m", "validation.inspect_record",
                                   "--expect", marker], cwd=r.ROOT, input=data,
                                  capture_output=True, timeout=15)
        clean = invoke(self.data)
        self.assertEqual((clean.returncode, clean.stderr), (0, b""))
        self.assertEqual(json.loads(clean.stdout), m.inspect(self.data, "synthetic"))
        for bad in [invoke(self.data, "installed"), invoke(self.data[:-1]),
                    invoke(self.data+bytes(m.MAX_BYTES))]:
            self.assertEqual((bad.returncode, bad.stdout), (2, b""))
            self.assertIn(b"error:", bad.stderr)

    def test_mutations(self):
        script = self.work / "check.py"
        original = Path(m.__file__).read_bytes()
        script.write_bytes(original)

        def trial(blob):
            return subprocess.run([sys.executable, "-IB", str(script), "--expect", "synthetic"],
                                  cwd=self.work, input=blob, capture_output=True, timeout=15)

        for old, new, offset, value, reason in [
            ("characteristics == 0", "characteristics >= 0", 18, 2, "file characteristics"),
            ("machine == 0xaa64", "machine != 0", 0, 0x65, "ordinary ARM64 COFF"),
            ("0x40000040 |", "0xc0000040 |", self.section+39, 0xc0, "record flags"),
            ("digest == RECORD", "digest != RECORD", 376, 9, "record digest"),
            ("(0, target, 0, 2, 0)", "(0, 4, 0, 2, 0)", self.symbol+12, 4, "marker binding"),
            ("(0, target, 0, 2, 0)", "(1, target, 0, 2, 0)", self.symbol+8, 1, "marker binding"),
            ("and section != target and", "and section > 0 and", 516+18*15+12, 5, "external alias"),
        ]:
            blob = bytearray(self.data)
            blob[offset] = value

            def reject():
                result = trial(blob)
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertTrue(result.stderr.endswith(("error: " + reason + "\n").encode()))

            reject()
            with mutant(script, old, new):
                accepted = trial(blob)
                self.assertEqual((accepted.returncode, accepted.stderr), (0, b""))
                self.assertEqual(json.loads(accepted.stdout)["headers"], "UNVERIFIED")
            reject()
        self.assertEqual(script.read_bytes(), original)
        self.assertEqual(json.loads(trial(self.data).stdout), m.inspect(self.data, "synthetic"))
