"""No board data required. Only synthetic status and dependency fixtures."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from platform_checks import tsc
from tools.reverse_review import mutant


def cell(n):
    return n.to_bytes(4, "big")


def sample():
    return {
        "/device": {"consumer": b"rail\0", "rail-supply": cell(3)},
        "/rail": {"phandle": cell(3), "regulator-name": b"first\0"},
        "/other": {"phandle": cell(4), "regulator-name": b"first\0"},
    }


class TestPresence(unittest.TestCase):
    def test_provider(self):
        def run(data):
            tsc.provider(data, "/device", "consumer", "rail", "/rail", "first")
        run(sample())
        for path, key, value in [
            ("/device", "consumer", b"other\0"),
            ("/device", "rail-supply", cell(4)),
            ("/device", "rail-supply", cell(3)*2),
            ("/device", "rail-supply", cell(99)),
            ("/other", "phandle", cell(3)),
            ("/rail", "regulator-name", b"second\0"),
        ]:
            data = sample()
            data[path][key] = value
            with self.assertRaises(ValueError):
                run(data)

    def test_tail(self):
        # Construct a dummy Device with the same two-byte package length form.
        name = b"TEST"
        end = bytes([20, 8])+b"_STA"+bytes([0, 164, 0])
        data = b"\x5b\x82\x40\x05"+name+bytes([163])*65+end
        self.assertEqual(len(data), 82)
        tsc.absent(data, 0, name)
        for i in [*range(8), *range(73, 82)]:
            for bit in range(8):
                bad = bytearray(data)
                bad[i] ^= 1 << bit
                with self.assertRaises(ValueError):
                    tsc.absent(bytes(bad), 0, name)
        short = data[:3]+bytes([3])+name+bytes([163])*33+end
        with self.assertRaises(ValueError):
            tsc.absent(short, 0, name)
        for length in range(len(data)):
            with self.assertRaises(ValueError):
                tsc.absent(data[:length], 0, name)

    def test_build(self):
        for build in range(16):
            for region in (0, 1, 2, 4095):
                for minor in (0, 1, 65535):
                    word = (region*16+build)*65536+minor
                    self.assertEqual(tsc.legacy_read(word, True), build in (0, 1))
                    self.assertTrue(tsc.legacy_read(word, False))
        for word, defined in [(-1, True), (2**32, True), (True, False), (0, None), (0, 1)]:
            with self.assertRaises(ValueError):
                tsc.legacy_read(word, defined)

    def test_mutants(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"tsc.py"
            original = Path(tsc.__file__).read_bytes()
            target.write_bytes(original)
            for symbol, before, after, test in [
                ("provider", "actual == expected", "True", self.test_provider),
                ("provider", "== label", "!= ''", self.test_provider),
                ("absent", "lead & 0xf0 == 0x40", "True", self.test_tail),
                ("absent", "length >= 64", "length >= 15", self.test_tail),
                ("absent", "== ending", "!= b''", self.test_tail),
                ("legacy_read", "0xf)", "0xffff)", self.test_build),
                ("legacy_read", "< 2", "<= 2", self.test_build),
                ("legacy_read", "not defined or ", "", self.test_build),
            ]:
                with mutant(target, before, after):
                    with patch.object(tsc, symbol, run_path(str(target))[symbol]):
                        with self.assertRaises(AssertionError):
                            test()
            self.assertEqual(target.read_bytes(), original)
