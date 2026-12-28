"""Offline source checks for the first diagnostic boundary."""
from unittest import TestCase

from validation.preboot.audit import envelope, exposure, inventory


class Boot(TestCase):
    def test_source_manifest(self):
        self.assertEqual(len(inventory()), 18)

    def test_container(self):
        self.assertEqual(envelope(12, 4, 8, 8), (4, 0))
        top = 2**64 - 1
        self.assertEqual(envelope(top, 1, top, 1), (0, 0))
        for args in ((top, 1, top, 2), (7, 1, 8, 8), (12, 5, 8, 8), (12, 0, 8, 8),
                     (12, 1, 8, 0), (False, 1, 0, 1), (1, 1, -1, 4),
                     (2**64-1, 2, 0, 2**64), (1, 2, 0, 2**64+1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                envelope(*args)

    def test_registration(self):
        # Independent rows for missing and existing log directory.
        expected = {
            ("disabled", False): ("policy exit", "policy exit"),
            ("disabled", True): ("policy exit", "policy exit"),
            ("enabled", False): ("no directory", "file operations possible"),
            ("enabled", True): ("creation possible", "file operations possible"),
            ("error", False): ("no directory", "file operations possible"),
            ("error", True): ("creation possible", "file operations possible"),
        }
        for (policy, force), pair in expected.items():
            self.assertEqual(tuple(exposure(policy, force, d) for d in (False, True)), pair)
        for state in (("unknown", True, False), ("disabled", None, False),
                      ("enabled", 1, True), ("error", False, None)):
            with self.assertRaises(ValueError):
                exposure(*state)
