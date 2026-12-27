"""Offline consistency of ordinary connector observations on the pinned profile."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from audits.clone import replay as clone
from tools import boot, cooling_graph, touch, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def topology(tree, parent):
    records = cooling_graph.edges(tree)
    paths = {k for k, v in tree.items() if "cooling-device" in v}
    check(len(records) == 98 and paths == {r[0] for r in records}, "map inventory")
    check(all(r[4] != parent for r in records), "direct parent mapping")


def private(samples, merged, sources):
    clone.private(samples, merged, sources)
    for name, blob in [("kernel.h", "e9c86256b8c6bf7eee8957bc4776a1318a13f8ba"),
                       ("msm_cooling_device.c", "73ce8f2007370f4c75f750fab9c2342cf860dd48")]:
        boot.source(boot.read(sources, name), blob)
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        raw = verify(data, digest)
        tree, = ufs.forest(raw)
        parent = touch.compare(raw)["panel"].rpartition("/")[0]
        topology(tree, parent)
        # Perturb only the in-memory parsed tree and check the exact rejection.
        first = cooling_graph.edges(tree)[0][0]
        props = tree[first]
        wrong = tree[parent]["phandle"] + props["cooling-device"][4:]
        for edited, error in [
            ({**tree, first: {**props, "cooling-device": wrong}}, "direct parent mapping"),
            ({**tree, "/extra": {"cooling-device": wrong}}, "map inventory"),
        ]:
            try:
                topology(edited, parent)
            except ValueError as exc:
                check(str(exc) == error, "unexpected fault")
            else:
                raise ValueError("accepted map fault")
    print("nine source pins total, four trees, 98 maps each, no direct parent, eight faults rejected")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("ordinary.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/ordinary", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["ordinary.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "ordinary.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count != 8", "count < 8", 2),
        ("ui > 2047", "ui > 2048", 4),
        ("cap > 2047", "cap > 2048", 4),
        ("flags > 63", "flags > 64", 4),
        ("flags & 48", "flags & 16", 3),
        ("!(flags & 8) && ", "", 3),
        ("flags & 7", "flags & 3", 3),
        ("value > cap", "value < cap", 3),
        ("bounded && bounded < 4", "bounded < 4", 3),
        ("bounded < 4", "bounded < 3", 3),
        ("deferred == level", "deferred == bounded", 3),
        ("bounded != 0", "bounded == 0", 3),
        ("drm == bounded", "drm == level", 3),
        ("mi == bounded", "mi == level", 3),
        ("argument == level", "argument == bounded", 3),
    ]:
        with mutant(work / "ordinary.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "38e56100cc7b6d95fecc555c97a3bff3e03400c1f8e101629ed6cf847aa72ff5")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "ordinary.c", "/Foordinary.obj"], work)
    obj = (work / "ordinary.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "ordinary.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "ordinary.obj"], work)
    check(symbols.split() == ["venus_ordinary_observation"], "exports")
    verify(obj, "3d91f9b2e65074025fd9016fcfda62025b3caf24bb48f964548ea59164494ee0")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
