import unittest
from struct import pack
from tempfile import TemporaryDirectory
from pathlib import Path

from validation.dbi import inspect, replay, NODE


class Dbi(unittest.TestCase):
    def test_edges(self):
        for size, expected in [(0x8200000, 0), (0x9200000, 0), (0x9200001, 1),
                               (0xa000000, 14680064), (0xb000000, 15728640)]:
            props = {"reg": pack(">QQ", 0xd8800000, size)}
            for flag in (False, True):
                if flag:
                    props["no-map"] = b""
                self.assertEqual(inspect({NODE: props}), (size, flag, expected, expected if flag else 0))

    def test_drift(self):
        valid = pack(">QQ", 0xd8800000, 0xa000000)
        for props in [{}, {"reg": valid[:-1]}, {"reg": valid * 2},
                      {"reg": pack(">QQ", 0xd8800001, 1)},
                      {"reg": pack(">QQ", 0xd8800000, 0)},
                      {"reg": pack(">QQ", 0xd8800000, 2**64-1)},
                      {"reg": valid, "no-map": b"0"}, {"reg": valid, "status": b"disabled"}]:
            with self.assertRaises(ValueError):
                inspect({NODE: props})

    def test_wrong_input(self):
        with TemporaryDirectory() as folder:
            (Path(folder) / "dtb.img").write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                replay(Path(folder))
