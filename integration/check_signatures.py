"""Offline inventory consistency tests. No linker or hardware."""
from copy import deepcopy
import unittest

from integration import signatures as api


class Index(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = api.index()

    def test_index(self):
        data = self.data
        self.assertEqual(len(data["objects"]), 65)
        self.assertEqual(len(data["features"]), 68)
        self.assertEqual(sum(bool(x["helpers"]) for x in data["features"]), 53)
        self.assertEqual([x["ID"] for x in data["features"] if x["optional"]], ["P04"])
        self.assertEqual(data["objects"]["presence"]["symbols"], ["venus_presence"])
        self.assertEqual(data["objects"]["capture"]["features"], ["C07", "V08"])
        self.assertEqual(len(data["objects"]["storage"]["symbols"]), 3)

    def test_states(self):
        for field in ("Compile", "Virtual", "WindowsRuntime", "Physical", "optional"):
            data = deepcopy(self.data)
            data["features"][0][field] = "PASS"
            with self.assertRaises(ValueError):
                api.validate(data)

    def test_broken_links(self):
        for key, value in (("symbols", ["venus_tag_history"]), ("features", ["A01"]),
                           ("source", "tools/unknown.c"), ("features", ["P01", "P01", "P10"])):
            data = deepcopy(self.data)
            data["objects"]["presence"][key] = value
            with self.assertRaises(ValueError):
                api.validate(data)
        data = deepcopy(self.data)
        data["features"][0]["helpers"].append("unknown")
        with self.assertRaises(ValueError):
            api.validate(data)
