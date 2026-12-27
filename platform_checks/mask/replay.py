"""Detached V1 output for the pinned PM01 support-mask comparison only."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.first.replay import projection
from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def cases():
    # Windows little-endian signature bytes followed by V1 argument fields.
    base = pack("<4sIIHHB3x", b"AeoB", 20, 1, 2, 1, 3)
    for mask, pad in product(range(256), (0, 0xabcdef)):
        yield base[:16] + bytes([mask]) + pad.to_bytes(3, "little"), 20, 0, 20, int(mask == 3)
    for bit in range(16*8):
        b = bytearray(base)
        b[bit//8] ^= 1 << (bit % 8)
        yield b, 20, 0, 20, -1
    for count, status, info in product((0, 16, 17, 19, 20, 21, 64),
                                        (0, 1, 0x103, 0x80000005, 0xc0000023, 0xffffffff),
                                        (0, 16, 17, 19, 20, 21, 64, 2**32+20, 2**64-1)):
        ok = status == 0 and info == 20 and count >= info
        yield base, count, status, info, 1 if ok else -1


def emit():
    for raw, n, status, info, verdict in cases():
        yield "{{" + ",".join(map(str, raw)) + f"}},{n},{status}u,{info}ULL,{verdict}}},\n"


def private(samples):
    data = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], p)
        text = (p / "ref.dsl").read_text()
    clean = projection(text)
    for marker in ("4f248f40-d5e2", "_T_1 == Zero", "Return (Buffer (One) { 0x03 })",
                   "QCOM1A2D"):
        reject(projection, clean.replace(marker, "changed"))
    print("PM01 reference and four altered disassemblies")


def layout(work):
    data = boot.read(ROOT / "platform_checks/mask", "layout.c")
    pinned("layout.c", data)
    (work / "layout.c").write_bytes(data)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "layout.c", "/Folayout.obj"], work)
    obj = (work / "layout.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "probe COFF")
    print("Layout object", pinned("layout.obj", obj))
    run(["llvm-objcopy", "--dump-section=.rdata=probe.bin", "layout.obj", "copy.obj"], work)
    raw = (work / "probe.bin").read_bytes()
    check(raw == next(data for data, n, status, info, result in cases() if result == 1),
          "compiler layout")


PINS = {
    "layout.c": "3e11d38029fa5ae271ed190e9478d4208e366e6a955b4eaa38895c5813294445",
    "layout.obj": "bd387d67b718e89865028b82882866d51fe153a38b2558ad2d85d27b01139820",
    "mask.c": "8c27d7083663d9f02aba3684863a895eee455c64846d2f29e9aacdf7516516fe",
    "matrix.c": "4de6b32d511042aacd594c2e7b11114cd0af3fd14776dc40f0ec9f6275af129e",
    "oracle": "40e6be18ee242f0eb3262c589e1bf1006e3ef4b7843e522ef11baa69cdab11fc",
    "ELF": "e95b1866176e37b3b2c1d74224e0980007e41a4c6f75d25a171b35ff49ad6535",
    "COFF": "ff1232e63b2a299076480a3f49db7fb02d977588bee91fbdfad0a286a67d8b10",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    layout(work)
    for name in ("mask.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/mask", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("mask.c", (work / "mask.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 1018, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["mask.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "mask.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("status != 0", "status > 1", 3),
        ("status != 0", "(status & 0x80000000u) != 0", 3),
        ("information != 20", "(uint32_t)information != 20", 3),
        ("information != 20", "information < 20", 3),
        ("information != 20", "information > 20", 3),
        ("capacity < 20", "capacity < 19", 3),
        ("capacity < 20", "capacity != 20", 2),
        ("word(p) !=", "word(p) ==", 2),
        ("0x426f6541", "0x41656f42", 2),
        ("word(p+4)", "(uint16_t)word(p+4)", 3),
        ("word(p+8)", "(uint16_t)word(p+8)", 3),
        ("0x00010002", "0x00020001", 2),
        ("word(p+12) !=", "(word(p+12) & 0x7fffffff) !=", 3),
        ("p[16] == 3", "(p[16] & 3) == 3", 3),
        ("p[16] == 3", "word(p+16) == 3", 3),
        ("<< 24", "<< 23", 2),
        ("<< 16", "<< 15", 2),
        ("<< 8", "<< 7", 2),
    ]:
        with mutant(work / "mask.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "mask.c", "/Fomask.obj"], work)
    obj = (work / "mask.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "mask.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "mask.obj"], work)
    check(symbols.split() == ["venus_pm01_support"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, metavar="SAMPLES")
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
