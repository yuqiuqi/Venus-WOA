"""P06. Detached reference serial descriptor pair, no peripheral access."""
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
    "adc.c": "aba3b6019270a5a1543ebc1139f7bda59d16799d10bc21a87b3766fafb45ae78",
    "matrix.c": "15db64be7d5fdc6d9a45aad5224321c31f4e0120e2da8a4ae367f7f9c01f929d",
    "guest": "c77229347dd83d05611cb20eb56ba35f409533106fa8e70e2235dbd14ef451b7",
    "adc.obj": "8135a39d96f379f59f44479d6bf45e9baf17bd15fb3d1e7f3ed3aa317e79dfc5",
}


def pinned(name, data):
    reject(lambda b: verify(b, PINS[name]), data[:-1])
    return verify(data, PINS[name])


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("adc.c", "matrix.c"):
        (work / name).write_bytes(pinned(name, boot.read(ROOT / "platform_checks/adc", name)))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["adc.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "adc.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("guest", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("length != 44", "length < 44", 1),
        ("256u", "255u", 1),
        ("!= 142", "!= 143", 1),
        ("!= 19", "< 19", 1),
        ("p[3] != 1", "p[3] > 1", 1),
        ("p[4] != 0", "p[4] > 1", 1),
        ("!= 0xc1", "< 0xc1", 1),
        ("p[6] != 2", "p[6] > 2", 1),
        ("!= flags", "< flags", 1),
        ("p[9] != 1", "p[9] > 1", 1),
        ("word(p+10) != 0", "p[10] != 0", 1),
        ("i < sizeof path", "i + 1 < sizeof path", 1),
        ("12544", "13312", 1),
        ("data + 22", "data + 21", 1),
        ("&& same", "|| same", 1),
    ]:
        with mutant(work / "adc.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "adc.c", "/Foadc.obj"], work)
    obj = pinned("adc.obj", (work / "adc.obj").read_bytes())
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "adc.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "adc.obj"], work)
    check(symbols.split() == ["venus_adc_pair"], "exports")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
