"""P10. Detached battery state transitions. No callbacks or requests."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


UNKNOWN = 2**32-1


def flags(value):
    return {bit for bit in range(32) if value & 2**bit}


def expected(row):
    a, b, online, now, old, new, *criteria = row
    first, second = flags(old), flags(new)
    if (not a or a != b or max(online, now) > 1 or max(old, new) > 15
            or any({1, 2} <= state or {0, 1} <= state for state in (first, second))):
        return -1
    out = int(online != now)
    if first.intersection({1, 2}) != second.intersection({1, 2}):
        out += 2
    if 3 in second - first:
        out += 4
    if 0 in first ^ second:
        out += 8
    if criteria:
        tag, allowed, low, high, capacity = criteria
        if tag != b or not 1 <= allowed <= 15 or not low <= high < UNKNOWN or capacity == UNKNOWN:
            out += 64
        else:
            if second - flags(allowed):
                out += 16
            if not low <= capacity <= high:
                out += 32
    return out


def cases():
    for old, new, online, now in product(range(16), range(16), range(2), range(2)):
        row = (9, 9, online, now, old, new)
        yield row
        for tail in [(9, 15, 7, 9, 7), (9, 1, 7, 9, 10), (8, 1, 7, 9, 10)]:
            yield row + tail
    for mask, value, current in product(range(17), [0, 6, 7, 8, 9, 10, UNKNOWN], [0, 1, 2, 4, 8, 13]):
        yield (9, 9, 1, 0, 4, current, 9, mask, 7, 9, value)
    base = (9, 9, 0, 1, 2, 13, 9, 5, 7, 7, 7)
    for index, value in product(range(11), [0, 1, 2, 7, 8, 9, 16, 256, 2**31, UNKNOWN-1, UNKNOWN]):
        yield base[:index] + (value,) + base[index+1:]
    yield (1, 1, 0, 0, 0, 0, 1, 15, 0, UNKNOWN-1, UNKNOWN-1)


def emit():
    for row in dict.fromkeys(cases()):
        fields = ",".join(f"{n}u" for n in row)
        yield "{{" + fields + "}," + f"{len(row)},{expected(row)}}},\n"


PINS = {
    "notify.c": "815663a91bb0e1103dd430760d5d5413ab48f95b620dfa32b02318db37aea97d",
    "matrix.c": "f08b8ba5d9a3e44dc2c12e60e58e298ded4e974f43d900b4264c1a75d51fe63e",
    "oracle": "b33d148b241d9bad2001bc2a7ddb702ae1068249ed3b79247a9f8c59e55c2dfb",
    "ELF": "c7def755824f7bb672a2fc8d6a52fef071c720b77df67585fcc9922d2f225c47",
    "COFF": "c6ff87fdfae9adf01f4c44d1f8ce07f7c7a41380185c61331323dbc82a71439f",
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
    for name in ("notify.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/notify", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("notify.c", (work / "notify.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 4912, "oracle count")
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
        run(host + flags + ["notify.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "notify.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count != 6", "count != 7", 1),
        ("count != 11", "count != 12", 1),
        ("!v[0]", "v[0] == 9", 2),
        ("v[0] != v[1]", "v[0] == 0", 2),
        ("v[2] > 1", "v[2] > 2", 2),
        ("v[3] > 1", "v[3] > 2", 2),
        ("state > 15", "state > 16", 2),
        ("state & 5u", "state & 4u", 2),
        ("state & 5u", "state & 1u", 2),
        ("v[2] != v[3]", "v[2] == v[3]", 1),
        ("changed & 6u", "changed & 2u", 2),
        ("changed & 6u", "changed & 4u", 2),
        ("changed & v[5]", "changed", 2),
        ("changed & 1u", "changed & 2u", 2),
        ("v[6] != v[1]", "v[6] == 0", 2),
        ("!v[7]", "v[7] == 16", 2),
        ("v[7] > 15", "v[7] > 16", 2),
        ("v[8] > v[9]", "v[8] >= v[9]", 2),
        ("v[9] == UINT32_MAX", "v[9] == UINT32_MAX-1", 2),
        ("v[10] == UINT32_MAX", "v[10] == UINT32_MAX-1", 2),
        ("bits | 64", "64", 2),
        ("v[5] & ~v[7]", "v[5] != v[7]", 2),
        ("v[10] < v[8]", "v[10] <= v[8]", 2),
        ("v[10] > v[9]", "v[10] >= v[9]", 2),
        ("bits |= 32", "bits = 32", 2),
    ]:
        with mutant(work / "notify.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "notify.c", "/Fonotify.obj"], work)
    obj = (work / "notify.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "notify.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "notify.obj"], work)
    check(symbols.split() == ["venus_notify_delta"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.parse_args()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
