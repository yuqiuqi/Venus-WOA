"""Detached handoff coverage. Never consume live addresses or execute firmware."""
import argparse
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
from random import Random
import re
from tempfile import TemporaryDirectory

from platform_checks.spmi import audit as spmi
from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "validation/coverage/"
LIMIT = 1 << 64
PINS = {
    "MemoryMapLib.h": "91b3d63c727706081f90c35f425f7b90e346280c",
    "LahainaPkg.dsc.inc": "fcb5d3dcc997c489648f407b013dd99fcb23a989",
    "QcomPkg.dsc.inc": "ab5b895c759ccece786fec7c75e6c3004e27ac47",
    "SiliciumPkg.dsc.inc": "12becd6aa7822be4c973770b1e65762d64c84586",
    "Sec.inf": "79afd196dde3695ce1b825a1596b8aa121e161dd",
    "Sec.c": "8d586b358a5e1a8eb4f4516007efe7fb4887eb3b",
    "MemoryInitPeiLib.inf": "0ddd88cca09fbd5abe42fe151321038c85104736",
    "MemoryInitPei.c": "035254a2de8651ddf25adfa407be7aac88f96fd2",
    "MemoryMapLib.inf": "b0fd0f2b8d91f02609b084a172449cc806c66916",
    "venus.dsc": "b5d25f131bd556a6fbdb9accb91b05e19440a376",
    "venus.fdf": "d1ed98d0aee35853767ca408761cc72ca31fdbd8",
    "MemoryMapLib.c": "ee626b81deaa659cecdc8f919554cea594e5fccb"
}


def oracle(query, rows):
    # Sort half-open boundary deltas with Python's unlimited integers.
    lo, size = query
    hi = lo + size
    events = {lo: 0, hi: 0}
    for start, length in [query, *rows]:
        if not length or start + length > LIMIT:
            return -1
    for start, length in rows:
        a, b = max(lo, start), min(hi, start + length)
        if a < b:
            events[a] = events.get(a, 0) + 1
            events[b] = events.get(b, 0) - 1
    mask = active = 0
    for pos in sorted(events)[:-1]:
        active += events[pos]
        mask |= 1 << min(active, 2)
    return mask


def cases():
    # Three-way enumeration of small intervals, including exact duplicates.
    small = [(i, j-i) for i, j in combinations(range(6), 2)]
    for q, a, b in product(small, repeat=3):
        mask = 0
        for point in range(q[0], sum(q)):
            mask |= 1 << sum(point in range(t[0], sum(t)) for t in (a, b))
        check(oracle(q, [a, b]) == mask, "point oracle")
        yield q, [a, b]
    edge = [(0, 0), (0, LIMIT-1), (1, LIMIT-1), (LIMIT-1, 1), (LIMIT-1, 2)]
    for q, a in product(edge, repeat=2):
        yield q, [a]
    rng = Random(150)
    for _ in range(512):
        def span():
            return rng.getrandbits(64), rng.getrandbits(62)
        q = span()
        rows = [span() for _ in range(rng.randrange(7))]
        yield q, rows
        yield q, rows[::-1]
    for q in [(0xc400000, 0x2800000), *spmi.WINDOWS]:
        yield q, [(0xa600000, 0x4000000), (0xb000000, 0x4000000)]


def projections(folder):
    src = {k: boot.source(boot.read(folder, k), pin) for k, pin in PINS.items()}
    boot.sequence(src["venus.dsc"], "LahainaPkg/LahainaPkg.dsc.inc",
                  "PcdSystemMemoryBase|0x80000000", "MemoryMapLib|venusPkg/")
    boot.sequence(src["LahainaPkg.dsc.inc"], "QcomPkg/QcomPkg.dsc.inc")
    boot.sequence(src["QcomPkg.dsc.inc"], "SiliciumPkg/SiliciumPkg.dsc.inc")
    boot.sequence(src["SiliciumPkg.dsc.inc"], "MemoryInitPeiLib|SiliciumPkg/")
    boot.sequence(src["venus.fdf"], "INF SiliciumPkg/Sec/Sec.inf")
    boot.sequence(src["Sec.inf"], "Sec.c", "MemoryInitPeiLib")
    boot.sequence(src["Sec.c"], "Status = MemoryPeim (")
    boot.sequence(src["MemoryInitPeiLib.inf"], "MemoryInitPei.c", "MemoryMapLib")
    boot.sequence(src["MemoryMapLib.inf"], "MemoryMapLib.c")
    boot.sequence(src["MemoryInitPei.c"], "CurrentRegion->Address < FixedPcdGet64 (PcdSystemMemoryBase)",
                  "continue;", "EndAddress > NextRegion->Address",
                  "HobOption == AddMem || HobOption == AddDev || HobOption == HobOnlyNoCacheSetting",
                  "BuildResourceDescriptorHob (", "GetMemoryMap (", "ValidateMemoryMap (",
                  "AddHob (MemoryDescriptor[i])", "HobOption == HobOnlyNoCacheSetting", "continue;",
                  "MemoryTable[Index].PhysicalBase", "ArmConfigureMmu (")
    boot.sequence(src["MemoryMapLib.h"], "#define MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT 128",
                  "NoHob,", "AddMem,", "AddDev,", "HobOnlyNoCacheSetting,",
                  "#define MMAP_IO EFI_RESOURCE_MEMORY_MAPPED_IO")
    table = src["MemoryMapLib.c"]
    for name, base in [("USB", "0x0A600000"), ("AOSS", "0x0B000000")]:
        check(f'"{name}", {base}, 0x04000000, AddDev, MMAP_IO, UNCACHEABLE, MmIO, NS_DEVICE'
              in " ".join(table.split()), name)
    boot.sequence(table, "GetMemoryMap (", "ARRAY_SIZE (gMemoryDescriptor)")
    rows = re.findall(r'^  \{"([^"]+)",\s+(0[xX]\w+),\s+(0[xX]\w+),\s+(\w+),', table, re.M)
    check(len(rows) == 52 and {r[-1] for r in rows} ==
          {"NoHob", "AddDev", "AddMem", "HobOnlyNoCacheSetting"}, "descriptor profile")
    for mode, drop in [("resource", "NoHob"), ("mmu", "HobOnlyNoCacheSetting")]:
        kept = [(name, int(b, 16), int(n, 16)) for name, b, n, flag in rows if flag != drop]
        check(len(kept) == 50, "selection")
        pairs = []
        for (a, b, n), (c, d, m) in combinations(kept, 2):
            start, stop = max(b, d), min(b+n, d+m)
            if start < stop:
                pairs.append((a, c, start, stop))
        expected = [("USB", "AOSS", 0xb000000, 0xe600000)]
        if mode == "mmu":
            expected.insert(0, ("IMEM Base", "IMEM Cookie Base", 0x146bf000, 0x146c0000))
        check(pairs == expected, "pairwise intersections")
        yield mode, [(b, n) for _, b, n in kept]


def private(samples, merged, folder):
    query, irq = spmi.reference(samples)
    check(query == (0xc400000, 0x2800000), "SPMI aperture")
    for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, pin))
        spmi.board(tree, query, irq)
    for mode, rows in projections(folder):
        queries = [query, *spmi.WINDOWS, (0x808a0000, 0x60), (0x146bf000, 0x1000)]
        masks = [oracle(q, rows) for q in queries]
        check(masks == [6, 4, 4, 2, 2, 4, 1, 4 if mode == "mmu" else 2], mode)
        print(mode, len(rows), masks)
        for q in queries:
            yield q, rows


def exercise(work, extra):
    for name in ("test_coverage.c", "coverage.h", "coverage.c"):
        (work/name).write_bytes(boot.read(ROOT/BASE, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))

    def literal(t):
        return "{%dULL,%dULL}" % t

    rows = []
    for query, spans in [*cases(), *extra]:
        entries = ",".join(map(literal, spans)) or "{0,0}"
        rows.append("{%s,%d,{%s},%d},\n" % (literal(query), len(spans), entries, oracle(query, spans)))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    print("cases", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_coverage.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "coverage.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "coverage.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count > 64", "count >= 64", 1),
        ("!rows && count", "!rows || count > 64", 1),
        ("!valid(rows[i])", "!valid(rows[i]) && i < 63", 2),
        ("span.length - 1 <=", "span.length - 1 <", 3),
        ("!valid(query)", "!valid(query) || query.base == UINT64_MAX", 3),
        ("row.base <= end", "row.base < end", 3),
        ("row.base - 1", "row.base", 3),
        ("last(row) >= cursor", "last(row) > cursor", 1),
        ("result |=", "result =", 3),
        ("depth == 1", "depth <= 2", 3),
        ("last(row) < end", "last(row) == end", 3),
    ]:
        with mutant(work/"coverage.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", "coverage.c", "/Focoverage.obj"], work)
    obj = boot.read(work, "coverage.obj")
    verify(obj, "92fe0574ab94df19b2643ea7b0236f152ab866afb985a0587ebeaf9c09e72a82")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "coverage.obj"], work).split() == ["venus_coverage"] and
          not run(nm+["--undefined-only", "coverage.obj"], work).split(), "symbols")
    print("ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), private(*args.private) if args.private else [])
