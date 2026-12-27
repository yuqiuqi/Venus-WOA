"""P10. Compare passive battery notification payload interpretations offline."""
from hashlib import sha256
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("event.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/events", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["event.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "event.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != 4", "size < 4", 1),
        ("size != 4", "size > 4", 1),
        ("p[1] | p[2]", "0 | p[2]", 2),
        ("p[2] | p[3]", "0 | p[3]", 2),
        ("p[3]", "0", 2),
        ("if (extended)", "if (0)", 2),
        ("case 0x30:", "case 0x31:", 2),
        ("case 0x80:", "case 0x82:", 2),
        ("target = 2;", "target = 1;", 2),
        ("target = 3;", "target = 2;", 2),
        ("case 0x81:", "case 0x82:", 2),
        ("case 0x83:", "case 0x84:", 2),
        ("extended ? -1 : -2", "-2", 2),
        ("if (extended)\n        return -2;", "if (extended)\n        return -1;", 2),
    ]:
        with mutant(work / "event.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "a01e3b5a14328a1a030d4e2aff5aee15dfa10d07085d209c902c8d306388f317")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "event.c", "/Foevent.obj"], work)
    obj = (work / "event.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "event.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "event.obj"], work)
    check(symbols.split() == ["venus_event_compare"], "exports")
    verify(obj, "767f547ed107deb566feabc8142bbd774ff8d8e187f05b11c1fa6e6f0b28680c")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
