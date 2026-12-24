"""Synthetic fixtures only. Run from the repository root."""
import struct
import unittest

from tools import ufs


def tree(tokens, names=b""):
    size = 56 + len(tokens)
    return struct.pack(">10I", 0xd00dfeed, size + len(names), 56, size,
                       40, 17, 16, 0, len(names), len(tokens)) + bytes(16) + tokens + names


def words(*values):
    return struct.pack(f">{len(values)}I", *values)


def table(target=48):
    data = bytearray(48)
    data[:4] = b"IORT"
    struct.pack_into("<II", data, 36, 2, 48)
    data += struct.pack("<BH", 3, 60) + bytes(57)
    data += struct.pack("<BHBIII", 1, 60, 0, 0, 1, 40)
    data += bytes(13) + b"\\_SB.UFS0\0\0" + struct.pack("<5I", 1, 0, 5, target, 0)
    struct.pack_into("<I", data, 4, len(data))
    return bytes(data)


class Audit(unittest.TestCase):
    def test_multiple(self):
        blob = tree(words(1, 0, 2, 9))
        self.assertEqual(ufs.forest(blob * 2), [{"/": {}}] * 2)

    def test_invalid(self):
        good = tree(words(1, 0, 2, 9))
        for data in (good[:-1], good + b"x", good[:8] + words(12) + good[12:],
                     tree(words(1, 0, 9)), tree(words(2, 9)), tree(words(9)),
                     tree(words(1, 0, 3, 99, 0, 2, 9), b"x\0"),
                     tree(words(1, 0, 3, 0, 0, 2, 9), b"x"),
                     tree(words(1, 0, 2, 1, 0, 2, 9)),
                     tree(words(1, 0, 3, 0, 0, 3, 0, 0, 2, 9), b"x\0")):
            with self.subTest(data=data), self.assertRaises(ValueError):
                ufs.forest(data)

    def test_phandles(self):
        nodes = {"a": {"phandle": words(1), "#clock-cells": words(1)}}
        self.assertEqual(ufs.resolve(nodes, {1: "a"}, "clocks", words(1, 7)), [("a", (7,))])
        for bad in (words(2), words(1), b"x"):
            with self.assertRaises(ValueError):
                ufs.resolve(nodes, {1: "a"}, "clocks", bad)
        with self.assertRaises(ValueError):
            ufs.index(dict(nodes, b=nodes["a"]))

    def test_iort(self):
        self.assertEqual(ufs.iort(table())[1][0][2], 5)
        for data in (table(49), table()[:-1], table(108), table()[:49] + bytes(2) + table()[51:]):
            with self.assertRaises(ValueError):
                ufs.iort(data)

    def test_identity(self):
        with self.assertRaises(ValueError):
            ufs.verify(b"changed", "0" * 64)

    def test_overlay_bounds(self):
        with self.assertRaises(ValueError):
            ufs.overlay(struct.pack(">8I", 0xd7b7ab1e, 32, 32, 32, 37, 32, 4096, 0))

    def test_damaged_mapping_array(self):
        data = bytearray(table())
        struct.pack_into("<I", data, 108 + 8, 2)
        with self.assertRaisesRegex(ValueError, "mapping bounds"):
            ufs.iort(data)

    def test_wrong_component(self):
        with self.assertRaisesRegex(ValueError, "ambiguity"):
            ufs.iort(table().replace(b"UFS0", b"TEST"))

    def test_status_marker_is_insufficient(self):
        with self.assertRaisesRegex(ValueError, "status branch"):
            ufs.asl(r"Scope (\_SB) { Device (UFS0) { Method (_STA) {} } }")

    def test_cli_rejects_substitution(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as root:
            sample = Path(root) / "stock-selective/dtb.img"
            sample.parent.mkdir()
            sample.write_bytes(b"unexpected")
            run = subprocess.run([sys.executable, "-B", "tools/ufs.py", root],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn("expected SHA-256", run.stderr)
            self.assertEqual(run.stdout, "")
            self.assertEqual(sample.read_bytes(), b"unexpected")
