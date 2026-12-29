"""Read-only comparison of one reservation against the Venus DBI Dump row."""
import argparse
import json
from pathlib import Path
from struct import unpack
import subprocess
from tempfile import TemporaryDirectory

from audits.ddr.replay import fixed, intersect, span
from tools import boot, ufs
from tools.ufs import check

NODE = "/reserved-memory/removed_region@d8800000"
DBI = span(0xe1a00000, 0xf00000)


def inspect(tree):
    props = tree.get(NODE, {})
    reg = props.get("reg", b"")
    check(len(reg) == 16 and "status" not in props, "reservation shape")
    check("no-map" not in props or props["no-map"] == b"", "no-map flag")
    start, size = unpack(">QQ", reg)
    check(start == 0xd8800000, "reservation base")
    hit = intersect(span(start, size), DBI)
    count = hit[1] - hit[0] if hit else 0
    flag = "no-map" in props
    return size, flag, count, count if flag else 0


def replay(root):
    def image(name):
        return ufs.verify(boot.read(root, name), ufs.PINS["stock-selective/" + name])

    bases = list(ufs.split(image("dtb.img")))
    patch = ufs.overlay(image("dtbo.img"))
    overlay, = ufs.forest(patch)
    check(len(bases) == 10 and len(boot.MERGED) == 3, "inventory")
    check(overlay["/__fixups__"]["removed_mem"] == b"/fragment@123:target:0\0",
          "overlay target")
    replacement = overlay["/fragment@123/__overlay__"]["reg"]
    results = []
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "entry.dtbo").write_bytes(patch)
        for i, digest in enumerate(boot.MERGED):
            base = ufs.parse(bases[i])
            check(base["/__symbols__"]["removed_mem"] == NODE.encode() + b"\0", "base symbol")
            before = inspect(base)
            check(before == (0xa000000, True, 14680064, 14680064), "base profile")
            (work / "base.dtb").write_bytes(bases[i])
            name = f"merged{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=work, check=True, timeout=300)
            merged, = ufs.forest(ufs.verify(boot.read(work, name), digest))
            fixed(merged, True)
            after = inspect(merged)
            check(after == (0x8200000, True, 0, 0) and merged[NODE]["reg"] == replacement,
                  "merged profile")
            results.append(dict(index=i, before=before, after=after, sha256=digest))
    return dict(installed="UNKNOWN", overlay=27, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(replay(parser.parse_args().directory), sort_keys=True))
