"""Snapshot discipline for offline evidence."""
import copy
import unittest

from tools import ledger


class Ledger(unittest.TestCase):
    def setUp(self):
        self.matrix, self.rows = ledger.load()
        self.assertEqual(len(self.rows), 68)

    def test_snapshot(self):
        ledger.validate(self.matrix, self.rows)

    def test_unsupported_promotions(self):
        for key in ("Compile", "Virtual", "WindowsRuntime", "Physical", "Static"):
            bad = copy.deepcopy(self.rows)
            bad[0][key] = "PASS"
            with self.subTest(key=key), self.assertRaises(ValueError):
                ledger.validate(self.matrix, bad)

    def test_missing_duplicate_reordered(self):
        for rows in (self.rows[:-1], self.rows + [self.rows[0]], list(reversed(self.rows)),
                     self.rows[:-1] + [self.rows[0]]):
            with self.assertRaises(ValueError):
                ledger.validate(self.matrix, rows)

    def test_no_score_changes(self):
        for key in ("Physical status", "Feasibility index (not probability)", "Capability", "Target"):
            matrix = copy.deepcopy(self.matrix)
            matrix[0][key] = "changed"
            with self.assertRaises(ValueError):
                ledger.validate(matrix, self.rows)

    def test_no_unbacked_claims(self):
        for key, value in [("Report", "../untrusted"), ("NextEvidence", " "),
                           ("Blocker", ""), ("ID", "A00"), ("Capability", "modified"),
                           ("Static", "BASELINE")]:
            rows = copy.deepcopy(self.rows)
            rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                ledger.validate(self.matrix, rows)

    def test_incomplete_replay(self):
        with self.assertRaises(ValueError):
            ledger.replay(ledger.ROOT / "tests")

    def test_altered_receipt(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path

        with TemporaryDirectory() as directory:
            sample = Path(directory) / "ufs.json"
            sample.write_text('{"tier":"static","physical":"NOT_TESTED"}')
            with self.assertRaisesRegex(ValueError, "expected SHA-256"):
                ledger.replay(sample.parent)
