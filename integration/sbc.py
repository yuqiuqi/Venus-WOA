"""Detached SBC configuration and observed bitpool checks."""
from fractions import Fraction
from itertools import product
from math import ceil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def vectors():
    frequencies = {128: 16000, 64: 32000, 32: 44100, 16: 48000}
    # scale channels, independent pools, join bits per band, pool limit per band
    modes = {8: (1, 1, 0, 16), 4: (2, 2, 0, 16), 2: (2, 1, 0, 32), 1: (2, 1, 1, 32)}
    blocks = {128: 4, 64: 8, 32: 12, 16: 16}
    bands = {8: 4, 4: 8}
    valid = {}
    for f, m, b, s, alloc in product(frequencies, modes, blocks, bands, (1, 2)):
        channels, pools, join, limit = modes[m]
        duration = Fraction(blocks[b]*bands[s], frequencies[f])
        for pool in range(2, 251):
            bits = 32 + (4*channels + join)*bands[s] + pools*blocks[b]*pool
            size = ceil(Fraction(bits, 8))
            rate = size*8 / duration
            ok = pool <= limit*bands[s] and rate <= (320000 if channels == 1 else 512000)
            valid[f+m, b+s+alloc, pool] = size if ok else -1
            yield f+m, b+s+alloc, 2, 250, pool, size if ok else -1
    for i in range(256):
        yield i, 21, 2, 80, 10, valid.get((i, 21, 10), -1)
        yield 17, i, 2, 80, 10, valid.get((17, i, 10), -1)
    for lo, hi, pool in [(1, 80, 10), (2, 251, 10), (3, 4, 2), (3, 4, 5),
                         (10, 9, 10), (2, 80, 266), (2, 80, 79)]:
        yield 17, 21, lo, hi, pool, -1
    yield 17, 21, 2, 80, 78, 169


def exercise(work):
    for name in ("integration/sbc.c", "integration/sbc.h", "integration/test_sbc.c",
                 "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    rows = ["{{%d,%d,%d,%d},%d,%d},\n" % v for v in vectors()]
    data = "".join(rows).encode()
    print(len(rows), "vectors", sha256(data).hexdigest())
    (work/"integration/vectors.inc").write_bytes(data)
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/sbc.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_sbc.c", "-o", obj], work)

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
    for old, new in [
        ("n != 4", "n < 4"),
        ("x - 1", "x - 2"),
        ("p[2] < 2", "p[2] < 1"),
        ("p[3] > 250", "p[3] > 251"),
        ("pool < p[2]", "pool + 1 < p[2]"),
        ("pool > p[3]", "pool > p[3] + 1u"),
        ("16 : 32", "17 : 32"),
        ("44100", "44000"),
        ("mode == 4", "mode == 2"),
        ("mode == 1", "mode == 2"),
        ("bits + 7", "bits + 3"),
        ("320000", "323000"),
        ("512000", "513000"),
        ("rate >", "rate >="),
    ]:
        with mutant(work/source, old, new):
            test(1 if old == "n != 4" else 2 if old in ("x - 1", "mode == 1") else 3)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "sbc.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "4ce221d018ef2a035363a83ed77953114608054ab9641c876bbdf3460db4f10b")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(nm+["--defined-only", name], work).split() == ["venus_sbc"], "definition")
    check(not run(nm+["--undefined-only", name], work).split(), "dependencies")
    print(name, sha256(obj).hexdigest(), "venus_sbc, no undefined symbols")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
