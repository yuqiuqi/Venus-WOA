"""P06/P07. Detached wait-read observations. No sensor or queue operations."""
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


MAX = 2**32-1
LIMIT = MAX // 10000


def expected(temp, observations):
    result = 0
    for i, (timeout, low, high, elapsed) in enumerate(observations):
        if high < low or elapsed >= 2**63 or LIMIT < timeout < MAX:
            return -1
        inside = low <= temp <= high
        expired = timeout != MAX and elapsed // 10000 >= timeout
        if expired or not inside:
            result |= 1 << i
    return result


def cases():
    for ms, (low, high) in product((0, 1, 7, LIMIT, LIMIT+1, MAX-1, MAX),
                                   ((0, MAX), (3, 7), (5, 5), (6, 5), (MAX, MAX))):
        temps = {0, MAX, low, high, max(0, low-1), min(MAX, high+1)}
        times = {0, max(0, ms*10000-1), ms*10000, ms*10000+1,
                 2**32, 2**63-1, 2**63, 2**64-1}
        for temp, elapsed in product(sorted(temps), sorted(times)):
            yield temp, [(ms, low, high, elapsed)]
    for flags in product(range(4), repeat=4):
        choices = [(MAX, 2, 8, 0), (MAX, 0, 3, 0), (3, 2, 8, 30000), (1, 9, 2, 0)]
        yield 5, [choices[k] for k in flags]


def emit():
    for temp, obs in cases():
        data = b"".join(pack("<IIIQ", *one) for one in obs)
        yield "{{" + ",".join(map(str, data)) + f"}},{len(data)},{temp}u,{expected(temp, obs)}LL}},\n"


def layout(work):
    data = boot.read(ROOT / "platform_checks/wait", "layout.c")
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
    check(raw == pack("<6I", 0x11223344, 0x01234567, 0x89abcdef,
                      LIMIT*10000, ((LIMIT+1)*10000) & MAX, 4), "compiler layout")


PINS = {
    "layout.c": "d65af7948425f33da15bc71398a927e7d800b61e2c6c7f9fd70675b74004a197",
    "layout.obj": "dd4a57ed9029a0848ee81fe833e61ee8ba580d0c457781459604183c6fa1df3c",
    "wait.c": "8704aa14bb5f1cc100f018b657c480aaf30457cf6329af17f43e2788a078d942",
    "matrix.c": "3a7715bb6a7011d49e59e9538dafa9b08b9c7b0e53d739ab14460901b91c2c65",
    "oracle": "ad716c4b92fe8b024d56c37ccabcedd75e81cc679010d06da5c8ab91b405fd3a",
    "ELF": "859d7f232b8dc8f4087c54972d3511526fa563487a083cdcd250ff7dfde78022",
    "COFF": "85ff986b10f7f225cad614cb6c2fe31e0f2b9a8bca4bc01b8ae19b6a121e4048",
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
    for name in ("wait.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/wait", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("wait.c", (work / "wait.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 1336, "oracle count")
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
        run(host + flags + ["wait.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "wait.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("!length", "length == 2", 1),
        ("length > 640", "length >= 640", 1),
        ("length % 20", "length % 40", 1),
        ("low > high", "low >= high", 1),
        ("age > INT64_MAX", "age >= INT64_MAX", 3),
        ("word(p+16) << 32", "word(p+16) << 31", 3),
        ("word(p+12) |", "word(p+8) |", 3),
        ("ms != UINT32_MAX", "ms != UINT32_MAX-1", 3),
        ("ms > UINT32_MAX", "ms >= UINT32_MAX", 3),
        ("UINT32_MAX / 10000u", "UINT32_MAX / 9999u", 3),
        ("sample < low", "sample <= low", 2),
        ("sample > high", "sample >= high", 2),
        ("age >=", "age >", 1),
        ("finite && age", "age", 3),
        ("ms * 10000u", "ms * 10001u", 3),
        ("bits |=", "bits =", 1),
        ("length/20", "length/21", 1),
        ("p+=20", "p+=19", 2),
        ("return bits;", "return (int32_t)bits;", 1),
    ]:
        with mutant(work / "wait.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "wait.c", "/Fowait.obj"], work)
    obj = (work / "wait.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "wait.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "wait.obj"], work)
    check(symbols.split() == ["venus_wait_mask"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.parse_args()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
