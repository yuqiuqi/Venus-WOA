"""Offline failure cases without third-party data."""
from pathlib import Path
import tempfile
import unittest

from tools import boot


class Boot(unittest.TestCase):
    def test_initializer(self):
        self.assertEqual(boot.initial(b"\x08STOR\x0c\x01\0\0\0"), 1)
        for data in (b"STOR", b"\x08STOR\x0a1234", b"\x08STOR\x0c123",
                     b"\x08STOR\x0c1234\x08STOR\x0c1234", b"\x08STOR\x0c1234\x08STOR"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                boot.initial(data)

    def test_routes(self):
        rows = [(1, 0, 8, 48, 0), (2, 0, 9, 48, 0)]
        self.assertEqual(boot.routes(rows), {1: 8, 2: 9})
        for bad in (rows[:1], rows + rows, [rows[0]] * 2,
                    [rows[0], (2, 0, 8, 48, 0)], [rows[0], (2, 0, 9, 48, 1)],
                    [rows[0], (2, 1, 9, 48, 0)], [rows[0], (2, 0, 9, 49, 0)]):
            with self.assertRaises(ValueError):
                boot.routes(bad)

    def test_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "input").write_bytes(b"123")
            (root / "link").symlink_to("input")
            (root / "pipe").mkdir()
            for name in ("link", "pipe", "../input", "/input"):
                with self.assertRaises(ValueError):
                    boot.read(root, name)
            self.assertEqual(boot.read(root, "input"), b"123")

    def test_blob(self):
        with self.assertRaises(ValueError):
            boot.source(b"changed", "0" * 40)

    def test_sequence(self):
        with self.assertRaises(ValueError):
            boot.sequence("second first", "first", "second")

    def test_guid(self):
        self.assertEqual(boot.guid("PcdAcpiTableStorageFile|{" + ",".join(map(str, range(16))) + "}"),
                         "03020100-0504-0706-0809-0a0b0c0d0e0f")
        with self.assertRaises(ValueError):
            boot.guid("PcdAcpiTableStorageFile|{1,2,3}")

    def test_package_boundary(self):
        for data in ("", "Name (CPCC, Package (0x01) {", "Name (CPCC, Package (0x01) {})" * 2):
            with self.assertRaises(ValueError):
                boot.package(data, "CPCC")

    def test_cli_rejects_changed_source_first(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            (folder / "dsc").write_bytes(b"substituted")
            result = subprocess.run([sys.executable, "-B", "-m", "tools.boot", raw, raw],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Git blob mismatch", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual((folder / "dsc").read_bytes(), b"substituted")

    def test_unclosed_package(self):
        with self.assertRaisesRegex(ValueError, "unclosed"):
            boot.package("Name (CPCC, Package (0x01) { { }", "CPCC")

    def test_wrong_dt_profile(self):
        from test_ufs import tree, words

        with self.assertRaisesRegex(ValueError, "unexpected direct DT references"):
            boot.inventory(tree(words(1, 0, 2, 9)), {0xe0})
