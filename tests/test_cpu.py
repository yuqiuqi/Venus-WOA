"""Synthetic CPU and interrupt evidence. No table bytes from devices."""
import struct
import unittest

from tools import cpu


def processor(uid, parent=0, refs=()):
    return struct.pack("<BBH4I", 0, 20 + len(refs)*4, 0, 2, parent, uid,
                       len(refs)) + b"".join(struct.pack("<I", r) for r in refs)


def cache(link=0):
    return struct.pack("<BBHII12x", 1, 24, 0, 0, link)


class Platform(unittest.TestCase):
    def test_record_bounds(self):
        for b in (b"x", b"x\x00", b"x\x01", b"x\x03", b"x\x02z"):
            with self.subTest(data=b), self.assertRaises(ValueError):
                list(cpu.records(b, 0))

    def test_cache(self):
        body = bytes(36) + cache() + processor(1, refs=(36,))
        self.assertEqual(cpu.pptt(body)[1], (0, (36,)))

    def test_graph_failures(self):
        for data in (processor(1, 37), processor(1, 36), processor(1) * 2,
                     processor(1, refs=(36,)), cache(60) + cache(36),
                     cache(37), processor(1, 56) + processor(2, 36),
                     processor(1)[:-4], bytes([1, 2]), bytes([3, 2])):
            with self.subTest(data=data), self.assertRaises(ValueError):
                cpu.pptt(bytes(36) + data)

    def test_ppi(self):
        self.assertEqual(cpu.irq((1, 12, 0xff08), 1), (28, 0xff08))
        self.assertEqual(cpu.irq((0, 6, 4), 0), (38, 4))
        for triple in ((1, 16, 4), (0, 6, 4), (2, 2, 2), (1, 2), (1, -1, 4)):
            with self.assertRaises(ValueError):
                cpu.irq(triple, 1)

    def test_header(self):
        data = b"APIC" + struct.pack("<I", 36) + bytes(28)
        cpu.header(data, "APIC")
        for b in (data[:-1], data + b"x", b"GTDT" + data[4:], b""):
            with self.assertRaises(ValueError):
                cpu.header(b, "APIC")

    def test_truncated_gicc(self):
        with self.assertRaises(ValueError):
            cpu.madt(bytes(44) + b"\x0b\x02")

    def test_timer_bounds(self):
        data = bytearray(156)
        struct.pack_into("<II", data, 88, 1, 96)
        struct.pack_into("<BH", data, 96, 0, 60)
        struct.pack_into("<II", data, 108, 1, 20)
        self.assertEqual(cpu.timer(data)[0], (0,) * 8)
        for index in (88, 92, 96, 97, 108, 112):
            bad = data.copy()
            bad[index] += 1
            with self.subTest(offset=index), self.assertRaises(ValueError):
                cpu.timer(bad)

    def test_missing_processor(self):
        with self.assertRaises(ValueError):
            cpu.namespace("Device (CPU0) { }")

    def test_inline_annotation(self):
        synthetic = " ".join(
            f'Device (CPU{i}) {{ Name (_HID, "ACPI0007" /* test */) Name (_UID, 0x{i:02X}) '
            'Method (_STA, 0, NotSerialized) { Return (0x0F) } '
            'Name (_LPI, Package (0x07) { Zero, Zero, 0x04, }) }'
            for i in range(8))
        cpu.namespace(synthetic)
        with self.assertRaises(ValueError):
            cpu.namespace(synthetic.replace("_UID, 0x05", "_UID, 0x04"))
