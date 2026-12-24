import random
import struct
import unittest

from tools import timer_contract as tc


def synthetic():
    data = bytearray(156)
    struct.pack_into("<4sIB", data, 0, b"GTDT", len(data), 2)
    struct.pack_into("<8I", data, 48, 29, 0, 30, 1, 27, 2, 26, 3)
    struct.pack_into("<IIBH", data, 88, 1, 96, 0, 60)
    struct.pack_into("<II", data, 108, 1, 20)
    struct.pack_into("<5I", data, 136, 40, 0, 38, 1, 2)
    data[9] = -sum(data) % 256
    return data


class TimerContract(unittest.TestCase):
    def test_truncation(self):
        raw = synthetic()
        for size in range(len(raw)):
            with self.assertRaises(ValueError):
                tc.decode(raw[:size])

    def test_malformed(self):
        for offset in (0, 4, 8, 44, 47, 88, 92, 96, 97, 99, 108, 112, 117, 119):
            raw = synthetic()
            raw[offset] ^= 1
            raw[9] = (raw[9] - sum(raw)) % 256
            with self.assertRaises(ValueError, msg=str(offset)):
                tc.decode(raw)

    def test_checksum_and_limits(self):
        for offset, value in ((48, 0), (48, 32), (56, 29), (52, 8), (136, 31),
                              (144, 1020), (140, 4), (144, 40), (152, 4)):
            raw = synthetic()
            struct.pack_into("<I", raw, offset, value)
            raw[9] = (raw[9] - sum(raw)) % 256
            with self.assertRaises(ValueError, msg=str(offset)):
                tc.decode(raw)
        raw = synthetic()
        tc.decode(raw)
        raw[9] ^= 1
        with self.assertRaises(ValueError):
            tc.decode(raw)

    def test_exhaustive_flags(self):
        # Independent table lookup, including all reserved byte combinations.
        for frame in (True, False):
            for value in range(256):
                if value >= (4 if frame else 8):
                    with self.assertRaises(ValueError):
                        tc.flags(value, frame)
                else:
                    self.assertEqual(tc.flags(value, frame),
                                     ((4, 1, 8, 2)[value % 4], None if frame else value >= 4))

    def test_common_bit_is_separate(self):
        for common in range(4):
            raw = synthetic()
            raw[152] = common
            raw[9] = (raw[9] - sum(raw)) % 256
            parsed = tc.decode(raw)
            self.assertEqual([r["wake_claim"] for r in parsed],
                             [False] * 4 + [common >= 2] * 2)

    def test_comparison(self):
        row = tc.decode(synthetic())[0]
        self.assertEqual(tc.compare(row, (1, 13, 4))["number_equal"], True)
        self.assertFalse(tc.compare(row, (1, 12, 4))["number_equal"])
        for spec in [(1, 13, 8), (1, 13, 0xff08), (1, 13, 0xff04)]:
            self.assertFalse(tc.compare(row, spec)["canonical_flags"])
        for spec in [(1, 13, 0), (1, 13, 5), (1, 16, 1), (0, 13, 4), (1, 13, 0x10004)]:
            with self.assertRaises(ValueError):
                tc.compare(row, spec)

    def test_single_bit_corruption(self):
        for bit in range(156 * 8):
            raw = synthetic()
            raw[bit // 8] ^= 1 << (bit % 8)
            with self.assertRaises(ValueError):
                tc.decode(raw)

    def test_generated_tables_against_byte_oracle(self):
        rng = random.Random(8350)
        for _ in range(1024):
            data = synthetic()
            offsets = (48, 56, 64, 72, 136, 144)
            numbers = rng.sample(range(16, 32), 4) + rng.sample(range(32, 1020), 2)
            data[152] = rng.randrange(4)
            expected = []
            for offset, irq in zip(offsets, numbers, strict=True):
                frame = offset >= 136
                flag = rng.randrange(4 if frame else 8)
                data[offset:offset+4] = irq.to_bytes(4, "little")
                data[offset+4] = flag
                wake = data[152] >= 2 if frame else flag >= 4
                expected.append(dict(gsi=irq, frame=frame, wake_claim=wake,
                                     sense=(4, 1, 8, 2)[flag % 4]))
            data[9] = (data[9] - sum(data)) % 256
            self.assertEqual(tc.decode(data), expected)
