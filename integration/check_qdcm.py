"""Synthetic declaration and placement tests without Windows or payloads."""
from itertools import product
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from integration import qdcm as q
from tools.reverse_review import mutant


class Placement(unittest.TestCase):
    def test_rules(self):
        for mask in product((False, True), repeat=3):
            row = ("src", "item", "10" if mask[0] else "13",
                   "other" if mask[1] else "SRC", "name" if mask[2] else "Item")
            self.assertEqual(q.constraints(row), mask)

    def test_targets(self):
        a = ("a", "item", "10", "sys", "file")
        for different in [("11", "SYS", "File"), ("10", "", "File"), ("10", "SYS", "x")]:
            q.distinct([a, ("b", "second", *different)])
        with self.assertRaises(ValueError):
            q.distinct([a, ("b", "second", "10", "SYS", "File")])

    def test_components(self):
        d = {"link": ["componentids = test"]}
        for s in ("one", "two", "three"):
            d[s+".nt.components"] = ["addcomponent = lib,,link"]
        def run():
            q.components(d, ["one", "two", "three"], "lib", "link", r"swc\test")
        run()
        for key, wrong in [("link", "componentids = swc\\test"),
                           ("two.nt.components", "addcomponent=lib,1,link"),
                           ("three.nt.components", "addcomponent=lib,,bad")]:
            with self.assertRaises(ValueError), patch.dict(d, {key: [wrong]}):
                run()
        del d["one.nt.components"]
        with self.assertRaises(ValueError):
            run()

    def test_copy(self):
        d = {"sourcedisksfiles": [r"y = 1, \arch"], "destinationdirs": [r"lib=10, \other"],
             "lib": ["x,y,,"]}
        self.assertEqual(q.copy(d, "lib", "arch", "y", "x"), ("arch", "y", "10", "other", "x"))
        for section, value in [("lib", ["x,y,,1"]), ("lib", ["y,x,,"]),
                               ("sourcedisksfiles", [r"y=1,\bad"]), ("destinationdirs", []),
                               ("destinationdirs", ["lib=10", "lib=11"])]:
            with self.assertRaises(ValueError), patch.dict(d, {section: value}):
                q.copy(d, "lib", "arch", "y", "x")

    def test_transition(self):
        q.transition([1, 1, 1, 2, 2], 3)
        for wrong in [[1]*5, [1, 1, 2, 2, 2], [1, 1, 1, 2, 3], [1, 1, 1, 2, 1]]:
            with self.assertRaises(ValueError):
                q.transition(wrong, 3)

    def test_mutants(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"qdcm.py"
            original = Path(q.__file__).read_bytes()
            target.write_bytes(original)
            for function, before, after, test in [
                ("constraints", 'root != "13"', "False", self.test_rules),
                ("constraints", "src.lower() != folder.lower()", "False", self.test_rules),
                ("constraints", "name.lower() != dest.lower()", "False", self.test_rules),
                ("distinct", "folder.lower(), dest.lower()", "folder.lower(), dest", self.test_targets),
                ("components", "for base in bases:", "for base in bases[:1]:", self.test_components),
                ("components", "actual == child", "True", self.test_components),
                ("copy", "source == expected", "True", self.test_copy),
                ("transition", "values == expected", "True", self.test_transition),
            ]:
                with mutant(target, before, after):
                    with patch.object(q, function, run_path(str(target))[function]):
                        with self.assertRaises(AssertionError):
                            test()
            self.assertEqual(original, target.read_bytes())
