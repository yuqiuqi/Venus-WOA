import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from tools import platform_probe as p


class Contract(unittest.TestCase):
    def test_scope(self):
        rows = p.scope()
        self.assertEqual(len(rows), 68)
        self.assertEqual([k for k, r in rows.items() if r["optional"]], ["P04"])
        self.assertTrue(all(r["physical"] == "NOT_TESTED" for r in rows.values()))
        self.assertEqual(rows["P06"]["helpers"], ["battery", "tm7"])
        self.assertIn("pci_intx", rows["N01"]["helpers"])
        self.assertIn("pci_intx", rows["A05"]["helpers"])
        for i in range(1, 7):
            self.assertEqual(rows[f"C0{i}"]["helpers"], ["camera"])
        self.assertIn("gamut", rows["V07"]["helpers"])
        self.assertEqual(rows["N02"]["helpers"], ["h4"])
        self.assertEqual(rows["A10"]["helpers"], ["rtc"])
        self.assertEqual(rows["A11"]["helpers"], ["buttons"])
        self.assertEqual(rows["S07"]["helpers"], ["haptic", "gpi"])

    def test_link(self):
        raw = b"\n\n".join(
            b"lld-link: error: undefined symbol: " + name +
            b"\n>>> referenced by usb_irq.obj:(venus_usb_irq_diff)" * 2 +
            b"\n>>> referenced by haptic.obj:(venus_haptic_diff)\n>>> referenced 1 more times"
            for name in (b"__security_check_cookie", b"__security_cookie")) + b"\n"
        canonical = b"\n\n".join(reversed(raw.rstrip(b"\n").split(b"\n\n"))) + b"\n"
        for msg in (raw, canonical, raw.rstrip(b"\n"), canonical + b"\n"):
            self.assertEqual(p.blocked(CompletedProcess([], 1, b"", msg), False),
                             canonical.decode("ascii"))
        for rc, out, err, image in [
            (0, b"", raw, False), (2, b"", raw, False), (1, b"x", raw, False),
            (1, b"", raw, True), (1, b"", raw.replace(b"haptic", b"other"), False),
            (1, b"", raw + b"other", False), (1, b"", raw.split(b"\n\n")[0], False),
            (1, b"", raw.replace(b"1 more", b"2 more"), False)
        ]:
            with self.assertRaises(ValueError):
                p.blocked(CompletedProcess([], rc, out, err), image)

    def test_inventory(self):
        self.assertEqual(p.bundle(), p.BUNDLE)
        with patch.object(p, "bundle", return_value="0"*64), patch.object(p, "windows") as build:
            with self.assertRaisesRegex(ValueError, "source inventory"):
                p.main()
            build.assert_not_called()
        for name in p.EXTRA:
            with patch.object(p, "EXTRA", {k: v for k, v in p.EXTRA.items() if k != name}):
                with self.assertRaisesRegex(ValueError, "coverage"):
                    p.inventory()

    def test_drift(self):
        with patch.object(p, "bundle", side_effect=[p.BUNDLE, "0"*64]), \
             patch.object(p, "windows", return_value="expected failure"), \
             patch.object(p, "linux", return_value="guest"):
            with self.assertRaisesRegex(ValueError, "source drift"):
                p.main()

    def test_architecture(self):
        x64 = b"\x7fELF\x02\x01\x01" + bytes(9) + b"\x03\x00\x3e\x00" + bytes(44)
        arm = x64[:18] + b"\xb7\x00" + x64[20:]
        p.architecture(x64, 62)
        p.architecture(arm, 183)
        for data in (arm, x64[:19], b"bad!" + x64[4:], x64[:4] + b"\x01" + x64[5:],
                     x64[:5] + b"\x02" + x64[6:], x64[:16] + b"\x01" + x64[17:]):
            with self.assertRaisesRegex(ValueError, "ELF architecture"):
                p.architecture(data, 62)
        with self.assertRaisesRegex(ValueError, "ELF architecture"):
            p.architecture(x64, 183)
