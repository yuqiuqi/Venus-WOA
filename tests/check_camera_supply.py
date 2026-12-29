"""Synthetic named-supply tests. All numbers here are arbitrary test data."""
import unittest
from struct import pack

from validation import camera_supply as audit


def word(value):
    return pack(">I", value)


def fixture():
    node = {"regulator-names": b"cam_vaf\0cam_vio\0",
            "rgltr-min-voltage": word(11) + word(21),
            "rgltr-max-voltage": word(13) + word(22),
            "cam_vaf-supply": word(4), "cam_vio-supply": word(5)}
    return node, {4: "/i/l7", 5: "/i/l5"}, {"/i/l7": (11, 13), "/i/l5": (20, 22)}


class TestSupply(unittest.TestCase):
    def test_order(self):
        node, refs, rails = fixture()
        self.assertEqual(audit.edges(node, refs, rails),
                         {"cam_vaf": ("/i/l7", 11, 13), "cam_vio": ("/i/l5", 21, 22)})

    def test_invalid(self):
        for key, value in (
                ("regulator-names", b"cam_vaf\0cam_vaf\0"),
                ("regulator-names", b"cam_vaf\0cam_vio"),
                ("regulator-names", b"cam_vaf\0\0"),
                ("rgltr-min-voltage", word(11)),
                ("rgltr-max-voltage", word(13) + word(22) + word(23)),
                ("rgltr-min-voltage", word(10) + word(21)),
                ("rgltr-max-voltage", word(14) + word(22)),
                ("rgltr-min-voltage", word(13) + word(23)),
                ("cam_vio-supply", word(5) * 2),
                ("cam_vaf-supply", word(99)),
                ("cam_vaf-supply", word(5)),
                ("extra-supply", word(5))):
            node, refs, rails = fixture()
            node[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                audit.edges(node, refs, rails)

    def test_wrong_instance(self):
        node, refs, rails = fixture()
        refs[4] = "/j/l7"
        self.assertRaises(ValueError, audit.edges, node, refs, rails, ("/j/",))

    def test_reversed_range(self):
        node, refs, rails = fixture()
        node["rgltr-min-voltage"] = word(13) + word(21)
        node["rgltr-max-voltage"] = word(12) + word(22)
        self.assertRaises(ValueError, audit.edges, node, refs, rails)


if __name__ == "__main__":
    import os
    import subprocess
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    original = Path(audit.__file__).read_bytes()
    with TemporaryDirectory() as folder:
        work = Path(folder)
        (work/"validation").mkdir()
        (work/"validation/__init__.py").write_bytes(b"")
        target = work/"validation/camera_supply.py"
        test = work/"probe.py"
        test.write_bytes(Path(__file__).read_bytes())

        def exercise(data, expected):
            target.write_bytes(data)
            result = subprocess.run([sys.executable, "-B", "-m", "unittest", "probe"],
                                    cwd=work, timeout=30, text=True, capture_output=True,
                                    env=dict(os.environ, PYTHONPATH=str(Path(audit.__file__).parents[1])))
            if (result.returncode != expected or "Ran 4 tests" not in result.stderr
                    or (expected and ("FAIL:" not in result.stderr or "ERROR:" in result.stderr))):
                raise RuntimeError(result.stderr)

        exercise(original, 0)
        for old, new in (
            (b"minimum <= lo", b"0 <= lo"),
            (b"hi <= maximum", b"hi <= maximum+1"),
            (b"lo <= hi", b"lo and hi"),
            (b"not path.startswith(excluded)", b"True"),
            (b"strict=True):\n        path", b"strict=False):\n        path"),
        ):
            if original.count(old) != 1:
                raise RuntimeError("ambiguous mutation")
            exercise(original.replace(old, new), 1)
            print("killed", old.decode())
        exercise(original, 0)
        if Path(audit.__file__).read_bytes() != original:
            raise RuntimeError("source drift")
