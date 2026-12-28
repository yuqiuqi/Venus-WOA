import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from validation.links import replay as r


class LinkTests(unittest.TestCase):
    def test_names(self):
        r.names(["display_extent", "gicc_extent"])
        for pair in (["extent", "extent"], ["Extent", "extent"], ["ok", "../alias"]):
            with self.assertRaises(ValueError):
                r.names(pair)

    def test_inputs(self):
        with TemporaryDirectory() as tmp:
            items, rows = r.stage(Path(tmp))
        self.assertEqual(len(rows), 68)
        self.assertEqual(sum(len(x["symbols"]) for x in items.values()), 99)
        self.assertEqual([k for k, row in rows.items() if row["optional"]], ["P04"])
        self.assertEqual(r.closure(items, ["routes"]), (["storage", "routes"], []))
        self.assertEqual(r.closure(items, ["display_extent"]),
                         (["coverage", "display_extent"], ["display_extent"]))
        self.assertEqual(r.closure(items, ["delivery"])[1],
                         ["contact_frame", "touch_packet", "delivery"])
        print("91 helper objects, 99 functions, 68 rows, P04 optional")

    def test_graph(self):
        items = {"a": dict(symbols=["a"], needs=["b"]),
                 "b": dict(symbols=["b"], needs=list(r.RUNTIME))}
        self.assertEqual(r.closure(items, ["a"]), (["b", "a"], ["b"]))
        for needs in (["a"], ["absent"]):
            items["b"]["needs"] = needs
            with self.assertRaises(ValueError):
                r.closure(items, ["a"])

    def test_failure(self):
        msg = "\n\n".join("lld-link: error: undefined symbol: "+s+
                          "\n>>> referenced by a.obj:(venus_a)" for s in r.RUNTIME)
        self.assertEqual(r.failure(msg), list(r.RUNTIME))
        for bad in ("", msg.replace("cookie", "unknown"), msg+msg, msg+"\nextra",
                    msg+"\nlld-link: error: other", msg.split("\n\n")[0]):
            with self.assertRaises(ValueError):
                r.failure(bad)

    def test_image(self):
        info = "\n".join([*r.HEADER, "Export {", "  Name: test", "}"])
        r.exports(info, ["test"])
        for bad in (info.replace("Name: test", "Name: other"),
                    info.replace("0x0", "0x1"), info+"\nImport {",
                    info+"\nExport {\nName: test\n}"):
            with self.assertRaises(ValueError):
                r.exports(bad, ["test"])


if __name__ == "__main__":
    unittest.main()
