"""Synthetic MiCode trace replay. Linux user mode only."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def timing():
    top = 2**64 - 1
    for t in product([0, 1, 999, 1000, top-1000, top-999, top-1, top], repeat=4):
        a, b, c, d = t
        ok = list(t) == sorted(t) and b < a+1000 and d < c+1000
        yield "{{" + ",".join(f"{x}ULL" for x in t) + "}," + ("3" if ok else "-1") + "},\n"


def replay(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name, digest in [
        ("battery.c", "859448620d1564ec3eca79bbe9a909efe63b7ee8c922803be160ddfb37a13253"),
        ("battery.h", "b663778980eddedf4659fd4c75e1dbc1b41aa455b1d4556977229667f97cf4b1"),
    ]:
        data = boot.read(ROOT / "tools", name)
        verify(data, digest)
        (work / name).write_bytes(data)
    for name in ("history.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/history", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    rows = "".join(timing()).encode("ascii")
    (work / "timing.inc").write_bytes(rows)
    print("Timing oracle", sha256(rows).hexdigest())
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    native = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(native, "host.o"), (arm, "arm.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        sources = ["history.c", "battery.c"]
        run(native + flags + sources + ["host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(arm + flags + sources + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                                     "arm.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count != 3", "count != 1", 1),
        ("count != 5", "count != 7", 1),
        ("stamps != count - 1", "stamps > count - 1", 7),
        ("bytes != 24", "bytes > 24", 7),
        ("times[i] < times[i-1]", "times[i] > times[i-1]", 3),
        ("times[i+1] < times[i]", "times[i+1] == times[i]", 4),
        ("times[i+1] - times[i]", "times[1] - times[0]", 5),
        ("events[i+2]", "events[2]", 9),
        ("24 * (i / 2)", "24 * (i / 3)", 1),
        ("24) < 0", "24) < -1", 5),
        ("seen & bit", "seen & 0", 2),
        ("seen |= bit", "seen = bit", 1),
        ("seen & bit", "seen & bit & 1", 9),
        ("times[i] < times[i-1]", "times[i] <= times[i-1]", 1),
        ("times[i+1] < times[i]", "times[i+1] <= times[i]", 11),
    ]:
        with mutant(work / "history.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "history.c", "/Fohistory.obj"], work)
    obj = (work / "history.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    refs = ["__security_check_cookie", "__security_cookie", "venus_battery_sample"]
    for flag, symbols in [("--defined-only", ["venus_battery_history"]),
                          ("--undefined-only", refs)]:
        check(run(["llvm-nm", "--extern-only", flag, "--just-symbol-name",
                   "history.obj"], work).split() == symbols, flag)
    print("Windows ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        replay(Path(tmp).resolve())
