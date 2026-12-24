import unittest

from tools.reservation import partition, footprint


class ReservationTests(unittest.TestCase):
    def test_partition(self):
        partition((10, 12), (10, 7), (17, 5))
        for tail in [(16, 6), (18, 4), (17, 6), (17, 4), (17, 0)]:
            with self.assertRaises(ValueError):
                partition((10, 12), (10, 7), tail)

    def test_bad_base_or_wrap(self):
        for base in (-1, 2**64-1):
            with self.assertRaises(ValueError):
                partition((base, 2), (base, 1), (base+1, 1))
        with self.assertRaises(ValueError):
            partition((1, 5), (0, 4), (4, 2))

    def test_double_buffer_boundary(self):
        self.assertEqual(footprint(35 << 20, 1440, 3200, 1440), (18432000, -163840))
        self.assertEqual(footprint(36 << 20, 1440, 3200, 1440), (18432000, 884736))
        self.assertEqual(footprint(64, 3, 2, 4), (32, 0))

    def test_invalid_geometry(self):
        for args in [(0, 3, 2, 4), (1, 0, 2, 4), (1, 3, 0, 4), (1, 3, 2, 2),
                     (2**64, 1, 1, 1), (16, 1, 1, 2**32)]:
            with self.assertRaises(ValueError):
                footprint(*args)
