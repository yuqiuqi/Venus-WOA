"""Independent selector table. No platform or CPU operations."""
from itertools import product
import unittest

from platform_checks.hyp.replay import select, decode


class Timer(unittest.TestCase):
    def test_selection(self):
        for fourth in (26, 28):
            for hyp, available, mask in product((False, True), (False, True), range(16)):
                values = (29, 30, 27, fourth)
                mapped = tuple(v if mask & (1 << i) else None for i, v in enumerate(values))
                if hyp and not available:
                    with self.assertRaises(ValueError):
                        select(mapped, hyp, available)
                    continue
                key = (hyp, available, bool(mask & 4))
                index = {(True, True, True): 3, (True, True, False): 3,
                         (False, True, True): 1, (False, True, False): 1,
                         (False, False, True): 2, (False, False, False): 1}[key]
                self.assertEqual(select(mapped, hyp, available), mapped[index])

    def test_shape(self):
        for bad in [(29, 30, 27), (29, 30, 27, 26, 28), (29, 30, 27, 32),
                    (29, 30, 27, 27), (29, 30, 27, 15), (29, 30, 27, 26.0)]:
            with self.assertRaises(ValueError):
                select(bad, False, True)
        for x, y in ((0, True), (False, 1), (None, False)):
            with self.assertRaises(ValueError):
                select((29, 30, 27, 26), x, y)

    def test_ppi(self):
        words = tuple(v for n in (13, 14, 11, 12) for v in (1, n, 0xff08))
        self.assertEqual(decode(words), (29, 30, 27, 28))
        for i, value in product(range(12), (0, 16, 0xffffffff)):
            if i % 3 == 1 and value == 0:
                self.assertEqual(decode(words[:i] + (0,) + words[i+1:])[i//3], 16)
                continue
            with self.assertRaises(ValueError):
                decode(words[:i] + (value,) + words[i+1:])
        for extra in [words[:-1], words + (1, 10, 0xff08)]:
            with self.assertRaises(ValueError):
                decode(extra)
