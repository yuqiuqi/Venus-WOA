import unittest

from tools import pin_claims as pc


def cell(n):
    return n.to_bytes(4, "big")


def sample():
    return {
        "/": {}, "/soc": {},
        pc.TLMM: {"compatible": b"qcom,lahaina-pinctrl\0", "gpio-controller": b"",
                  "#gpio-cells": cell(2), "phandle": cell(99)},
        pc.STATE.rsplit("/", 1)[0]: {},
        pc.STATE: {"phandle": cell(20)},
        pc.STATE + "/mux": {"function": b"qup11\0",
                            "pins": b"gpio48\0gpio49\0gpio50\0gpio51\0"},
        pc.SPI: {"#address-cells": cell(1), "#size-cells": cell(0),
                 "compatible": b"qcom,spi-geni\0", "pinctrl-names": b"default\0sleep\0",
                 "pinctrl-0": cell(20), "reg": cell(0xa8c000)+cell(0x4000)},
        pc.FTS: {"compatible": b"st,spi\0", "reg": cell(0)},
        pc.I2C: {"compatible": b"qcom,i2c-geni\0", "#address-cells": cell(1),
                 "#size-cells": cell(0), "reg": cell(0xa94000)+cell(0x4000)},
        pc.FM: {"compatible": b"rtc6226\0", "reg": cell(100),
                "fmint-gpio": cell(99)+cell(50)+cell(0)},
    }


class PinTests(unittest.TestCase):
    def test_intersection(self):
        for i in range(256):
            tree = sample()
            tree[pc.FM]["fmint-gpio"] = cell(99)+cell(i)+cell(0)
            self.assertEqual(pc.intersection(tree), {i} & {48, 49, 50, 51})

    def test_status(self):
        for path in sample():
            tree = sample()
            for value in (b"ok\0", b"okay\0"):
                tree[path]["status"] = value
                self.assertEqual(pc.intersection(tree), {50})
            for value in (b"disabled\0", b"", b"ok", b"ok\0fail\0"):
                tree[path]["status"] = value
                with self.assertRaises(ValueError):
                    pc.intersection(tree)

    def test_identity(self):
        for path, prop, bad in (
            (pc.TLMM, "#gpio-cells", cell(1)), (pc.TLMM, "gpio-controller", cell(1)),
            (pc.TLMM, "phandle", cell(20)), (pc.TLMM, "compatible", b"other\0"),
            (pc.SPI, "pinctrl-0", cell(99)), (pc.SPI, "pinctrl-0", cell(20)*2),
            (pc.SPI, "pinctrl-names", b"sleep\0default\0"), (pc.SPI, "reg", cell(1)),
            (pc.I2C, "#address-cells", cell(2)), (pc.FTS, "compatible", b"other\0"),
            (pc.STATE + "/mux", "function", b"qup10\0"),
            (pc.STATE + "/mux", "pins", b"gpio50\0"),
            (pc.FM, "fmint-gpio", cell(20)+cell(50)+cell(0)),
            (pc.FM, "fmint-gpio", cell(99)+cell(50)+cell(1)),
            (pc.FM, "fmint-gpio", cell(99)), (pc.FM, "fmint-gpio", b"\0"),
            (pc.FM, "reg", cell(64)), (pc.FM, "compatible", b"qcom,sn-nci\0"),
        ):
            tree = sample()
            tree[path][prop] = bad
            with self.subTest(path=path, prop=prop), self.assertRaises(ValueError):
                pc.intersection(tree)
