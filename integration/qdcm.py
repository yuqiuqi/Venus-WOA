"""Trace pinned graphics component edges and declared copy locations only."""
import argparse
from hashlib import sha1
from pathlib import Path

from integration.drift import PINS, snapshot
from platform_checks.gpu_models import audit as gpu
from platform_checks.gps.gps import sections, fields
from tools import boot
from tools.ufs import check, verify

DX = "Drivers/Graphics/DXKM/"
EXT = "Extensions/Graphics/DXKM/MTP/"
LIB = "Drivers/Graphics/QDCM/"
CHILD = r"swc\ven_qcom&dev_1a36&swc_qdcm8350"
VERSIONS = {
    0: ("ntarm64.10.0...16299", "11/23/2021", "1.0.3360.7700",
        "f3ec67ca455ceed4996a7e6c048971f7a3afd6f5e4f31349483ce5ea9bbfd339"),
    4: ("ntarm64", "12/15/2025", "1.0.4498.4500",
        "b1075973cd908032f79b65d761655fe054dcb7398913f1cc0973e6a1e4ac93b6")
}
TARGETS = {"ARM64": ("11", ""), "arm": ("10", "sysarm32"),
           "Win32": ("10", "syswow64"), "x64": ("10", "")}


def constraints(row):
    """Three independent mismatches against run-from-Driver-Store rules."""
    src, name, root, folder, dest = row
    return root != "13", src.lower() != folder.lower(), name.lower() != dest.lower()


def distinct(rows):
    targets = {(root, folder.lower(), dest.lower()) for _, _, root, folder, dest in rows}
    check(len(targets) == len(rows), "same declared destination")


def components(data, bases, label, link, child):
    for base in bases:
        rows = data.get(base+".nt.components", [])
        check(len(rows) == 1 and rows[0].replace(" ", "") == "addcomponent="+label+",,"+link,
              "component reference")
    actual = "swc\\" + fields(data, link, "componentids")[0]
    check(actual == child and len(fields(data, link, "componentids")) == 1, "child ID")


def copy(data, group, arch, name, dest):
    rows = data.get(group, [])
    check(len(rows) == 1 and [v.strip() for v in rows[0].split(",")] == [dest, name, "", ""],
          "copy fields")
    source = fields(data, "sourcedisksfiles", name)
    expected = ["1", "\\"+arch]
    check(source == expected, "source")
    target = fields(data, "destinationdirs", group)
    check(len(target) == 1 or (len(target) == 2 and target[1].startswith("\\")), "target")
    return source[1][1:], name, target[0], target[1][1:] if len(target) == 2 else "", dest


def inspect(data, tag, date, version):
    check(fields(data, "version", "class") == ["softwarecomponent"]
          and fields(data, "version", "driverver") == [date, version]
          and fields(data, "version", "catalogfile") == ["qdcmlib.cat"]
          and fields(data, "manufacturer", "%qualcomm%") == ["qualcomm", tag]
          and fields(data, "qualcomm."+tag, "%qdcm_lib.devicedesc%") == ["qdcm_libinstall", CHILD],
          "child model")
    groups = ["qdcm_libcopyfiles."+a.lower() for a in TARGETS]
    check(fields(data, "qdcm_libinstall.nt", "copyfiles") == groups, "copy groups")
    rows = []
    for group, arch in zip(groups, TARGETS):
        a = arch.lower()
        row = copy(data, group, a, "qdcmlib."+a+".dll", "qdcmlib.dll")
        check(row[2:4] == TARGETS[arch] and all(constraints(row)), "placement")
        rows.append(row)
    distinct(rows)
    return rows


def transition(values, step):
    expected = [values[0]]*5
    if step:
        check(values[step] != values[0], "missing change")
        expected[step:] = [values[step]]*(5-step)
    check(values == expected, "unexpected history")


def read(folder, name, digest, identity):
    raw = verify(boot.read(folder, name), digest)
    oid = sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    check((oid, len(raw)) == identity and raw.startswith(b"\xff\xfe"), "tree link")
    return raw[2:].decode("utf-16le")


def audit(trees, graphics, children):
    history = [snapshot(trees, *p) for p in PINS]
    def track(path, step):
        values = [tree[path] for tree in history]
        transition(values, step)
        print(path, *(v[0] for v in values))
        return values

    texts = []
    for name in ("qcdx8350.inf", "qcdx_ffu8350.inf", "qcdxext_mtp8350.inf"):
        ids = track((EXT if "ext" in name else DX)+name, 0)
        texts.append(read(graphics, name, gpu.PINS[name], ids[0]))
    base, ffu, extension = texts
    masked = gpu.display(base)[0]
    check(masked == [0x1800, 0x1804, 0x1805, 0x1807], "revision projection")
    gpu.display(ffu, True)
    gpu.extra(extension)
    for text in (ffu, extension):
        check(not any(line.partition("=")[0].strip() == "addcomponent"
                      for rows in sections(text).values() for line in rows), "other parent")
    data = sections(base)
    generic, revisions = gpu.index(gpu.read_models(data))
    components(data, sorted({generic, *revisions.values()}), "qdcmlibrary", "qdcmlib_inst", CHILD)
    for suffix in ("", "_54", "_71"):
        track(DX+"qcdxkmbase8350"+suffix+".bin", 0 if suffix else 3)
    track(EXT+"qcdxkmext8350_MTP.bin", 3)
    ids = track(LIB+"qdcmlib8350.inf", 1)
    track(LIB+"qdcmlib.cat", 1)
    for arch in TARGETS:
        track(LIB+arch+"/qdcmlib."+arch+".dll", 1)
    for i, (tag, date, version, digest) in VERSIONS.items():
        text = read(children, PINS[i][0]+".inf", digest, ids[i])
        print(version, tag, inspect(sections(text), tag, date, version))
    for rev in masked:
        print(hex(rev), revisions[rev], CHILD)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("trees", "graphics", "children"):
        parser.add_argument(arg, type=Path)
    audit(**vars(parser.parse_args()))
