"""Passive FACS handoff comparison using synthetic buffers only."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack_into
import sys
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check
from validation.map_windows.replay import silent

DIR = ROOT / "validation/facs"


def private(folder):
    data = boot.read(ROOT/"docs/research", "boot-sources.tsv")
    check(sha256(data).hexdigest() == boot.MANIFEST, "inventory")
    pins = {k: blob for k, _, _, blob, _ in
            (line.split("\t") for line in data.decode().splitlines()[1:])}
    src = {}
    for k in ("inc", "platform", "tables"):
        raw = boot.read(folder, k)
        src[k] = boot.source(raw, pins[k]).splitlines()
        try:
            boot.source(raw[:-1], pins[k])
        except ValueError as exc:
            check("Git blob mismatch" in str(exc), "wrong diagnostic")
        else:
            raise RuntimeError("truncated source")
    order = [Path(line.split()[-1]).stem for line in src["inc"]
             if line.strip().startswith("SECTION RAW =")]
    check(order == "APIC CSRT DBG2 FACP FACS GTDT IORT MCFG PPTT SPCR DSDT SSDT".split(), "order")
    for k, items in {
        "platform": {133: "DESCRIPTION_HEADER, Checksum", 138: "Buffer[ChecksumOffset] = 0",
                     143: "CalculateCheckSum8", 197: "Status == EFI_SUCCESS",
                     198: "ReadSection", 207: "!EFI_ERROR", 219: "AcpiPlatformChecksum",
                     224: "InstallAcpiTable", 237: "EFI_ABORTED", 251: "EFI_REQUEST_UNLOAD_IMAGE"},
        "tables": {237: "AllocateCopyPool", 239: "AddTableToList", 244: "FALSE",
                   509: "IsFromHob", 557: "0xFFFFFFFF", 570: "FIRMWARE_ACPI_CONTROL",
                   584: "if (IsFromHob)", 588: "AllocatePages", 589: "AllocateMaxAddress",
                   590: "EfiACPIMemoryNVS", 629: "AllocPhysAddress", 636: "CopyMem",
                   817: "FIRMWARE_ACPI_CONTROL",
                   827: "EFI_ACCESS_DENIED", 878: "< BASE_4GB", 879: "FirmwareCtrl",
                   884: "XFirmwareCtrl", 888: "FirmwareCtrl = 0", 894: "AcpiPlatformChecksum"},
    }.items():
        for line, token in items.items():
            check(token in src[k][line-1], f"{k} line {line}")
    print("Private RAW order", *order, "and three source identities checked")


def cases(work):
    rows = []
    address = 0x12340000

    def table(addr=address, override=None):
        f = bytearray(277)
        pack_into("<4sIB", f, 0, b"FACP", 276, 5)
        pack_into("<I", f, 112, 3 << 20)
        if addr < 2**32:
            pack_into("<I", f, 36, addr)
        else:
            pack_into("<Q", f, 132, addr)
        if override:
            f[override[0]] = override[1]
        f[9] = -sum(f) % 256
        return f

    def add(expected, f=None, a=address, r=None, c=None, sizes=(276, 64, 64), nulls=0):
        def array(data):
            return "{" + ",".join(f"[{i}]={x}" for i, x in enumerate(data) if x) + "}"
        if expected and (a >= 2**32 or a % 4096):
            expected |= 1 << 34
        rows.append("{%s,%s,%s,%d,%d,%d,%d,%dULL,%dULL}" % (
            array(table(a) if f is None else f), array(raw if r is None else r),
            array(copy if c is None else c), *sizes, nulls, a, expected))

    # Cover every possible original sum. The observed signature is read
    # independently from bytes 8..11 after the projected byte substitution.
    for i in range(256):
        raw = bytearray(65)
        pack_into("<4sII", raw, 0, b"FACS", 64, 0x87654321)
        raw[32] = 2
        raw[24] = i
        copy = raw.copy()
        copy[9] = (raw[9] - sum(raw)) % 256
        kind = 3 if copy == raw else 2
        add(kind << 32 | int.from_bytes(copy[8:12], "little"))
        add((3 if copy == raw else 1) << 32 | 0x87654321, c=raw)
    check(raw != copy, "fixture")
    observed = 2 << 32 | int.from_bytes(copy[8:12], "little")
    for a in (64, 4096, 2**32-4096, 2**32-64, 2**32, 2**64-64):
        add(observed, a=a)
    for a in (0, 1, address+32, 2**64-1):
        add(0, a=a)
    add(0, a=2**32, f=table(2**32, (36, 64)))
    add(0, a=2**32, f=table(2**32+64))
    add(0, f=table(address+64))
    add(0, f=table(2**32+address))
    add(0, f=table(override=(136, 1)))
    add(0, f=table(override=(114, 32)))
    for i in range(9):
        add(0, f=table(override=(i, 255)))
    corrupt = table()
    corrupt[275] = 1
    add(0, f=corrupt)
    for i in range(64):
        altered = copy.copy()
        altered[i] ^= 1
        add(0, c=altered)
        if i < 8:
            add(0, r=altered, c=altered)
    # Internally consistent but shorter than the selected handoff profile.
    add(0, f=table(override=(4, 19)), sizes=(275, 64, 64))
    shorter = raw.copy()
    shorter[4] = 63
    add(0, r=shorter, c=shorter, sizes=(276, 63, 64))
    for i, length in enumerate((276, 64, 64)):
        add(0, nulls=1 << i)
        for n in range(length+2):
            if n != length:
                sizes = [276, 64, 64]
                sizes[i] = n
                add(0, sizes=sizes)
    data = ("static const struct sample { uint8_t fadt[277], raw[65], copy[65]; "
            "unsigned fn,rn,cn,nulls; uint64_t address,expected; } tests[] = {\n"
            + ",\n".join(rows) + "\n};\n").encode("ascii")
    (work/"cases.inc").write_bytes(data)
    print("Synthetic cases", len(rows), sha256(data).hexdigest())


def exercise(work):
    for status, reason in [(1, "reserved status"), (41, "unexpected test diagnostic")]:
        probe = "import sys; print('diagnostic', file=sys.stderr); sys.exit(%d)" % status
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("observe.c", "test_observe.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_observe.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "observe.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "observe.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("fn != 276", "fn > 276", 42), ("rn != 64", "rn > 64", 42),
        ("cn != 64", "cn < 64", 42), ("f[8] != 5", "f[8] == 5", 41),
        ("i < fn", "i + 1 < fn", 42), ("address & 63", "address & 31", 42),
        ("!address || ", "", 42), ("address <= UINT32_MAX", "address < 0xffffffc0u", 41),
        (" || extended", " || (uint32_t)extended", 42),
        ("legacy || address", "address", 42), ("address != extended", "address == extended", 41),
        ("i != 9", "i != 63", 41), ("i < rn", "i + 1 < rn", 42),
        ("== raw[9]", "!= raw[9]", 41), ("(uint8_t)(0u - sum)", "(uint8_t)sum", 41),
        ("address > UINT32_MAX", "address > UINT64_C(0x100000000)", 41),
        ("address & 4095", "address & 63", 41),
        ("word(copy + 8)", "word(raw + 8)", 41),
    ]:
        with mutant(work/"observe.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/GS", "/Oy-", "/Zl", "/clang:-ffreestanding",
         "/clang:-funwind-tables", "/c", "observe.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_facs_observe\n" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.private:
            private(args.private)
        cases(Path(tmp))
        exercise(Path(tmp))
