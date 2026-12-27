"""Read five pinned Git tree inventories and selected UTF-16LE INF texts only."""
import argparse
from collections import Counter
import csv
from hashlib import sha1
import io
from itertools import product
import json
from pathlib import Path
import re

from tools import boot, interfaces
from tools.reverse_review import ROOT
from tools.ufs import check, verify

PINS = (
    ("adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8", "37869810c24f7918d67af92cd0321a06fc2c61db",
     "a06b181d898badec8f495e9adbac71957a38752eed1803a534baee7116b3f67b"),
    ("395096b33dd58958b3d01fa7c7aa0b01b3c77dc9", "baa97dcc67ffd3e416b82c6163f7718c7ce9cc13",
     "6d54ebea7ddb2218d6029a6956951b8dba9379eec1842a1a43879895cad07206"),
    ("79e90d1a3836fe2477b51089e5c4f2743c7171a2", "6fc4b1acc5146246fdb74aa1350033fb736c8741",
     "3da76509d508a776fb921e798c29e47aa886f5044a63db30e2553f8fc2c5954f"),
    ("f880b920328e50490b070b89284256c44f0d5dfb", "848721a522b999e9877d511fb21472135da7e3a3",
     "bc946d0ddcbc4addfc1550d78b504faf9920a16e80697490e730efe0ab806731"),
    ("b15ff64d04a3b7ba3bc11d554f899c751ccf6435", "a62bc39a5138dab281c8221cd1dc19de1ed9882b",
     "0772bf6e82dabc89499b9ed3d82cc6d6e818e85f27c9c4c9655d2b405e08cbf1"),
)
I2C = "Drivers/SOC/I2C/"
APO = "Extensions/Audio/APO/"
BUS = {
    I2C+"qci2c8350.inf": r"ACPI\QCOM1A10",
    "Drivers/SOC/GPIO/qcgpio8350.inf": r"ACPI\QCOM1A0C",
    "Drivers/SOC/PMIC/GPIO/qcpmicgpio8350.inf": r"ACPI\QCOM1A2D",
    "Drivers/SOC/SPI/qcspi8350.inf": r"ACPI\QCOM1A0E",
    APO+"qcaudminiport_apo8350.inf": r"SWC\VEN_QCOM&DEV_APO_8350",
}


def inventory(data, revision, root):
    check(data["sha"] in (revision, root) and data['truncated'] is False, "tree identity")
    result, seen = {}, set()
    for item in data["tree"]:
        path, oid = item["path"], item["sha"]
        check(re.fullmatch("[a-f0-9]{40}", oid) and not re.search(r"[\x00-\x1f\\]", path)
              and not {"", ".", ".."}.intersection(path.split("/"))
              and path.casefold() not in seen, "path or object")
        seen.add(path.casefold())
        if item["type"] == "tree":
            check(item["mode"] == "040000" and "size" not in item, "directory")
            continue
        check((item["type"], item["mode"]) == ("blob", "100644")
              and type(item["size"]) is int and item["size"] >= 0, "regular blob")
        result[path] = (oid, item["size"])
    return result


def snapshot(folder, revision, root, digest):
    data = json.loads(boot.read(folder, revision+".json"))
    result = inventory(data, revision, root)
    rows = sorted("%s\t%s\t%s\t%s\n" % (x["mode"], x["sha"], x.get("size", "-"), x["path"])
                  for x in data["tree"])
    verify("".join(rows).encode(), digest)
    return result


def rollback(rows):
    # Fixed five observations in order: INF, SYS, resource, CAT.
    check(len(rows) == 5 and rows[2] == rows[3], "intermediate drift")
    a, b, c, _, e = rows
    check(a[0] != b[0] and a[1] != b[1] and b[:2] == c[:2] == e[:2], "base pair")
    r0, r1, r2, r4 = (row[2] for row in (a, b, c, e))
    cats = [row[3] for row in (a, b, c, e)]
    check(r0 == r1 == r4 and r2 != r0 and len(set(cats)) == 4, "resource or catalog")


def identity(rows, candidate):
    """Bit i denotes complete ordered equality with observation i."""
    return sum(1 << i for i, row in enumerate(rows) if tuple(row) == tuple(candidate))


def sections(text):
    result, active = {}, None
    for line in text.upper().splitlines():
        line = line.partition(";")[0].strip()
        if line.startswith("["):
            check(line.endswith("]") and line[1:-1] not in result, "section")
            active = result[line[1:-1]] = []
        elif line and active is not None:
            active.append(line)
    return result


def fields(table, section, key, count):
    entries = [line.partition("=") for line in table.get(section, [])]
    choices = [v for k, sep, v in entries if sep and (key is None or k.strip() == key)]
    check(len(choices) == 1, "directive")
    parts = [s.strip() for s in choices[0].split(",")]
    check(len(parts) == count, "field count")
    return parts


def link(parent, child):
    # Deliberately restricted literal section walk, no substitutions.
    a, b = sections(parent), sections(child)
    suffix = ".NTARM64.10.0...17763"
    install, model = fields(a, "QUALCOMM"+suffix, None, 2)
    check(model == r"AUCD\QCOM1A29", "miniport")
    name, flags, target = fields(a, install+".NTARM64.COMPONENTS", "ADDCOMPONENT", 3)
    check(name and flags == '', "component")
    component, = fields(a, target, "COMPONENTIDS", 1)
    expected = "SWC\\"+component
    check(fields(b, "VERSION", "CLASS", 1) == ["AUDIOPROCESSINGOBJECT"], "class")
    section, actual = fields(b, "APOCOMPONENTS"+suffix, None, 2)
    check(component and actual == expected, "model")
    files, = fields(b, section, "COPYFILES", 1)
    names = b.get(files, [])
    check(len(names) == 1 and re.fullmatch(r"\w+\.DLL", names[0]), "file list")
    return actual, names[0]


def audit(folder):
    trees = [snapshot(folder, *pin) for pin in PINS]
    first, last = trees[0], trees[-1]
    files = ["qci2c8350.inf", "qci2c8350.sys", "BSRC_I2CR.bin", "qci2c8350.cat"]
    observations = [[t[I2C+f][0] for f in files] for t in trees]
    rollback(observations)
    matches = Counter(identity(observations, combo)
                      for combo in product(*(set(col) for col in zip(*observations, strict=True))))
    check(matches == {0: 28, 1: 1, 2: 1, 12: 1, 16: 1}, "tuple drift")
    raw = verify(boot.read(ROOT/"docs/research", "interface-sources.tsv"), interfaces.MANIFEST)
    paths = {row["Path"]: interfaces.MODELS[Path(row["Path"]).stem]
             for row in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t")}
    paths.update({k: [v] for k, v in BUS.items()})
    texts, versions = {}, Counter()
    for path, expected in paths.items():
        data = boot.read(folder, Path(path).name)
        oid = sha1(b"blob %d\0" % len(data) + data).hexdigest()
        check((oid, len(data)) == last[path] and data.startswith(b"\xff\xfe"), "INF identity")
        text = data[2:].decode("utf-16le")
        check(set(expected) <= interfaces.models(text), "selected model")
        versions[tuple(fields(sections(text), "VERSION", "DRIVERVER", 2))] += 1
        texts[Path(path).stem] = text
    child = link(texts["qcaudminiport_Base8350"], texts["qcaudminiport_apo8350"])
    check(child == (BUS[APO+"qcaudminiport_apo8350.inf"], "PROXYAPO.DLL"), "APO link")
    old, new = "Drivers/Audio/AudMiniport/ProxyAPO.dll", APO+"ProxyAPO.dll"
    check(old not in last and new not in first and first[old][0] != last[new][0], "APO drift")
    def inf(tree):
        return {k for k in tree if k.lower().endswith(".inf")}

    changed = {k for k in first.keys() & last.keys() if first[k] != last[k]}
    print("INF counts", len(inf(first)), len(inf(last)), "modified", len(inf(changed)))
    print("Blobs modified, added, removed", len(changed), len(last.keys()-first.keys()),
          len(first.keys()-last.keys()))
    print("Selected models", len(paths), sorted(versions.items()), child)
    print("I2C masks", sorted(matches.items()))
    for row in observations:
        print(*row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    audit(parser.parse_args().folder)
