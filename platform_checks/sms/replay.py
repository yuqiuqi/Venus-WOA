"""N06. Offline SMS status transitions without messages or modem operations."""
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


def expected(limit, before, previous, after, current, completed, indicated):
    # Use explicit sets instead of the C implementation's bit operations.
    states = [set(), {"full"}, {"new"}, {"full", "new"}]
    if not limit or max(before, after, completed) > 3 or indicated > 1:
        return -1
    for flags, index in [(before, previous), (after, current)]:
        if "new" in states[flags]:
            if not 1 <= index <= limit:
                return -1
        elif index:
            return -1
    missing = states[before] - states[after] - states[completed]
    unreported = states[after] - states[before] if not indicated else set()
    return states.index(missing) + (4 if unreported else 0)


def emit():
    seen = set()
    for limit in (0, 1, 2, 37, 2**32-1):
        choices = sorted({0, 1, limit, max(0, limit-1), min(limit+1, 2**32-1), 2**32-1})
        for rest in product(range(4), choices, range(4), choices, range(4), range(2)):
            fields = (limit, *rest)
            answer = expected(*fields)
            seen.add(answer)
            yield "{" + "".join(f"{v}u," for v in fields) + f"{answer}}},\n"
    check(seen == {-1, 0, 1, 2, 3, 4, 5, 6}, "class coverage")
    for pos in (1, 3, 5, 6):
        for bit in range(1 if pos == 6 else 2, 32):
            fields = [37, 0, 0, 0, 0, 0, 0]
            fields[pos] = 1 << bit
            yield "{" + "".join(f"{v}u," for v in fields) + "-1},\n"


PINS = {
    "sms.c": "fb3b65515a23f3983a953315de165189e0708533b515fae9f9c61baa55ea971e",
    "matrix.c": "ccf2850860fe3584ea47b16cad0886cefefd1f6dd3e4b98af2cb077becc31298",
    "oracle": "92e03dd7f37855eaca835a169a96ea9991a9a76fa29ec5bc24d44953d95b1285",
    "ELF": "bb4c301c93f921b289c8529709ff4d142df538149ab8150d42cdb56a82139fe8",
    "COFF": "2ffe792ae7b7aee5938c2b5dd1c44ccb368ea1a233c1ea1dd372bf2c9c4f6ae7",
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
    for name in ("sms.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/sms", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("sms.c", (work / "sms.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 13177, "oracle count")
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
        run(host + flags + ["sms.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "sms.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("flags & 2u", "flags & 1u", 1),
        ("index != 0", "index != 1", 1),
        ("index <= limit", "index < limit", 1),
        ("index == 0", "index == 1", 1),
        ("!limit ||", "0 ||", 1),
        ("before | after", "after | after", 1),
        ("before | after", "before | before", 1),
        ("| completed) >", "| after) >", 1),
        ("indicated > 1u", "indicated > 2u", 1),
        ("before, previous)", "before, previous | current)", 1),
        ("after, current)", "after, current | previous)", 1),
        ("before & ~after", "before & after", 1),
        ("after & ~before", "after & before", 1),
        ("dropped & ~completed", "dropped & completed", 1),
        ("raised && !indicated", "raised && indicated", 1),
        ("missing |", "(missing & 1) |", 1),
    ]:
        with mutant(work / "sms.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "sms.c", "/Fosms.obj"], work)
    obj = (work / "sms.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "sms.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "sms.obj"], work)
    check(symbols.split() == ["venus_sms_conflicts"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
