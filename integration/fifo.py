"""Detached FIFO envelope tests for the non-I2C branch."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/test_fifo.c", "integration/fifo.h",
                 "integration/fifo.c", "integration/touch_packet.c",
                 "integration/touch_packet.h", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/fifo.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_fifo.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "integration/touch_packet.c",
                             "integration/contact_frame.c", "tools/finger.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "integration/touch_packet.c",
                             "integration/contact_frame.c", "tools/finger.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("head.status != 1", "head.status < 1", 2),
        ("head.size != 9", "head.size < 9", 2),
        ("head.data[8]", "head.data[7]", 2),
        ("31u", "15u", 2),
        ("31u", "63u", 2),
        ("length !=", "length <", 2),
        ("tail.status != 1", "tail.status < 1", 2),
        ("tail.size !=", "tail.size <", 2),
        ("tail.status != 0", "tail.status > 0", 2),
        ("tail.size || ", "", 2),
        (" || tail.data)", ")", 2),
        ("head.data[i + 1]", "head.data[i]", 3),
        ("tail.data[i + 1]", "tail.data[i]", 3),
        ("i < 8;", "i < 7;", 3),
        ("i < extra;", "i + 1 < extra;", 3),
        ("out[8 + i]", "out[7 + i]", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "fifo.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "3ba74b0910059e8569faa54d762a08706fd9e7493a3c548ff8505e1c3e19710a")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(nm+["--defined-only", name], work).split() == ["venus_fifo"], "definition")
    check(not run(nm+["--undefined-only", name], work).split(), "dependencies")
    print(name, sha256(obj).hexdigest(), "venus_fifo, no undefined symbols")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
