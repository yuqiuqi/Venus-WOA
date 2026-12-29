"""Invented metadata only. No platform payload or installed-table claims."""
from struct import pack_into
from unittest import TestCase

from validation import console_tables as ct


def fixtures():
    d = bytearray(1050)
    pack_into("<4sIB", d, 0, b"DBG2", len(d), 1)
    pack_into("<II", d, 36, 44, 5)
    s = bytearray(80)
    pack_into("<4sIB", s, 0, b"SPCR", len(s), 2)
    s[36] = 19
    pack_into("<BBBBQBBI", s, 40, 0, 32, 0, 32, 0x98c000, 8, 0, 386)
    for i, start in enumerate((44, 114, 348, 582, 816)):
        serial = i == 0
        name = (b"UARD" if serial else b"URS0" if i % 2 else b"URS1")
        base = 0x98c000 if serial else 0xa600000 if i % 2 else 0xa800000
        pack_into("<BHB9H", d, start, 1, 70 if serial else 234, 1 if serial else 2,
                  10, 38 if serial else 54, 0 if serial else 148, 0 if serial else 86,
                  0x8000 if serial else 0x8003, 19 if serial else 0x5143,
                  0, 22, 34 if serial else 46)
        pack_into("<BBBBQ", d, start+22, 0, 32, 0, 32, base)
        if serial:
            pack_into("<I", d, start+34, 4096)
        else:
            pack_into("<BBBBQII", d, start+34, 0, 32, 0, 32, base, 1048575, 4096)
            if i > 2:
                for pos in (102, 106, 107, 115):
                    d[start+pos] = 1
        dest = start + (38 if serial else 54)
        d[dest:dest+10] = b"\\_SB." + name + b"\0"
    return bytes(d), bytes(s)


class Console(TestCase):
    def test_profile(self):
        self.assertEqual(ct.fields(*fixtures()), (0x98c000, 386, (0xa600000, 0xa800000)))

    def test_truncation(self):
        d, s = fixtures()
        for n in range(len(d)):
            with self.assertRaises(ValueError):
                ct.fields(d[:n], s)
        for n in range(len(s)):
            with self.assertRaises(ValueError):
                ct.fields(d, s[:n])

    def test_fields(self):
        d, s = fixtures()
        for buf, indexes in (
            (d, [0, 4, 8, 36, 40, 44, 45, 47, 48, 50, 52, 54, 56, 59, 60, 62, 64,
                 66, 69, 77, 79, 91, 114+14, 348+10, 582+102, 816+86]),
            (s, [0, 4, 8, 36, 40, 43, 51, 52, 54, 57]),
        ):
            for pos in indexes:
                with self.subTest(pos=pos):
                    changed = bytearray(buf)
                    changed[pos] ^= 1
                    with self.assertRaises(ValueError):
                        ct.fields(bytes(changed), s) if buf is d else ct.fields(d, bytes(changed))

    def test_synthetic_cannot_pass_source_pin(self):
        for name, data in zip(("DBG2", "SPCR"), fixtures()):
            with self.assertRaises(ValueError):
                ct.pinned(name, data)

    def test_interrupt_domain(self):
        from struct import pack
        from unittest.mock import patch

        def cells(*args):
            return pack(">" + "I" * len(args), *args)

        path = "/soc/qcom,qup_uart@98c000"
        tree = {
            "/": {"interrupt-parent": cells(9)},
            "/gic": {"compatible": b"arm,gic-v3\0", "phandle": cells(9),
                     "#interrupt-cells": cells(3), "interrupt-controller": b""},
            "/aliases": {"serial0": path.encode() + b"\0"},
            "/soc": {"ranges": cells(0, 0, 0, 0xffffffff),
                     "#address-cells": cells(1), "#size-cells": cells(1)},
            path: {"reg": cells(0x98c000, 16384), "status": b"ok\0",
                   "interrupts": cells(0, 604, 4)},
        }
        for bus in ("spi", "i2c"):
            tree[f"/soc/{bus}@a84000"] = {
                "reg": cells(0xa84000, 16384), "status": b"disabled\0",
                "interrupts": cells(0, 354, 4)}
        with patch.object(ct.ufs, "forest", return_value=(tree,)), patch.object(ct.usb, "compare"):
            ct.stock_tree(b"", 0x98c000, 386, [])
            for node, key, value in [
                (path, "interrupts", cells(0, 386, 4)),
                (path, "interrupts", cells(0, 636, 4)),
                (path, "interrupts", cells(1, 604, 4)),
                (path, "interrupts", cells(0, 604, 1)),
                (path, "interrupt-parent", cells(9)),
                ("/soc", "interrupt-map", b""),
                ("/soc/spi@a84000", "status", b"ok\0"),
                ("/soc/i2c@a84000", "interrupts", cells(0, 604, 4)),
                ("/gic", "compatible", b"other\0"),
            ]:
                with self.subTest(node=node, key=key), patch.dict(tree[node], {key: value}):
                    with self.assertRaises(ValueError):
                        ct.stock_tree(b"", 0x98c000, 386, [])


if __name__ == "__main__":
    import os
    import subprocess
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    original = Path(ct.__file__).read_bytes()
    with TemporaryDirectory() as folder:
        work = Path(folder)
        (work/"validation").mkdir()
        (work/"validation/__init__.py").write_bytes(b"")
        target = work/"validation/console_tables.py"
        test = work/"probe.py"
        test.write_bytes(Path(__file__).read_bytes())

        def exercise(data, expected):
            target.write_bytes(data)
            result = subprocess.run([sys.executable, "-B", "-m", "unittest", "probe"],
                                    cwd=work, timeout=30, text=True, capture_output=True,
                                    env=dict(os.environ, PYTHONPATH=str(Path(ct.__file__).parents[1])))
            if (result.returncode != expected or "Ran 5 tests" not in result.stderr
                    or (expected and ("FAIL:" not in result.stderr or "ERROR:" in result.stderr))):
                raise RuntimeError(result.stderr)

        exercise(original, 0)
        for old, new in (
            (b"prefix == expected", b"prefix[:8] == expected[:8]"),
            (b"s[40:52] == entry[gas:gas+12]", b"s[40:51] == entry[gas:gas+11]"),
            (b"irq == 386", b"irq > 0"),
            (b"spi + 32 == vector", b"vector in (spi, spi + 32)"),
            (b"kind == 0 and flags == 4", b"kind == 0"),
            (b'"interrupt-parent", "interrupt-map",', b'"interrupt-parent",'),
        ):
            if original.count(old) != 1:
                raise RuntimeError("ambiguous mutation")
            exercise(original.replace(old, new), 1)
            print("killed", old.decode())
        exercise(original, 0)
        if Path(ct.__file__).read_bytes() != original:
            raise RuntimeError("source drift")
