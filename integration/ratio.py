"""Check synthetic full-charge scaling against independent fractions."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def matrix():
    def row(profile, values, raw, expected):
        return "{%d,{%s},{%s},%d},\n" % (profile, ",".join(map(str, values)),
                                          ",".join(map(str, raw)), expected)

    def pair(prop, a, b):
        return pack("<12I", 32778, 1, 48, prop, a, 0, 32778, 1, 48, prop+1, b, 0)

    rng = Random(134)
    top = 2**31-1
    maximum = 2**32-2
    for profile, prop in [(1, 17), (2, 16)]:
        values = [7, 7, 1, 100, 90]
        raw = pair(prop, 5000000, 4500000)
        yield row(profile, values, raw, 7)
        for wrong in (0, 3-profile, 3, 257):
            yield row(wrong, values, raw, -1)
        for index in range(48):
            if index % 24 not in range(16, 20):
                damaged = bytearray(raw)
                damaged[index] ^= 1
                yield row(profile, values, damaged, -1)
        for bad in (raw[24:]+raw[:24], raw[:24]*2, raw[24:]*2):
            yield row(profile, values, bad, -1)
        for prefix in ([0, 0, 1], [7, 8, 1], [7, 7, 0], [7, 7, 2]):
            yield row(profile, prefix + values[3:], raw, -1)
        for invalid in (0, top+1, maximum+1):
            yield row(profile, values, pair(prop, invalid, 1), -1)
            yield row(profile, values, pair(prop, 1, invalid), -1)
        for invalid in (0, maximum+1):
            yield row(profile, [7, 7, 1, invalid, 1], raw, -1)
            yield row(profile, [7, 7, 1, 1, invalid], raw, -1)

        triples = [(1, 641, 6700417), (2, 1, 3), (3, 1, 4), (3, 2, 4), (1, 2, 10),
                   (top, top, maximum), (1, top, maximum), (top, 1, 1),
                   (top, top-1, maximum-1), (65536, 65537, 65536)]
        for _ in range(512):
            triples.append((rng.randint(1, top), rng.randint(1, top), rng.randint(1, maximum)))
        for a, b, scale in triples:
            exact = Fraction(b, a)*scale
            for candidate in sorted({1, maximum, int(exact), int(exact)+1}):
                if 1 <= candidate <= maximum:
                    flags = ((candidate == exact) + 2*(candidate == int(exact))
                             + 4*(candidate == int(exact + Fraction(1, 2))))
                    yield row(profile, [7, 7, 1, scale, candidate], pair(prop, a, b), flags)


def exercise(work):
    for name in ("integration/ratio.c", "integration/ratio.h", "integration/test_ratio.c",
                 "integration/requirements.h", "integration/venus_offline.h",
                 "platform_checks/model/model.c", "tests/linux_start.S",
                 *(f"tools/{s}.h" for s in "battery buttons camera finger gamut gpi h4 haptic layout nfc panel pci_intx rtc storage swr tm7 ufs_clock usb_irq".split())):
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.relative_to(work), dest.name))
    rows = list(matrix())
    data = "".join(rows).encode("ascii")
    verify(data, "c9844dbfdabf14acddc67e57dca881abc7df16b0be0de8bfbf0b83edb8721f50")
    (work/"integration/ratio.inc").write_bytes(data)
    print(len(rows), "cases", sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/ratio.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_ratio.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "platform_checks/model/model.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "platform_checks/model/model.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count != 5", "count < 5", 1),
        ("count != 5", "count > 5", 2),
        ("bytes != 48", "bytes < 48", 1),
        ("bytes != 48", "bytes > 48", 2),
        ("!v[0] || ", "", 3),
        ("v[0] != v[1] || ", "", 3),
        ("v[2] != 1", "v[2] == 0", 3),
        ("!v[3] || ", "", 3),
        ("v[3] == UINT32_MAX || ", "", 3),
        ("!v[4] || ", "", 3),
        (" || v[4] == UINT32_MAX", "", 3),
        ("profile, 1,", "profile, 2,", 3),
        ("profile, 2,", "profile, 1,", 3),
        ("p[19]", "p[18]", 3),
        ("design > INT32_MAX", "design >= INT32_MAX", 3),
        ("full > INT32_MAX", "full >= INT32_MAX", 3),
        ("!full || ", "", 3),
        ("(uint64_t)full", "full", 3),
        ("uint64_t lower", "uint32_t lower", 3),
        ("remainder >= design", "remainder > design", 3),
        ("floor_match && !remainder", "floor_match", 3),
        ("nearest == v[4]", "nearest == v[3]", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "ratio.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "cee116cd3fb3b5e938ba3d2d50d65ea01cc453f6fc51e02c13a7e6a3ef3a4148")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(nm+["--defined-only", name], work).split() == ["venus_ratio"], "definition")
    check(run(nm+["--undefined-only", name], work).split() == ["venus_battery_shape"], "dependency")
    print(name, sha256(obj).hexdigest(), "venus_ratio requires venus_battery_shape")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
