"""Compare pinned disassembly annotations without loading any ACPI table."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.timer_contract import flags
from tools.ufs import check, verify

BASE = "validation/gicc/"


def fields(text):
    # Selected numeric lines only. Caller verifies the exact source blob first.
    result = {}
    for line in text.split("Raw Table Data:", 1)[0].splitlines():
        match = re.fullmatch(r"\[([0-9A-F]+)h (\d+) ([0-9A-F]+)h\]\s+(.+?) : ([0-9A-F]+)(?:\s+.*)?", line)
        if not match:
            continue
        offset, decimal, width, label, value = match.groups()
        at = int(offset, 16)
        size = int(width, 16)
        check(at == int(decimal) and len(value) == 2*size, "line geometry")
        key = (at, size, label)
        check(key not in result, "ambiguous field")
        result[key] = int(value, 16)
    return result


def private(root):
    pins = {"APIC": "b91ff911e8932a353c4ddc72c34bb943f859a99b",
            "GTDT": "a62714642108fdd584db389de25b4201ce0a4111",
            "FACP": "eb7829cdc7ce47da6a8ed80e39a74153321bd01b"}
    tables = {k: fields(boot.source(boot.read(root, k+".dsl"), v)) for k, v in pins.items()}
    apic = tables["APIC"]
    at = 44
    overlaps = []
    for index, (kind, size) in enumerate([(11, 80)]*8 + [(12, 25), (14, 16), (13, 24)]):
        check(apic[at, 1, "Subtable Type"] == kind and apic[at+1, 1, "Length"] == size, "record")
        if kind == 11:
            check(apic[at+8, 4, "Processor UID"] == index and
                  apic[at+68, 8, "ARM MPIDR"] == 256*index, "identity")
            candidate = at+80
            check(candidate == at+size, "boundary")
            alias = apic[candidate, 1, "Subtable Type"] + 256*apic[candidate+1, 1, "Length"]
            check(apic[candidate, 2, "TRBE Interrupt"] == alias, "next header")
            overlaps.append(candidate)
        at += size
    check(apic[4, 4, "Table Length"] == at == 749, "extent")
    check(tables["FACP"][129, 2, "ARM Flags (decoded below)"] == 1, "PSCI")
    gtdt = tables["GTDT"]
    for i, (label, short, irq) in enumerate([("Secure EL1", "EL1", 29), ("Non-Secure EL1", "NEL1", 30),
                                             ("Virtual Timer", "VT", 27), ("Non-Secure EL2", "NEL2", 26)]):
        check(gtdt[48+i*8, 4, label+" Interrupt"] == irq, "timer number")
        check(flags(gtdt[52+i*8, 4, short+" Flags (decoded below)"], False) == (4, True), "wake")
    print("reject TRBE labels at", *overlaps)
    print("GICD length 25 outside profile, PSCI flags 1, four architectural wake claims")
    print("text only, installed tables UNKNOWN")


def exercise(work):
    for name in ("test_extent.c", "extent.h", "extent.c"):
        (work/name).write_bytes(boot.read(ROOT/BASE, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_extent.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "extent.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "extent.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    # Instrument only the disposable copy. If the primary extent check
    # disappears, stop before a short read or advancing past the span.
    path = work/"extent.c"
    original = path.read_bytes()
    before = b"result = records[80] + 256 * records[81];"
    after = (b"result = count < 82 ? -3 : records[80] + 256 * records[81];\n"
             b"        if (length > count) return result == -3 ? -3 : -1;")
    check(original.count(before) == 1, "probe location")
    try:
        path.write_bytes(original.replace(before, after))
        test(0)
        with mutant(path, " || length > count", ""):
            test(10)
    finally:
        path.write_bytes(original)
        check(path.read_bytes() == original, "probe restoration")
    for old, new, code in [
        ("uid > 7", "uid > 8", 1),
        ("int result = -2", "int result = 0", 2),
        ("id == uid", "i == uid", 2),
        ("length == 82", "count >= 82", 2),
        ("length != 80", "length != 81", 2),
        ("length != 82", "length != 83", 2),
        ("256 * records[81]", "128 * records[81]", 2),
        ("count == 0", "count <= 2", 5),
        ("records[0] != 11", "records[0] > 11", 7),
        ("(seen & (1u << id))", "(seen & (0u << id))", 8),
        ("records[9] || ", "", 9),
        ("records[10] || ", "", 9),
        ("records[11] || ", "", 9),
    ]:
        with mutant(work/"extent.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", "extent.c", "/Foextent.obj"], work)
    obj = boot.read(work, "extent.obj")
    verify(obj, "88e876f1429edd5e1e39e3fca928e5e11b55f2fed6042747c09c6e8c8412486f")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "extent.obj"], work).split() == ["venus_gicc_trbe"] and
          not run(nm+["--undefined-only", "extent.obj"], work).split(), "symbols")
    print("ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=1)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    else:
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp))
