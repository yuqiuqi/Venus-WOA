"""Cross-check synthetic geometry. No storage API or device interface."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
import sys
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check
from validation.catalog.replay import fragments
from validation.map_windows.replay import silent

DIR = ROOT/"validation/geometry"
LAST = (2785284, 2186, 2186, 1348, 671460, 6660)


def private(root):
    data = fragments(root)
    groups = "012223345555"
    check(len(data) == 20480*len(groups), "template count")
    for i, group in enumerate(groups):
        pair = unpack_from("<QQ", data, 20480*i+24)
        check(sorted(pair) == [1, LAST[int(group)]], "template header LBAs")
    print("Stock template endpoints only", *LAST, "groups 1 and 2 collide")


def cases(work):
    rows = []

    def add(expect, *, block=512, count=1024, ratio=8, pos=3, first=5,
            revision=0x20001, present=1, partition=0, ticket=9,
            tickets=(9, 9, 9), status=(0, 0, 0), sizes=(32, 28, 9),
            edit=None, last=None, length=None, cache=0, pad=0):
        if last is None:
            last = count - 1
        if length is None:
            length = block * count
        c = pack("<IIIIQQ", 32, 32, block, pad, count, length)
        a = pack("<7I", 28, 28, cache, 0, block, block * ratio, block * pos)
        u = pack(">BQ", block.bit_length()-1, count)
        buffers = [bytearray(b) for b in (c, a, u)]
        if edit:
            which, index, delta = edit
            buffers[which][index] ^= delta
        spans = ",".join("{" + ",".join(map(str, b)) + "}" for b in buffers)
        m = f"{{{ticket}ULL,{last}ULL,{first}ULL,{revision},{present},{partition},{block},{ratio}}}"
        fields = ",".join([*map(str, sizes), *map(str, status),
                           *(f"{x}ULL" for x in tickets), str(expect)])
        rows.append(f"{{{m},{spans},{fields}}}")

    # Count forward from Windows logical zero to the next boundary.
    for b in (512, 4096):
        for r in (1, 2, 4, 8):
            for pos in range(r):
                for first in range(r+1):
                    expected = int(first == next(i for i in range(r) if (pos+i) % r == 0))
                    add(expected, block=b, ratio=r, pos=pos, first=first)
        for last in LAST:
            add(1, block=b, count=last+1, ratio=1, pos=0, first=0)
        add(1, block=b, count=(2**63-1)//b, revision=0x2001f, pad=0xdeadbeef, cache=64)
        add(0, block=b, count=2**63//b)
        add(0, block=b, count=2**64//b+1024, length=b*1024)
    for i, n in enumerate((32, 28, 9)):
        for j in range(n+2):
            if j != n:
                sizes = [32, 28, 9]
                sizes[i] = j
                add(0, sizes=sizes)
        for j in range(n):
            ignored = (i == 0 and 12 <= j < 16) or (i == 1 and 8 <= j < 16)
            for bit in range(8):
                add(int(ignored), edit=(i, j, 1 << bit))
        for field in ("status", "tickets"):
            values = [0]*3 if field == "status" else [9]*3
            values[i] = 1
            add(0, **{field: values})
    for high in (1 << 32, 1 << 63, 2**64-1):
        add(1, ticket=high, tickets=(high,)*3)
        for i in range(3):
            different = [high]*3
            different[i] ^= 1 << 32
            add(0, ticket=high, tickets=different)
    add(0, ticket=0, tickets=(0, 0, 0))
    add(0, count=0, last=2**64-1)
    add(0, count=1, first=5)
    add(0, last=1024)
    add(0, last=2**64-1)
    add(0, length=512*1024-1)
    add(0, block=1024)
    add(0, ratio=0, pos=0, first=0)
    add(0, ratio=3, pos=1, first=2)
    add(0, ratio=16, pos=1, first=15)
    add(0, pos=8, first=0)
    add(0, first=2**32+5)
    add(0, present=0)
    add(0, partition=1)
    add(0, revision=0x10000)
    add(0, revision=0x20020)
    data = ("static const struct sample { struct venus_extent m; "
            "uint8_t capacity[33], alignment[29], unit[10]; "
            "unsigned cn,an,un,cs,as,us; uint64_t ck,ak,uk; int expected; } cases[] = {\n"
            + ",\n".join(rows) + "\n};\n").encode("ascii")
    (work/"cases.inc").write_bytes(data)
    print("Synthetic comparisons", len(rows), sha256(data).hexdigest())


def exercise(work):
    for status, reason in [(1, "reserved status"), (41, "unexpected test diagnostic")]:
        probe = "import sys; print('diagnostic', file=sys.stderr); sys.exit(%d)" % status
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("geometry.h", "geometry.c", "test_geometry.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_geometry.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "geometry.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "geometry.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("r.ticket == ticket", "(uint32_t)r.ticket == (uint32_t)ticket", 42),
        ("!r.status && ", "", 42), ("r.length == n", "r.length <= n", 42),
        ("r.ticket == ticket", "r.ticket <= ticket", 42),
        ("!m->ticket || ", "", 42), ("m->present != 1 || ", "", 42),
        ("m->partition ||", "", 42), ("0x20001", "0x10000", 41),
        ("le32(c+4)", "le32(c)", 42), ("le32(a+4)", "le32(a)", 42),
        ("le32(a+16)", "le32(a+20)", 41), ("9 : 12", "9 : 11", 41),
        ("i <= 8", "i < 8", 41), ("lu != count || ", "", 42),
        ("(uint64_t)INT64_MAX", "UINT64_MAX", 42),
        ("count > (uint64_t)INT64_MAX / block || ", "", 42),
        ("bytes != count * block", "bytes < count * block", 42),
        ("m->last != count - 1", "m->last != count", 41),
        ("ratio > 8", "ratio > 16", 42), ("(ratio & (ratio-1)) ||", "", 42),
        ("m->first_aligned >= ratio", "m->first_aligned > ratio", 42),
        ("m->first_aligned > m->last ||", "", 42),
        ("ratio - (uint32_t)m->first_aligned", "(uint32_t)m->first_aligned", 42),
        ("le32(a+24)", "le32(a+12)", 42),
    ]:
        with mutant(work/"geometry.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/GS", "/Oy-", "/Zl", "/clang:-ffreestanding",
         "/clang:-funwind-tables", "/c", "geometry.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_geometry_consistent\n" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("Freestanding ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())
    print("Installed headers, WDK and Windows execution NOT_RUN")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        cases(Path(tmp))
        exercise(Path(tmp))
