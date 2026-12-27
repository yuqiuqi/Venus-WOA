"""P01. Compare synthetic presence replies and independent Windows tag traces."""
from itertools import product
from struct import pack
from hashlib import sha256
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


PINS = {
    "presence.c": "73469dc3e6c2c953b0930009284dc4eccf643b00d2d8ea9751a797f9dd5a358f",
    "matrix.c": "2a6e1a7c167cfa6df450766b3c51975a18d94cc85adecbcc47a2712720610bea",
    "vectors": "c1638bfa4c7927ad9d8880c36a304b9213e795c9c6ff9e2135854b4c3059287c",
    "guest": "25c32a8d8b26e30a18b853138a88e6d98d64f4415923b3cf184e5a08b324ef7d",
    "presence.obj": "4adeffe0e70c6b94fa5acd1caf9a30cd57f5701a47f74acd15108e15b07a2a4a",
}


def pinned(name, data):
    reject(lambda b: verify(b, PINS[name]), data[:-1])
    return verify(data, PINS[name])


def corpus():
    # Truth rows give expected presence and status for the preselected histories.
    histories = [
        ((17, 17, 0, 17), 1, 0),
        ((17, 17, 1, 0), 0, 2),
        ((17, 17, 1, 0, 2, 18), 1, 1),
        ((17, 18, 1, 0, 2, 18, 0, 18), 1, 0),
        ((17, 19, 1, 0, 2, 18, 1, 0, 2, 19), 1, 0),
        ((17, 17, 3, 0), None, -1),
        ((17, 17, 1, 0, 2, 17), None, -1),
        ((17, 17, 1, 0, 1, 0), None, -1),
    ]

    def frame(value):
        return pack("<6I", 32778, 1, 48, 2, value, 0)

    samples = {}

    def add(words, reply, expected):
        key = words, reply
        check(samples.setdefault(key, expected) == expected, "conflicting case")

    for profile, age, generation in product((1, 2), (0, 999), (9, 2**32-1)):
        meta = (profile, 1, 1, generation, generation, age)
        for history, present, result in histories:
            words = meta + history
            for value in (0, 1, 2, 2**31, 2**32-1):
                add(words, frame(value), result if present == value else -1)
            if present is None:
                continue
            reply = frame(present)
            for i, values in enumerate([(0, 3), (0, 2), (0, 2), (0, 4), (0, 4), (1000, 2**32-1)]):
                for value in values:
                    add(words[:i]+(value,)+words[i+1:], reply, -1)
            add(words[:3]+(0, 0)+words[5:], reply, -1)
            for i in range(192):
                changed = bytearray(reply)
                changed[i//8] ^= 1 << (i % 8)
                add(words, bytes(changed), -1)
            for n in range(24):
                add(words, reply[:n], -1)
            add(words, reply+b"0", -1)
        add(meta + histories[4][0] + (0,), frame(1), -1)
        for n in range(10):
            add((meta + histories[0][0])[:n], frame(1), -1)
    for (trace, raw), result in sorted(samples.items()):
        words = ",".join(f"{n}u" for n in trace) or "0"
        data = ",".join(map(str, raw)) or "0"
        yield f"{{{{{words}}},{len(trace)},{{{data}}},{len(raw)},{result}}},\n"


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("presence.c", "matrix.c"):
        (work / name).write_bytes(pinned(name, boot.read(ROOT / "platform_checks/presence", name)))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    rows = list(corpus())
    data = "".join(rows).encode("ascii")
    check(len(rows) == 9419, "vector count")
    pinned("vectors", data)
    print("Vectors", len(rows), sha256(data).hexdigest())
    (work / "cases.inc").write_bytes(data)
    (work / "tag.c").write_bytes(verify(boot.read(ROOT / "platform_checks/tag", "tag.c"),
        "f93bce2645d2a394f5caf72c61348615f5626c10a6c9eb1cb9bee1ecc526f109"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["presence.c", "tag.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "tag.c", "presence.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("guest", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count < 10", "count < 11", 2),
        ("count > 16", "count > 15", 1),
        ("size != 24", "size < 24", 3),
        ("t[0] != 2", "t[0] != 3", 1),
        ("t[1] != 1", "t[1] > 1", 1),
        ("t[2] != 1", "t[2] > 1", 1),
        ("!t[3] ||", "0 ||", 1),
        ("t[3] != t[4]", "t[3] < t[4]", 1),
        (">= 1000", "> 1000", 1),
        ("!= 32778", "< 32778", 1),
        ("word(p+4) != 1", "word(p+4) > 1", 1),
        ("!= 48", "< 48", 1),
        ("word(p+12) != 2", "word(p+12) > 2", 1),
        ("word(p+20) != 0", "p[20] != 0", 1),
        ("t[6], t[7]", "t[6], t[6]", 1),
        ("state > 2", "state > 3", 1),
        ("state != 2", "state <= 2", 1),
        ("return state;", "return 0;", 1),
    ]:
        with mutant(work / "presence.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "presence.c", "/Fopresence.obj"], work)
    obj = pinned("presence.obj", (work / "presence.obj").read_bytes())
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(["llvm-nm", "--undefined-only", "--just-symbol-name", "presence.obj"], work).split() == ["venus_tag_history"], "dependency")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "presence.obj"], work)
    check(symbols.split() == ["venus_presence"], "exports")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
