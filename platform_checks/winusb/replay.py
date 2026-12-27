"""Detached synthetic OS 1.0 compatible-ID observations, no USB access."""
from hashlib import sha256
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def build(ids):
    body = b"".join(pack("<BB8s8s6x", i, 1, b"WINUSB", b"") for i in ids)
    return pack("<IHHB7x", len(body) + 16, 256, 4, len(ids)) + body


def observations():
    for mask in range(1, 256):
        target = build([i for i in range(8) if mask & (1 << i)])
        yield mask, target
        yield mask ^ 1, target
        yield mask | 256, target
    full = build(range(8))
    for length in range(len(full)):
        yield 255, full[:length]
    for i in range(len(full)):
        for bit in range(8):
            bad = bytearray(full)
            bad[i] ^= 1 << bit
            yield 255, bytes(bad)
    yield 1, build([0]) + b"\0"
    yield 0, build([])
    yield 3, build([1, 0])
    yield 1, build([0, 0])
    for start in range(8, 32):
        yield 1 << start, build([start])
    yield 511, build(range(9))
    yield 1, build([255])
    yield 1, build([32])
    yield 1, build([0]).replace(b"WINUSB", b"MTP\0\0\0")


def emit():
    for mask, data in observations():
        match = 0 < mask < 256 and data == build(
            [i for i in range(8) if mask & (1 << i)])
        values = ",".join(map(str, data)) or "0"
        yield f"{{{{{values}}},{len(data)},{mask},{int(match)}}},\n"


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("winusb.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/winusb", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    vectors = "".join(emit()).encode("ascii")
    check(len(vectors.splitlines()) == 2669, "case count")
    print("Oracle", sha256(vectors).hexdigest())
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["winusb.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "winusb.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("length < 40", "length < 16", 1),
        ("length != 16 +", "length < 16 +", 1),
        ("p[1] ||", "0 ||", 1),
        ("p[5] != 1", "p[5] != 0", 1),
        ("p[6] != 4", "p[6] != 5", 1),
        ("j < 16", "j < 15", 1),
        ("q[1] != 1", "q[1] > 1", 1),
        ("j < 6", "j < 5", 1),
        ("j < 24", "j < 23", 1),
        ("q[0] >= 8", "q[0] >= 7", 1),
        ("q[0] >= 8", "q[0] > 8", 1),
        ("bit <= last", "bit < last", 1),
        ("bit <= last", "bit == last", 1),
        ("seen == expected", "seen == (expected & 255)", 1),
    ]:
        with mutant(work / "winusb.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "winusb.c", "/Fowinusb.obj"], work)
    obj = (work / "winusb.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "winusb.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "winusb.obj"], work)
    check(symbols.split() == ["venus_winusb_profile"], "exports")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
