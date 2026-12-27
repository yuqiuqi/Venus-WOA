"""Negative comparisons for the private archive build."""
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from integration import library as lib
from tools.reverse_review import mutant


class Library(unittest.TestCase):
    def test_members(self):
        expected = {"a.obj": b"one", "b.obj": b"two"}
        for names, raw in [
            (["a.obj"], [b"one"]), (["a.obj", "a.obj"], [b"one", b"one"]),
            (["b.obj", "a.obj"], [b"one", b"two"]), (list(expected), [b"onet", b"wo"]),
            (list(expected), [b"one", b"tw"]), (list(expected), [b"one", b"Two"]),
        ]:
            with self.assertRaises(ValueError):
                lib.members(expected, names, raw)
        lib.members(expected, list(expected), [b"one", b"two"])

    def test_index(self):
        expected = {"one": "a.obj", "two": "b.obj"}
        good = "Archive map\none in a.obj\ntwo in b.obj\n\nlisting"
        lib.index(expected, good)
        for bad in (good.replace("one", "two"), good.replace("a.obj", "b.obj"),
                    good.replace("one in a.obj\n", ""), good.replace("two", "extra"),
                    good.replace("map", "table"), good.replace("two", "one in a.obj\ntwo")):
            with self.assertRaises(ValueError):
                lib.index(expected, bad)

    def test_definitions(self):
        names = ["venus_camera_diff"]
        good = "00000000 T venus_camera_diff\n" + "".join(
            "00000000 R "+s+"\n" for s in lib.READONLY["camera.obj"])
        lib.definitions("camera.obj", names, good)
        for bad in (good.replace(" R ", " T "), good.replace(" T ", " R "),
                    good.replace("__xmm", "other"), good+"00000001 D extra\n",
                    good.replace("00000000", "00"), good+good, ""):
            with self.assertRaises(ValueError):
                lib.definitions("camera.obj", names, bad)

    def test_mutations(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)/"library.py"
            original = Path(lib.__file__).read_bytes()
            source.write_bytes(original)
            for old, new, test in [
                ("names == list(expected)", "True", self.test_members),
                ("raw == list(expected.values())", "True", self.test_members),
                ("header.splitlines() ==", "header.splitlines() !=", self.test_index),
                ("sorted(line[9:] for line in lines) == sorted(expected)", "True", self.test_definitions),
                ("check(sep and header.splitlines() == [\"Archive map\", *expected]", "check(True", self.test_index),
            ]:
                with mutant(source, old, new):
                    changed = run_path(str(source))
                    name = test.__name__.removeprefix("test_")
                    with patch.object(lib, name, changed[name]):
                        if "!=" in new:
                            with self.assertRaisesRegex(ValueError, "archive map"):
                                test()
                        else:
                            with self.assertRaisesRegex(AssertionError, "ValueError not raised"):
                                test()
            self.assertEqual(source.read_bytes(), original)

    def test_stale(self):
        with TemporaryDirectory() as tmp:
            stale = Path(tmp)/lib.LIB
            stale.write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "nonempty"):
                lib.build(Path(tmp))
            self.assertEqual(stale.read_bytes(), b"stale")

    def test_dependency(self):
        data = lib.inputs()
        objects = data["objects"]
        order, external = lib.req.resolve(objects, ["delivery"])
        self.assertEqual(order, ["finger", "contact_frame", "touch_packet", "delivery"])
        self.assertEqual(external, list(lib.req.RUNTIME))
        self.assertEqual(lib.req.resolve(objects, ["drain"]), (["model", "drain"], []))
        self.assertEqual(len(data["rows"]), 68)
        self.assertEqual(len(objects), 76)
        self.assertIn("delivery", data["rows"]["V04"]["order"])
        self.assertIn("drain", data["rows"]["P01"]["order"])
        del objects["contact_frame"]
        with self.assertRaisesRegex(ValueError, "missing symbol"):
            lib.req.resolve(objects, ["delivery"])


if __name__ == "__main__":
    unittest.main()
