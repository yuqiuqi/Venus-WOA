from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from validation.stream_scope import locate, pci, replay


class Scope(unittest.TestCase):
    def test_partition(self):
        rows = [(0, 1024, "a"), (1024, 1024, "b")]
        for sid in range(2048):
            self.assertEqual(locate(rows, sid), "ab"[sid >> 10])
        for sid in (-1, 2048):
            with self.assertRaises(ValueError):
                locate(rows, sid)
        for bad in [(1023, 1024, "b"), (1024, 0, "b"), (1024, 2**32, "b")]:
            with self.assertRaises(ValueError):
                locate([rows[0], bad], 1023)

    def test_requesters(self):
        self.assertEqual(pci((0, 40, 7168, 1, 256, 40, 7169, 1), 40),
                         {0: 7168, 256: 7169})
        for bad in [(), (0, 40, 7168), (0, 41, 7168, 1), (0, 40, 7168, 0),
                    (0, 40, 7168, 2), (0, 40, 7168, 0, 1), (0, 40, 2**32, 1), (65536, 40, 7168, 1),
                    (0, 40, 7168, 1, 0, 40, 7169, 1)]:
            with self.assertRaises(ValueError):
                pci(bad, 40)

    def test_unknown_stock(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp)/"dtb.img").write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                replay(Path(tmp))
