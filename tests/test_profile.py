import unittest

from tools.profile import window, slices


class ProfileTests(unittest.TestCase):
    def test_range(self):
        self.assertEqual(window((10, 3), (10, 5)), 2)
        self.assertEqual(window((10, 5), (10, 3)), -2)
        self.assertEqual(window((0xffffffff, 1), (0xffffffff, 1)), 0)

    def test_bad_ranges(self):
        for region in [(10, 0), (9, 1), (10, -1), (10, 2**32)]:
            with self.assertRaises(ValueError):
                window((10, 3), region)

    def test_dsc(self):
        self.assertEqual(slices(1440, 3200, 720, 50, 2), (2, 64))
        for args in [(0, 50, 2), (720, 51, 2), (721, 50, 2),
                     (720, 50, 0), (720, 50, 3), (720, -50, 2)]:
            with self.assertRaises(ValueError):
                slices(1440, 3200, *args)

    def test_missing_device(self):
        from tools.profile import asl
        for text in ["", "Device (GPU0) {", "Device (GPU0) {} Device (GPU0) {}"]:
            with self.assertRaises(ValueError):
                asl(text)
