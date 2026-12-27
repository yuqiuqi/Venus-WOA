import unittest
from struct import pack

from tools import pci_intx as p


class Pins(unittest.TestCase):
    def test_pin_order(self):
        # Synthetic normalized fragment for this parser only.
        rows = ", ".join(f"Package (0x04) {{ 0xFFFF, {pin}, Zero, 0x{181+i:X} }}"
                         for i, pin in enumerate(["Zero", "One", "0x02", "0x03"]))
        text = (r'Name (PRP0, 0xFFFFFFFF) Device (PCI0) { Name (_DEP, Package (0x02) { '
                r'\_SB.PEP0, \_SB.QPPX }) Name (_HID, EisaId ("PNP0A08") ) Name (_UID, Zero) '
                'Name (_SEG, Zero) Name (_BBN, Zero) Name (_PRT, Package (0x04) { ' + rows +
                ' }) Method (_STA, 0, NotSerialized) { If ((PRP0 == One)) { Return (0x0F) } '
                'Else { Return (Zero) } } }')
        self.assertEqual(p.routes(text, 0), [181, 182, 183, 184])
        swapped = text.replace("0x02,", "TEMP,").replace("0x03,", "0x02,").replace("TEMP,", "0x03,")
        self.assertEqual(swapped.count("0x02,"), 1)
        self.assertEqual(swapped.count("0x03,"), 1)
        with self.assertRaisesRegex(ValueError, "hardwired pin"):
            p.routes(swapped, 0)
        for old, new in [("PRP0 ==", "PRP1 =="), ("_SEG, Zero", "_SEG, One"),
                         ("QPPX", "OTHER"), ("0xB6", "0xB5"), ("0x03,", "0x02,"),
                         ("Zero, 0xB5", "One, 0xB5"), ("0xFFFFFFFF", "Zero")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                p.routes(text.replace(old, new), 0)

    def test_parent(self):
        one = pack(">I", 1)
        path = "/soc/qcom,pcie@1c00000"
        raw = p.seed(1, [140, 149, 150, 151, 152])
        gic = {"phandle": one, "compatible": b"arm,gic-v3\0", "interrupt-controller": b"",
               "#interrupt-cells": pack(">I", 3)}
        node = {"phandle": pack(">I", 2), "interrupt-parent": pack(">I", 2),
                "compatible": b"qcom,pci-msm\0", "cell-index": bytes(4),
                "linux,pci-domain": bytes(4), "#address-cells": pack(">I", 3),
                "#interrupt-cells": one, "interrupt-map-mask": bytes(12) + b"\xff"*4,
                "interrupts": pack(">5I", *range(5)), "interrupt-map": raw,
                "interrupt-names": b"int_global_int\0int_a\0int_b\0int_c\0int_d\0"}
        tree = {p.GIC: gic, path: node}
        refs = p.ufs.index(tree)
        self.assertEqual(p.bridge(tree, refs, 0), (raw, 1))
        for key, val in [("interrupt-parent", one), ("status", b"disabled\0"),
                         ("linux,pci-domain", one), ("interrupt-map-mask", bytes(16)),
                         ("interrupt-names", b"int_a\0"), ("#address-cells", one)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.bridge({p.GIC: gic, path: {**node, key: val}}, refs, 0)
        with self.assertRaises(ValueError):
            p.bridge({p.GIC: {**gic, "#address-cells": one}, path: node}, refs, 0)
