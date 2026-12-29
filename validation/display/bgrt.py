"""Private scratch builds with synthetic detached metadata. No bitmap pixels."""
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
from tempfile import TemporaryDirectory

from tools.reverse_review import ROOT, mutant, require, run
from tools.platform_probe import architecture


def seal(table):
    table[9] = 0
    table[9] = -sum(table) % 256
    return table


def row(w=5, h=3, base=1 << 34, status=1, dx=0, dy=0):
    x, y = (1440-w)//2 + dx, (3200-h)//2 + dy
    size = (3*w + w % 4)*h
    t = seal(bytearray(pack("<4sIBB26xHBBQII", b"BGRT", 56, 1, 0, 1, status, 0,
                            base, x % 2**32, y % 2**32)))
    b = bytearray(pack("<2sI4xIIIIHHII16x", b"BM", size+54, 54, 40, w, h, 1, 24, 0, size))
    end = base + size + 54
    valid = (0 < w <= 1440*2//5 and 0 < h <= 3200*2//5 and not dx and not dy
             and status in (0, 1) and base > 0 and end <= 2**64)
    cuts = (0, 0xe2a00000, 0xe3b94000, 0xe4d00000, 0xe4e00000, 2**64)
    mask = status * 16
    for flag, left, right in zip((8, 1, 2, 4, 8), cuts, cuts[1:]):
        if max(base, left) < min(end, right):
            mask |= flag
    return t, b, base, size + 54, mask if valid else -1


def cases():
    yield row()
    for status in range(256):
        yield row(status=status)
    for w in (0, 1, 2, 3, 4, 575, 576, 577, 1441):
        for h in (0, 1, 1279, 1280, 1281, 3201):
            yield row(w, h)
    for delta in (-1, 1):
        yield row(dx=delta)
        yield row(dy=delta)
    t, b, base, n, _ = row()
    for i in [*range(9), *range(36, 56)]:
        changed = t.copy()
        changed[i] ^= 128
        yield seal(changed), b, base, n, -1
    for i in range(56):
        changed = t.copy()
        changed[i] ^= 1
        yield changed, b, base, n, -1
    for i in range(54):
        changed = b.copy()
        changed[i] ^= 128
        yield t, changed, base, n, -1
    yield t, b, base, n + 2**32, -1
    yield t, b, base, n - 1, -1
    yield t, b, base + 2**32, n, -1
    yield row(base=0)
    for point in (0xe2a00000, 0xe3b94000, 0xe4d00000, 0xe4e00000, 2**64):
        for offset in (-n-1, -n, -n+1, -1, 0, 1):
            yield row(base=(point+offset) % 2**64)
    rng = Random(195)
    for i in range(256):
        yield row(rng.randint(1, 576), rng.randint(1, 1280),
                  rng.randrange(0xe2800000, 0xe5000000), i % 2)


def exercise(tmp):
    work = tmp / "validation/display"
    for item in ("tools/layout.h", "tests/linux_start.S", "validation/coverage/coverage.h",
                 "validation/coverage/coverage.c", "validation/display/extent.h",
                 "validation/display/extent.c", "validation/display/bgrt.h",
                 "validation/display/bgrt.c", "validation/display/test_bgrt.c"):
        (tmp/item).parent.mkdir(parents=True, exist_ok=True)
        (tmp/item).write_bytes((ROOT/item).read_bytes())
    rows = ["{{0,%s},{0,%s},{%dULL,%dULL},%d},\n" %
            (",".join(map(str, t)), ",".join(map(str, b)), a, n, result)
            for t, b, a, n, result in cases()]
    data = "".join(rows).encode("ascii")
    (work/"logos.inc").write_bytes(data)
    print("rows", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_bgrt.c", "-o", obj], work)

    def test(rc):
        src = ["bgrt.c", "extent.c", "../coverage/coverage.c"]
        run(host + flags + src + ["host.o", "-o", "host"], work)
        architecture((work/"host").read_bytes(), 62)
        run(["./host"], work, rc=rc)
        run(guest + flags + src + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                                    "guest.o", "../../tests/linux_start.S", "-o", "guest"], work)
        elf = (work/"guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, rc in [
        ("n != 56", "n < 56", 11), ("m != 54", "m < 54", 12),
        ("sum & 255u", "sum & 0u", 2), ("t[38] > 1", "t[38] > 3", 2),
        ("address != image.base", "(uint32_t)address != (uint32_t)image.base", 2),
        ("w > 576", "w >= 576", 2), ("h > 1280", "h > 1281", 2),
        ("width - w", "width - w + 1", 2), ("3*w + 3u", "3*w + 2u", 2),
        ("image.length !=", "(uint32_t)image.length !=", 2),
        ("? 16 : 0", "? 0 : 16", 2),
    ]:
        with mutant(work/"bgrt.c", old, new):
            test(rc)
            print("confirmed exit", rc)
    require(test(0) == baseline, "restoration drift")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "bgrt.c", "/Fobgrt.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "bgrt.obj"], work)
    require("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_bgrt" in info
            and "Name: venus_display_extent" in info, "unexpected COFF")
    print("ARM64 COFF", sha256((work/"bgrt.obj").read_bytes()).hexdigest())
    symbols = run(["llvm-nm", "-u", "bgrt.obj"], work).split()
    require(symbols == ["U", "venus_display_extent"], "unexpected dependencies")
    print("undefined", symbols[1])


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        exercise(Path(folder))
