"""Reconcile detached page observations. No collection or firmware execution."""
import argparse
import re
import sys
from hashlib import sha256
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from audits.ddr.replay import fixed, firmware, intersect
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check

DIR = ROOT / "validation/map_windows"
LOW = 0x80880000
HIGH = 0x9fff0000


def cases(work):
    # Python uses absolute byte membership and big integers. C uses page numbers.
    addresses = [LOW+i*4096 for i in range(32)] + [HIGH+i*4096 for i in range(16)]
    vectors = []

    def add(*records):
        output = [0]*48
        data = b""
        previous = 0
        valid = True
        for start, pages, kind, runtime, virtual in records:
            end = start + 4096*pages
            valid &= (kind < 16 and not virtual and not start % 4096 and previous <= start < end <= 2**64)
            data += pack("<I4sQQQQ8s", kind, b"pad!", start, virtual, pages, 8 + (runtime << 63), b"ignored!")
            for i, address in enumerate(addresses):
                if start <= address < end:
                    output[i] = 1 + kind + 16*runtime
            previous = end
        vectors.append((len(records), int(valid), data, bytes(output if valid else [0]*48)))

    def row(start, pages, kind=0, runtime=0, virtual=0):
        return start, pages, kind, runtime, virtual

    add(row(LOW, 32), row(HIGH, 7, 7), row(HIGH+7*4096, 9, 6, 1))
    add(row(LOW, 16), row(LOW+65536, 16), row(HIGH, 7, 7),
        row(HIGH+7*4096, 8, 6, 1), row(HIGH+15*4096, 1, 6, 1))
    check(vectors[0][-1] == vectors[1][-1] == bytes([1]*32+[8]*7+[23]*9), "split oracle")
    for start in addresses:
        add(row(start, 1, 7))
        add(row(start-4096, 2, 0, 1))
        add(row(start, 1, 5, 1), row(start+4096, 1, 6, 1))
    for t in range(17):
        for bit in (0, 1):
            add(row(LOW+65536, 4, t, bit))
    add(row(0, 2**52))
    add(row(0, 2**52+1))
    add(row(LOW, 32), row(2**64-4096, 1))
    add(row(LOW, 32), row(2**64-4096, 2))
    add(row(HIGH, 1), row(LOW, 1))
    add(row(LOW, 2), row(LOW+4096, 1))
    add(row(LOW, 1), row(LOW, 1))
    add(row(LOW+2**32, 16))
    add(row(LOW-4096, 1), row(LOW+32*4096, 1), row(HIGH+65536, 1))
    add(row(LOW, 1), row(2**32, 0))
    add(row(LOW, 1), row(LOW+2**32, 1, 0x100))
    add(row(LOW, 1), row(HIGH, 1, 5), row(HIGH+4096, 1, 6))
    for bad in [row(HIGH, 0), row(HIGH+1, 1), row(HIGH, 1, 16), row(HIGH, 1, 6, 1, 1 << 40)]:
        add(row(LOW, 32), bad)

    data = "static const struct sample { unsigned count, valid; uint8_t data[240], out[48]; } cases[] = {\n"
    for count, valid, raw, out in vectors:
        data += "{%d,%d,{%s},{%s}},\n" % (count, valid, ",".join(map(str, raw)), ",".join(map(str, out)))
    (work/"cases.inc").write_text(data + "};\n", encoding="ascii")
    print("Synthetic maps", len(vectors), sha256((data + "};\n").encode()).hexdigest())


def raw_evidence(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    tree = interfaces.block(clean, "Device", "TREE")
    boot.sequence(clean, "Name (TCMA, 0xDEADBEEF)", "Name (TCML, 0xBEEFDEAD)")
    boot.sequence(tree, 'Name (_HID, "QCOM05DE")', "Method (_CRS, 0, NotSerialized)",
                  "Memory32Fixed (ReadWrite, 0xDEADBEEF, 0xBEEFDEAD",
                  r"CreateDWordField (RBUF, \_SB.TREE._CRS._Y00._BAS, TGCA)",
                  r"CreateDWordField (RBUF, \_SB.TREE._CRS._Y00._LEN, TGCL)",
                  r"TGCA = \_SB.TCMA", r"TGCL = \_SB.TCML", "Return (RBUF)")


def private(work, samples, merged, preboot, sources):
    text = boot.source(boot.read(preboot, "mem"), "f0bb1bb2d8d0ff242dd605fff705030f09474a8b")
    check("tgcm" not in text.lower(), "unexpected name")
    lib = boot.source(boot.read(sources, "lib"), "1c35cb5f33b599592a1e23e788e0735bdcc96192")
    boot.sequence(lib, 'LocateMemoryMapAreaByName("TGCM"', "TCMA = 0xDEADBEEF;",
                  "TCML = 0xBEEFDEAD;", "'T', 'C', 'M', 'A'", "'T', 'C', 'M', 'L'")
    raw = ufs.verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    (work/"table.aml").write_bytes(raw)
    check("20250404" in run(["iasl", "-v"], work), "iasl version")
    run(["iasl", "-d", "table.aml"], work)
    asl = (work/"table.dsl").read_text()
    raw_evidence(asl)
    for name in ("QCOM05DE", "TGCA =", "TGCL =", "0xDEADBEEF", "0xBEEFDEAD"):
        try:
            raw_evidence(asl.replace(name, "MISSING"))
        except ValueError:
            continue
        raise ValueError("missing marker accepted")

    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(ufs.verify(data, digest))
        regions = fixed(tree, i != 0)
        log, blocked = regions["res_xbl_uefi_log_region@80880000"]
        check(blocked and log == (LOW, LOW+81920), "fixed log")
        check(not any(intersect(r, (HIGH, HIGH+65536)) for r, _ in regions.values()), "high overlap")
        for serial in (False, True):
            hits = [(n, bounds, hob, res, kind, hit) for n, bounds, hob, res, kind in firmware(text, serial)
                    if (hit := intersect(log, bounds))]
            check(hits == [
                ("GPU PRR", (LOW, LOW+65536), "AddMem", "MEM_RES", "Reserv", (LOW, LOW+65536)),
                ("TPMControl", (LOW+65536, LOW+131072), "AddMem", "MEM_RES", "RtData",
                 (LOW+65536, LOW+81920))], "split")
    print("Static intersections 65536 and 16384 bytes. Raw TREE placeholders. Installed state unknown.")


def silent(cmd, work, rc):
    check(rc == 0 or 41 <= rc <= 46, "reserved status")
    check(run(cmd, work, rc=rc) == "", "unexpected test diagnostic")


def exercise(work):
    for status, reason in [(1, "reserved status"), (41, "unexpected test diagnostic")]:
        probe = "import sys; print('diagnostic', file=sys.stderr); sys.exit(%d)" % status
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("windows.c", "test_windows.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    record = ufs.verify(boot.read(ROOT/"validation/runtime_map", "record.c"),
                        "43b7b152480cd42b937be77e18396dc5a7aec5558d87c7729d7346b454c182a3")
    (work/"record.c").write_bytes(record)
    (work/"unit.c").write_text('#include "record.c"\n#include "windows.c"\n')
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_windows.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "unit.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "unit.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("stride != 48", "stride < 48", 4),
        ("stride != 48", "stride > 48", 4),
        ("!bytes || ", "", 4),
        ("bytes > 1024*48", "bytes >= 1024*48", 3),
        ("bytes > 1024*48", "bytes > 1025*48", 3),
        ("bytes % 48", "bytes % 24", 5),
        ("p, 48, version", "p, 48, (uint8_t)version", 4),
        ("first < previous", "first <= previous", 1),
        ("first < previous", "first+1 < previous", 2),
        ("begin <= page", "begin < page", 1),
        ("page < end", "page <= end", 1),
        ("0x80880u", "0x80881u", 1),
        ("0x9fff0u", "0x9fff1u", 1),
        ("p[39] >> 7", "p[38] >> 7", 1),
        ("1 + p[0]", "1 + (p[0] & 7)", 1),
        ("out[i] = 0", "out[i] = 1", 1),
    ]:
        with mutant(work/"windows.c", old, new):
            test(40 + code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "unit.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_windows" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.private:
            private(Path(tmp), *args.private)
        cases(Path(tmp))
        exercise(Path(tmp))
