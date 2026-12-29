"""Independent tiny dual-index fixture, LLD transcript faults and disposable mutants."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from struct import pack
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.reverse_review import mutant
from validation.links import members as m


def part(name, data):
    return name.ljust(16) + bytes(32) + str(len(data)).encode().ljust(10) + b"`\n" + data + b"\n"*(len(data)%2)


class Members(unittest.TestCase):
    def test_tables(self):
        # Different symbol orders. Offsets include both index headers and bodies.
        one = pack(">III", 2, 168, 232) + b"z\0a\0"
        two = pack("<IIIIHH", 2, 168, 232, 2, 2, 1) + b"a\0z\0"
        obj = b"\x64\xaaXY"
        data = b"!<arch>\n" + part(b"/", one) + part(b"/", two) + part(b"a.obj/", obj) + part(b"b.obj/", obj)
        expected = {"z": "a.obj", "a": "b.obj"}
        hashes = {name: sha256(obj).hexdigest() for name in expected.values()}
        self.assertEqual(m.tables(data, hashes, expected), {"a.obj": 168, "b.obj": 232})
        for i in (0, 8, 56, 67, 71, 75, 80, 82, 84, 144, 148, 152, 156, 160, 162, 164, 167, 168, 228, 231):
            bad = bytearray(data)
            bad[i] ^= 1
            with self.assertRaises(ValueError):
                m.tables(bytes(bad), hashes, expected)
        for bad in [data[:-1], data+b"\0", data[:100], data[:68]+bytes(4)+data[72:]]:
            with self.assertRaises(ValueError):
                m.tables(bad, hashes, expected)

    def test_trace(self):
        good = ("lld-link: Reading venus.lib\nlld-link: Reading venus.lib(a.obj)\n"
                "lld-link: Loaded venus.lib(a.obj) for venus_a\nlld-link: ICF needed 2 iterations\n")
        owners = {"venus_a": "a.obj", "venus_b": "a.obj"}
        self.assertEqual(m.trace(good, "venus_a", owners, {"a.obj"}, {}, {}), [("a.obj", "venus_a")])
        for bad in ("", good+good, good.replace("venus_a", "venus_b"), good.replace("a.obj", "b.obj"),
                    good.replace("2 iterations", "error"), good.replace("Reading venus.lib(a.obj)", "ignored")):
            with self.assertRaises(ValueError):
                m.trace(bad, "venus_a", owners, {"a.obj"}, {}, {})
        with self.assertRaises(ValueError):
            m.trace(good, "venus_a", owners, {"a.obj", "b.obj"}, {}, {})

    def test_map(self):
        text = (" Preferred load address is 0000000180000000\n"
                " Address Publics by Value Rva+Base Lib:Object\n"
                " 0001:00000000 venus_a 0000000180001000 venus:a.obj\n"
                " entry point at 0000:00000000\n Static symbols\n")
        expected = {"venus_a": "a.obj"}
        m.mapping(text, expected, "venus_a", 0x180001000)
        for bad in [text.replace("a.obj", "b.obj"), text.replace("1000", "1001"),
                    text.replace("venus_a", "venus_b"), text.replace("entry point", "other"),
                    text.replace("0001:", "0001:00000000 venus_a 0000000180001000 venus:a.obj\n0001:")]:
            with self.assertRaises(ValueError):
                m.mapping(bad, expected, "venus_a", 0x180001000)


    def test_blocked(self):
        loads = ("lld-link: Reading venus.lib\nlld-link: Reading venus.lib(a.obj)\n"
                 "lld-link: Loaded venus.lib(a.obj) for venus_a\nlld-link: Reading venus.lib(b.obj)\n"
                 "lld-link: Loaded venus.lib(b.obj) for venus_b\n")
        ref = ">>> referenced by venus.lib(b.obj):(venus_b)"
        cookie = "lld-link: error: undefined symbol: __security_cookie\n" + ref
        check = "lld-link: error: undefined symbol: __security_check_cookie\n" + ref
        good = loads + cookie + "\n\n" + check
        args = ("venus_a", {"venus_a": "a.obj", "venus_b": "b.obj", "venus_c": "b.obj"},
                {"a.obj", "b.obj"}, {"b.obj"},
                {"a.obj": ["venus_b"], "b.obj": ["__security_check_cookie", "__security_cookie"]})
        self.assertEqual(len(m.trace(good, *args)), 2)
        for bad in (loads+cookie, good.replace(check, cookie), good.replace(ref, ">>> referenced 1 more times"),
                    good.replace(ref, ">>> referenced by b.obj:(venus_b)"),
                    good.replace("for venus_b", "for venus_c"), good.replace("(venus_b)", "(venus_a)"),
                    good.replace("__security_cookie", "unexpected"), good+"\n\n"+cookie):
            with self.assertRaises(ValueError):
                m.trace(bad, *args)

    def test_mutations(self):
        original = Path(m.__file__).read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"members.py"
            path.write_bytes(original)
            for name, test, before in (
                    ("tables", self.test_tables, "number(first[4+i*4:8+i*4], False) == offsets[owner]"),
                    ("tables", self.test_tables, "1 <= slot <= n and members[slot-1] == owners[symbol]"),
                    ("trace", self.test_trace, "loads[0][1] == root"),
                    ("trace", self.test_blocked, "any(hit[2] in needs[name] for name, _ in loads)"),
                    ("trace", self.test_blocked, "sorted(errors) == list(replay.RUNTIME)"),
                    ("mapping", self.test_map, "int(hit[2], 16) == address"),
                    ("mapping", self.test_map, "found == expected")):
                with mutant(path, before, "True"):
                    with patch.object(m, name, run_path(str(path))[name]):
                        with self.assertRaisesRegex(AssertionError, "ValueError not raised"):
                            test()
            self.assertEqual(path.read_bytes(), original)
