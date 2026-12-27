"""N08. Synthetic satellite summary only. No position or device access."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def emit():
    masks = [0, 2**64-1, 0xaaaaaaaaaaaaaaaa, 0x5555555555555555]
    masks += [2**i for i in range(64)]
    for count, bits in product([*range(66), 256, 2**32-1], masks):
        result = -1 if count > 64 else (bits % 2**count).bit_count()
        yield f"{{{count}u,UINT64_C({bits}),{result}}},\n"


def layout(work):
    data = boot.read(ROOT / "platform_checks/satellite", "layout.c")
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
    check(raw == pack("<7I", 4, 4, 8, 4, 32, 16, 2064), "compiler layout")


PINS = {
    "layout.c": "f84e9bf21815f073ecb4b4f214eaa25706ceda64b1b7f61a6aae0df2873ce21a",
    "layout.obj": "cef45839ed32a319f59e1b9a5409cc8ebf57e86daf039872ca9046f299f98b4e",
    "satellite.c": "1d8b2c62163f698cecb2102dfaf037cf432078d9fca61b2fd585cdf518a46f8a",
    "matrix.c": "17f18868b7875926f24d6aa7368b2bf2666a086ffae171cfcd2a5e20bb27e7e5",
    "oracle": "55bd68f4e1a924769525ae492e7a643e279985f6b1e4e3da65f8e8455816fb2a",
    "ELF": "979fbcd10e2c3aadae8c445e40c849fb08035e6aa90b1015f06f2730273cb9c3",
    "COFF": "c62d692dc561064cf5b33294e4d99a5de4a3b150870ace91ce7d728cc54b29d5",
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
    for name in ("satellite.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/satellite", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("satellite.c", (work / "satellite.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 4624, "oracle count")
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
        run(host + flags + ["satellite.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "satellite.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("length != 2064", "length < 2064", 1),
        ("length != 2064", "length > 2064", 1),
        ("!version", "version == 1", 2),
        ("le(p) != 2064", "le(p) == 1", 2),
        ("le(p+4) != version", "le(p+4) == 1", 2),
        ("le(p+8)", "p[8]", 3),
        ("count > 64", "count >= 64", 3),
        ("return -1;\n    int used", "return 0;\n    int used", 3),
        ("i<count", "i+1<count", 3),
        ("used +=", "used =", 3),
        ("p+20", "p+16", 3),
        ("32*i", "31*i", 3),
        ("!= 0", "== 1", 3),
        ("le(p+20+32*i)", "p[20+32*i]", 3),
    ]:
        with mutant(work / "satellite.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "satellite.c", "/Fosatellite.obj"], work)
    obj = (work / "satellite.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "satellite.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "satellite.obj"], work)
    check(symbols.split() == ["venus_satellite_used"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.parse_args()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
