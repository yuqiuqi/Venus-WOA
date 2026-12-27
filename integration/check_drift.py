"""Synthetic dependency and provenance checks, no driver payloads."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from integration import drift
from tools.reverse_review import mutant

PARENT = r"""[QUALCOMM.NTARM64.10.0...17763]
%Device% = Main, AUCD\QCOM1A29
[Main.NTARM64.Components]
AddComponent = Test,, Link
[Link]
ComponentIDs = Example
"""
CHILD = r"""[Version]
Class = AudioProcessingObject
[ApoComponents.NTARM64.10.0...17763]
%Device% = Child, SWC\Example
[Child]
CopyFiles = Files
[Files]
Sample.dll
"""


class Drift(unittest.TestCase):
    def test_link(self):
        self.assertEqual(drift.link(PARENT, CHILD), ("SWC\\EXAMPLE", "SAMPLE.DLL"))
        for key, value in [("AUCD", "ACPI"), ("ARM64", "AMD64"), ("Main,", "Wrong,"),
                           (",, Link", ",1, Link"), ("Example", "Example,Other"),
                           ("[Link]", "[Link]\n[LINK]"), ("ComponentIDs", ";ComponentIDs")]:
            with self.assertRaises(ValueError):
                drift.link(PARENT.replace(key, value), CHILD)
        for key, value in [("Example", "Wrong"), ("17763", "17764"), ("SWC", "ACPI"),
                           ("Child,", "Missing,"), ("AudioProcessingObject", "Media"),
                           ("Files = Files", "Files = Other"), ("Sample", "../Sample"),
                           ("Sample.dll", "A.dll\nB.dll")]:
            with self.assertRaises(ValueError):
                drift.link(PARENT, CHILD.replace(key, value))

    def test_sequence(self):
        values = [("a", "b", "c", "d"), ("A", "B", "c", "D"), ("A", "B", "C", "E"),
                  ("A", "B", "C", "E"), ("A", "B", "c", "F")]
        drift.rollback(values)
        for i, row in enumerate(values):
            for j in range(4):
                bad = list(values)
                bad[i] = row[:j] + ("?",) + row[j+1:]
                if (i, j) not in ((0, 0), (0, 1), (0, 3), (1, 3), (4, 3)):
                    with self.assertRaises(ValueError):
                        drift.rollback(bad)
        for i, j in [(0, 1), (1, 2), (2, 4), (0, 4)]:
            bad = list(values)
            bad[i] = (*bad[i][:3], values[j][3])
            if i == 2:
                bad[3] = bad[2]
            with self.assertRaises(ValueError):
                drift.rollback(bad)

    def test_identity(self):
        rows = [("a", "b", "c", "d"), ("A", "B", "c", "D"), ("A", "B", "C", "E"),
                ("A", "B", "C", "E"), ("A", "B", "c", "F")]
        from itertools import product
        for i, candidate in enumerate(product("aA", "bB", "cC", "dDEF")):
            expected = {0: 1, 25: 2, 30: 12, 27: 16}.get(i, 0)
            self.assertEqual(drift.identity(rows, candidate), expected)
        for bad in [(), rows[0][:-1], (*rows[0], "x"), ("a", "b", "c", "?")]:
            self.assertEqual(drift.identity(rows, bad), 0)

    def test_tree(self):
        row = dict(type="blob", mode="100644", size=3, path="A.inf", sha="a"*40)
        data = dict(sha="b"*40, truncated=False, tree=[row])
        self.assertEqual(drift.inventory(data, "b"*40, "c"*40), {"A.inf": ("a"*40, 3)})
        self.assertEqual(drift.inventory(dict(data, sha="c"*40), "b"*40, "c"*40),
                         {"A.inf": ("a"*40, 3)})
        for bad in [dict(data, truncated=True), dict(data, sha="a"*40),
                    dict(data, tree=[row, row]), dict(data, tree=[row, dict(row, path="a.inf")])]:
            with self.assertRaises(ValueError):
                drift.inventory(bad, "b"*40, "c"*40)
        for change in [dict(mode="120000"), dict(path="../a"), dict(sha="f"*39),
                       dict(size=-1), dict(size=True), dict(type="commit")]:
            with self.assertRaises(ValueError):
                drift.inventory(dict(data, tree=[dict(row, **change)]), "b"*40, "c"*40)

    def test_mutations(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"drift.py"
            original = Path(drift.__file__).read_bytes()
            target.write_bytes(original)
            for name, before, after, test in [
                ("link", "actual == expected", "True", self.test_link),
                ("link", "flags == ''", "True", self.test_link),
                ("rollback", "r0 == r1 == r4", "r0 == r1", self.test_sequence),
                ("rollback", "len(set(cats)) == 4", "True", self.test_sequence),
                ("identity", "tuple(row) == tuple(candidate)", "tuple(row)[:3] == tuple(candidate)[:3]", self.test_identity),
                ("inventory", 'data["sha"] in (revision, root)', 'True', self.test_tree),
                ("inventory", "data['truncated'] is False", "True", self.test_tree),
                ("inventory", "path.casefold() not in seen", "True", self.test_tree),
            ]:
                with mutant(target, before, after):
                    with patch.object(drift, name, run_path(str(target))[name]):
                        with self.assertRaises(AssertionError):
                            test()
            self.assertEqual(target.read_bytes(), original)
