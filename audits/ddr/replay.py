"""Compare pinned DDR declarations only. No inference of allocatable memory."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import platform
import re
from struct import unpack
from tempfile import TemporaryDirectory

from tools import boot, reservation, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

RES = "/reserved-memory"


def span(start, size):
    check(0 <= start and 0 < size < 2**64 and start + size <= 2**64, "range")
    return start, start + size


def intersect(a, b):
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo < hi else None


def union(parts):
    merged = []
    for lo, hi in sorted(parts):
        if merged and lo <= merged[-1][1]:
            merged[-1] = merged[-1][0], max(hi, merged[-1][1])
        else:
            merged.append((lo, hi))
    return merged


def firmware(text, serial):
    # Exact pinned text, including both alternatives. Never preprocess C.
    block = text.split("/* DDR Regions */")[1].split("/* DDR Bank 1 End */")[0]
    first, tail = block.split("#if USE_MEMORY_FOR_SERIAL_OUTPUT == 1")
    yes, tail = tail.split("#else")
    no, last = tail.split("#endif")
    selected = first + (yes if serial else no) + last
    result = []
    for line in re.sub(r"/\*.*?\*/", "", selected, flags=re.S).splitlines():
        if not line.strip():
            continue
        check(line.strip().startswith('{"') and line.strip().endswith("},"), "initializer")
        name, base, length, hob, resource, _, kind, cache = (
            field.strip() for field in line.strip()[1:-2].split(","))
        check(re.fullmatch(r'"[^"]+"', name) and cache, "fields")
        result.append((name[1:-1], span(int(base, 16), int(length, 16)), hob, resource, kind))
    check(len(result) == (41 if serial else 39), "descriptor count")
    return result


def fixed(tree, stock):
    for path in ("/", RES):
        check(cells(tree[path]["#address-cells"]) == cells(tree[path]["#size-cells"]) == (2,),
              "cell width")
    check(tree[RES]["ranges"] == b"", "translation")
    ram = tree["/memory"]
    expected = (0, 0, 0, 0) if stock else (0, 0x80000000, 0, 0x39700000, 0, 0xc0000000, 1, 0xc0000000)
    check(ram["device_type"] == b"memory\0" and cells(ram["reg"]) == expected, "memory")
    excluded = Counter()
    regions = {}
    for path, props in tree.items():
        if not path.startswith(RES + "/"):
            continue
        name = path.rpartition("/")[2]
        check(path == RES + "/" + name and "status" not in props, "child")
        if "reg" not in props:
            excluded["size_only" if "size" in props else "neither"] += 1
            continue
        raw = props["reg"]
        if len(raw) != 16:
            check(name == "disp_rdump_region@e1000000" and len(raw) == 8, "reg width")
            excluded["short"] += 1
            continue
        base, length = unpack(">QQ", raw)
        if not length:
            check(base == 0 and name in {"demura_region_0", "demura_region_1"}, "zero")
            excluded["zero"] += 1
            continue
        check(props.get("no-map") in (None, b""), "no-map")
        regions[name] = span(base, length), "no-map" in props
    check(excluded == dict(size_only=12, neither=5, short=1, zero=2), "excluded")
    check(len(regions) == 21 and sum(flag for _, flag in regions.values()) == 19, "coverage")
    return regions


def audit(rows, regions):
    overlaps = [(a[0], b[0], hit) for a, b in combinations(rows, 2)
                if (hit := intersect(a[1], b[1]))]
    conventional = [r[1] for r in rows if r[2:] == ("AddMem", "SYS_MEM", "Conv")]
    blocked = {k: s for k, (s, flag) in regions.items() if flag}
    hits = [(name, hit) for name, s in blocked.items() for r in conventional
            if (hit := intersect(r, s))]
    unique = union([s for _, s in hits])
    # Independent sweep of boundary segments, counting each byte at most once.
    bounds = sorted({x for s in conventional + list(blocked.values()) for x in s})
    total = sum(b-a for a, b in zip(bounds, bounds[1:])
                if all(any(lo <= a < hi for lo, hi in ranges)
                       for ranges in (conventional, blocked.values())))
    check(sum(b-a for a, b in unique) == total, "sweep")
    return dict(entries=len(rows), internal=overlaps, conventional=len(conventional),
                hits=hits, unique=unique, unique_bytes=total)


def private(samples, merged, sources):
    reservation.firmware(sources)
    name = "PlatformMemoryMapLib.c"
    text = boot.source(boot.read(sources, name), reservation.BLOBS[name])
    profiles = []
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        profiles.append(fixed(tree, i != 0))
        for path, field, value, reason in [
            (RES, "#address-cells", bytes(4), "cell width"),
            (RES, "ranges", bytes(4), "translation"),
            ("/memory", "reg", bytes(8), "memory"),
            (RES + "/xbl_aop_region@80600000", "reg", bytes(8), "reg width"),
            (RES + "/modem_region@8f000000", "reg", bytes(16), "zero"),
            (RES + "/cdsp_secure_heap@80c00000", "reg", bytes([255])*16, "range"),
            (RES + "/hyp_region@80000000", "no-map", bytes(1), "no-map"),
        ]:
            try:
                fixed({**tree, path: {**tree[path], field: value}}, i != 0)
            except ValueError as error:
                check(str(error) == reason, "fault reason")
            else:
                raise ValueError("accepted bad reservation")
    check(profiles == [profiles[0]] * 4, "reservation drift")
    for serial in (False, True):
        result = audit(firmware(text, serial), profiles[0])
        check(result["internal"] == [
            ("HLOS1", "RAM Partition", (0x80600000, 0x80700000)),
            ("RAM Partition", "RAM Partition", (0x140000000, 0x141a00000)),
        ], "firmware overlap")
        check(result["conventional"] == 14 + serial and result["hits"] == [
            ("xbl_aop_region@80600000", (0x80600000, 0x80700000)),
            ("xbl_aop_region@80600000", (0x80600000, 0x80760000)),
            ("cdsp_secure_heap@80c00000", (0x80c00000, 0x82480000)),
            ("modem_region@8f000000", (0x9b800000, 0x9f000000)),
        ] and result["unique_bytes"] == 85852160, "no-map overlap")
        print(json.dumps(dict(result, serial=serial, capacity="UNKNOWN"), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("ddr.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/ddr", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["ddr.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "ddr.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("!n || ", "", 3),
        ("!m || ", "", 3),
        ("n - 1 >", "n - 1 >=", 2),
        ("m - 1 >", "m - 1 >=", 2),
        ("last_a < b", "last_a <= b", 1),
        ("last_b < a", "last_b <= a", 1),
        ("a <= b", "a < b", 1),
        ("b <= a", "b < a", 1),
        ("last_a >= last_b", "last_a > last_b", 1),
        ("last_b >= last_a", "last_b > last_a", 1),
        ("bits |= 4", "bits = 4", 1),
    ]:
        with mutant(work / "ddr.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "d686dabe3e2ae293f0be7c683370fa0f669491d177cc6e54e938e8abcc35f5a2")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "ddr.c", "/Foddr.obj"], work)
    obj = (work / "ddr.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "ddr.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "ddr.obj"], work)
    check(symbols.split() == ["venus_interval_relation"], "exports")
    verify(obj, "77578df4631d59d7c8397e13ef72e2d0cd57185eb9977d3ebf46073f29cf2adb")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
