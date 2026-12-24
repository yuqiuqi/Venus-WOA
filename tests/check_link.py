"""Review only generated, private, never loaded link outputs."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import link_check as lc


class LinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            cls.image = lc.build(Path(tmp))

    def test_real(self):
        self.assertEqual(len(lc.audit(self.image)), 9)

    def test_faults(self):
        image = self.image
        start = int.from_bytes(image[60:64], "little")
        opt = start + 24
        faults = {"signature": start, "machine": start+4, "magic": opt,
                  "entry": opt+16, "dll": start+23, "count": opt+108,
                  "imports": opt+120, "iat": opt+208, "delay": opt+216,
                  "tls": opt+184, "export": image.index(b"venus_finger")}
        for name, pos in faults.items():
            data = bytearray(image)
            data[pos] ^= 32 if name == "dll" else 1
            with self.subTest(name=name), self.assertRaises(ValueError):
                lc.audit(bytes(data))

    def test_truncated(self):
        for n in (0, 63, 64, 128, 260, 512, len(self.image)-1):
            with self.subTest(n=n), self.assertRaises(ValueError):
                lc.audit(self.image[:n])

    def test_wrong_failure(self):
        from subprocess import CompletedProcess
        for status, log in [(0, b""), (1, b"missing file"), (2, b""), (1, b"undefined symbol")]:
            with self.assertRaises(ValueError):
                lc.blocked(CompletedProcess([], status, stderr=log))

    def test_directories(self):
        for pos in range(264, 384):
            data = bytearray(self.image)
            data[pos] = 1
            with self.assertRaisesRegex(ValueError, "non-export directory"):
                lc.audit(bytes(data))

    def test_export_bounds(self):
        import struct
        for field in (28, 32, 36):
            for value in (0, 0x2008, 0x2120, 0xffffffff):
                data = bytearray(self.image)
                struct.pack_into("<I", data, 2569+field, value)
                with self.assertRaisesRegex(ValueError, "export bounds"):
                    lc.audit(bytes(data))

    def test_diagnostic(self):
        from subprocess import CompletedProcess
        ref = b">>> referenced by usb_irq.obj:(venus_usb_irq_diff)\n"
        log = (b"lld-link: error: undefined symbol: __security_cookie\n" + ref*2 +
               b"\nlld-link: error: undefined symbol: __security_check_cookie\n" + ref*2)
        lc.blocked(CompletedProcess([], 1, stdout=b"", stderr=log))
        shifted = log.replace(ref*2, ref, 1) + ref
        for code, err in [(1, shifted), (0, log), (2, log), (1, log+ref), (1, log+b"unexpected\n"),
                          (1, log.replace(b"usb_irq", b"other"))]:
            with self.assertRaises(ValueError):
                lc.blocked(CompletedProcess([], code, stdout=b"", stderr=err))

    def test_pin(self):
        from unittest.mock import patch
        with patch.object(lc, "PIN", "0"*64):
            with self.assertRaisesRegex(ValueError, "expected SHA-256"):
                lc.experiment()
