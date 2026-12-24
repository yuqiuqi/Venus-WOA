import unittest

from tools import storage as s


class Storage(unittest.TestCase):
    def test_intervals(self):
        self.assertEqual(s.intersection(0xffffffff, 1, 0, 1), 0)
        self.assertEqual(s.intersection(0xffffffff, 1, 0xffffffff, 1), 1)
        self.assertEqual(s.intersection(4, 4, 8, 1), 0)
        self.assertEqual(s.intersection(4, 4, 7, 3), 1)
        self.assertEqual(s.intersection(4, 0, 4, 1), -1)
        self.assertEqual(s.intersection(4, 1, 0xffffffff, 2), -1)

    def test_masks(self):
        self.assertEqual(s.matches(0xe0, 0, 0xe0), 1)
        self.assertEqual(s.matches(0xe0, 0x400, 0x4e0), 1)
        self.assertEqual(s.matches(0x4e0, 0x400, 0xe0), 1)
        self.assertEqual(s.matches(0xe0, 0x400, 0x4a0), 0)
        self.assertEqual(s.matches(0xffff, 0xffff, 0), 1)
        for values in [(65536, 0, 0), (0, 65536, 0), (0, 0, 65536)]:
            self.assertEqual(s.matches(*values), -1)

    def test_irq(self):
        self.assertEqual(s.spi(0, 265, 4, 297), 1)
        self.assertEqual(s.spi(0, 265, 4, 265), 0)
        self.assertEqual(s.spi(0, 987, 4, 1019), 1)
        for values in [(1, 0, 4, 32), (0, 988, 4, 1019), (0, 0, 8, 32),
                       (0, 0, 4, 31), (0, 0, 4, 1020)]:
            self.assertEqual(s.spi(*values), -1)

    def test_generated_data(self):
        for invalid in [-1, 2**32, "1", True, "0};"]:
            with self.assertRaises(ValueError):
                s.literal(invalid)
