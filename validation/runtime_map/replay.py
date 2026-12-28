"""Detached one-record diagnostics. No firmware APIs or native memory reads."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check

DIR = ROOT/"validation/runtime_map"


def board(samples):
    if samples:
        data = boot.read(samples, "mem")
        config = boot.read(samples, "dsc")
        check(sha256(data).hexdigest() == "f8103d4b1e92b1b3ddd7dc358403d7e77a3124a087b46b0207283cb229c1be54", "map")
        check(sha256(config).hexdigest() == "22230141a0af7953a48d34edcc0c77d45cf427d714aa25018a622f1a6ecf46e0", "flags")
        check(b"-D __DEPRECATED_AARCH64_4K_RUNTIME_GRANULARITY" in config.splitlines()[659], "macro")
        selected = []
        for line in data.decode().splitlines():
            if "RtData" in line or "0x9FFD0000" in line:
                fields = [s.strip() for s in line.split(",")]
                selected.append((int(fields[1], 16), int(fields[2], 16), fields[6], fields[7].split("}")[0]))
        check(selected == [
            (0x80890000, 65536, "RtData", "UNCACHED_UNBUFFERED_XN"),
            (0x9ffd0000, 159744, "Conv", "WRITE_BACK_XN"),
            (0x9fff7000, 32768, "RtData", "WRITE_BACK_XN"),
            (0x9ffff000, 4096, "RtData", "WRITE_BACK_XN")], "Venus declarations")
        print("Pinned Venus declarations only, effective mappings unknown")


def cases(work):
    rows = []

    def add(kind, start, count, attr, virtual=0):
        end = start + count * 4096
        expected = -1
        if kind in range(16) and not virtual and start % 4096 == 0 and start < end <= 2**64:
            expected = int(kind in {5, 6, 13}) + 2 * (attr // 2**63)
            expected += 16 * (kind in {0, 5, 6, 10})
            expected += 4 * bool(start % 65536) + 8 * bool(end % 65536)
        # Padding is deliberately nonzero and outside the descriptor fields.
        rows.append(pack("<BI4sQQQQ8s", expected+1, kind, b"test", start, virtual,
                         count, attr, b"trailing"))

    for start, pages in [(0x80890000, 16), (0x9fff7000, 8), (0x9ffff000, 1), (0x9fff7000, 9)]:
        add(6, start, pages, 2**63)
    check([row[0]-1 for row in rows] == [19, 31, 23, 23], "board oracle")
    for kind in [*range(17), 261, 0xffffffff]:
        for attr in (8, 2**63 + 8, 2**62):
            for offset in range(16):
                for pages in range(1, 17):
                    add(kind, 2**32 + offset*4096, pages, attr)
    for n in (0, 1, 2, 15, 16, 17, 2**52, 2**52+1, 2**64-1):
        for start in (0, 1, 4095, 2**64-65536, 2**64-4096, 2**64-1):
            add(6, start, n, 2**63)
    for i in range(64):
        add(5, 0, 16, 2**63, 1 << i)
    data = "static const uint8_t rows[][49] = {\n"
    data += "".join("{" + ",".join(map(str, row)) + "},\n" for row in rows)
    (work/"cases.inc").write_text(data + "};\n", encoding="ascii")
    print("Rows", len(rows), "packed SHA256", sha256(b"".join(rows)).hexdigest())


def exercise(work):
    for name in ("record.c", "test_record.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_record.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "record.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "record.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("bytes != 48", "bytes < 48", 1),
        ("bytes != 48", "bytes > 48", 1),
        ("version != 1", "(uint8_t)version != 1", 1),
        ("type >= 16", "type > 16", 2),
        ("type == 10", "type == 9", 2),
        ("type == 13", "type == 11", 2),
        ("read64(p+16)", "(uint32_t)read64(p+16)", 2),
        ("pages > limit", "pages >= limit", 2),
        ("pages > limit", "pages > limit+1", 2),
        ("start & 4095", "start & 4094", 2),
        ("attr >> 63", "attr >> 62", 2),
        ("first & 15", "first & 14", 2),
        ("first+pages", "pages", 2),
    ]:
        with mutant(work/"record.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "record.c", "/Forecord.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "record.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_runtime_record" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "record.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    board(parser.parse_args().private)
    with TemporaryDirectory() as tmp:
        cases(Path(tmp))
        exercise(Path(tmp))
