"""Compare selected physical location fields, never infer motion axes."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
import re
from tempfile import TemporaryDirectory

from platform_checks.sensor.audit import firmware
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def expected(data):
    if len(data) != 20:
        return -1
    value = int.from_bytes(data, "little")

    def field(start, width):
        return value // (2**start) % (2**width)

    if (field(0, 7) != 2 or field(67, 3) > 6 or field(74, 4) > 8
            or field(115, 4) > 7 or field(124, 4)):
        return -1
    fields = [(64, 1, 0), (66, 1, 1), (67, 3, 0), (74, 4, 7),
              (115, 4, 0), (128, 16, 65535), (144, 16, 65535)]
    return sum(2**i for i, (start, width, ref) in enumerate(fields)
               if field(start, width) != ref)


def cases():
    # Synthetic color and size, unrelated to the reference payload.
    seed = bytearray.fromhex("02 11 22 33 44 00 55 00 04 1c 00 00 00 00 00 00 ff ff ff ff")
    yield bytes(seed)
    for bit in range(160):
        yield (int.from_bytes(seed, "little") ^ (1 << bit)).to_bytes(20, "little")
    for panel, shape, turn in product(range(8), range(16), range(16)):
        row = seed.copy()
        row[8] = 4 + panel*8
        row[9] = shape*4
        row[14] = turn*8
        yield bytes(row)
    rng = Random(8350)
    for _ in range(1024):
        row = bytearray(rng.randbytes(20))
        row[0] = rng.choice([2, 130])
        row[15] %= 16
        yield bytes(row)


def private(samples, merged):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    check(firmware(clean) == (r"acpi\qcom1a67", r"acpi\ven_qcom&dev_1a93&subsys_mtp08350"),
          "sensor identity")
    device = interfaces.block(clean, "Device", "SEN2")
    check(device.count("Name (_PLD,") == device.count("ToPLD (") == 1, "location count")
    for field, value in [("Revision", "0x2"), ("UserVisible", "0x0"), ("Lid", "0x1"),
                         ("Panel", '"TOP"'), ("Shape", '"UNKNOWN"'), ("Rotation", "0x0"),
                         ("VerticalOffset", "0xFFFF"), ("HorizontalOffset", "0xFFFF")]:
        check(re.findall(r"PLD_"+field+r" = ([^,)]+)", device) == [value], field)
    # Exact offsets only within the hash-pinned disassembly input.
    payload = raw[81260:81280]
    check(raw[81248:81260] == b"\x08_PLD\x12\x1a\x01\x11\x17\x0a\x14" and
          expected(payload) == 0, "reference buffer")
    print("SEN2", sha256(payload).hexdigest(), "selected fields agree")
    trees = [verify(boot.read(samples, "venus-android.dtb"), ufs.PINS["venus-android.dtb"])]
    trees.extend(verify(boot.read(merged, f"m{i}.dtb"), pin) for i, pin in enumerate(boot.MERGED))
    for data in trees:
        tree, = ufs.forest(data)
        check(not any("mount-matrix" in node for node in tree.values()), "mount-matrix present")
    print(len(trees), "trees without exact mount-matrix property")
    return payload


def exercise(work, payload=None):
    for name in ("integration/location.c", "integration/location.h",
                 "integration/test_location.c", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    rows = list(cases())
    if payload is not None:
        rows.append(payload)
    data = "".join("{{%s},%d},\n" % (",".join(map(str, row)), expected(row)) for row in rows)
    (work/"integration/locations.inc").write_bytes(data.encode("ascii"))
    print(len(rows), "rows", sum(expected(row) < 0 for row in rows), "rejections",
          sha256(data.encode("ascii")).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/location.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_location.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("n != 20", "n < 20", 1),
        ("n != 20", "n > 20", 2),
        ("p[0] & 127", "p[0] & 255", 3),
        ("p[15] & 0xf0", "p[15] & 0xe0", 3),
        ("p[8] >> 3", "p[8] >> 2", 3),
        ("p[9] >> 2", "p[9] >> 1", 3),
        ("p[14] >> 3", "p[14] >> 4", 3),
        ("panel > 6", "panel > 7", 3),
        ("shape > 8", "shape > 9", 3),
        ("rotation > 7", "rotation > 8", 3),
        ("p[8] & 1", "p[8] & 2", 3),
        ("!(p[8] & 4)", "p[8] & 4", 3),
        ("if (panel)", "if (!panel)", 3),
        ("shape != 7", "shape != 8", 3),
        ("if (rotation)", "if (!rotation)", 3),
        ("p[16] != 255 ||", "p[16] != 255 &&", 3),
        ("p[18] != 255 ||", "p[18] != 255 &&", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "location.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "bad883d076e73281e62663d21129234c58457a44341f4883f663aabf60641788")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(nm+["--defined-only", name], work).split() == ["venus_location"], "definition")
    check(not run(nm+["--undefined-only", name], work).split(), "dependencies")
    print(name, sha256(obj).hexdigest(), "venus_location, no undefined symbols")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2)
    args = parser.parse_args()
    payload = private(*args.private) if args.private else None
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), payload)
