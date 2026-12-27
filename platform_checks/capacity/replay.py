"""P01. Offline capacity comparison with the pinned response parser."""
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def oracle(work):
    values = []
    for raw in range(10001):
        value = Decimal(raw) / 100
        nearest = value.to_integral_value(rounding=ROUND_HALF_UP)
        values.append(int(value) if int(value) == nearest else -2)
    check(values.count(-2) == 5000 and values[50] == values[9999] == -2, "oracle")
    (work / "expected.inc").write_text("static const int expected[10001] = {\n" +
        "".join(",".join(map(str, values[i:i+32])) + ",\n"
                for i in range(0, len(values), 32)) + "};\n", encoding="ascii")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    oracle(work)
    for name, digest in [
        ("battery.c", "859448620d1564ec3eca79bbe9a909efe63b7ee8c922803be160ddfb37a13253"),
        ("battery.h", "b663778980eddedf4659fd4c75e1dbc1b41aa455b1d4556977229667f97cf4b1"),
    ]:
        data = boot.read(ROOT / "tools", name)
        verify(data, digest)
        (work / name).write_bytes(data)
    for name in ("capacity.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/capacity", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["capacity.c", "battery.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "capacity.c", "battery.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("raw < 0", "raw < -1", 1),
        ("events[1] != VENUS_CAPACITY_PENDING", "events[1] == 0", 3),
        ("raw > 10000", "raw >= 10000", 4),
        ("raw > 10000", "raw > 10001", 4),
        ("raw > 10000", "(uint16_t)raw > 10000", 5),
        ("raw + 50", "raw + 49", 4),
        ("raw + 50", "raw + 51", 4),
        ("whole == nearest", "whole != nearest", 1),
        ("whole : -2", "whole : -1", 4),
        ("raw / 100", "raw / 101", 2),
    ]:
        with mutant(work / "capacity.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "06dc21c936c3ad1f44f6ce9721d50d3b2332b5170d57857b3fe2534ab270faf9")
    print("Linux ARM64 ELF", before)
    for name, refs in [("battery", []), ("capacity", ["venus_battery_sample"])]:
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", name + ".c", "/Fo" + name + ".obj"], work)
        obj = (work / (name + ".obj")).read_bytes()
        check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
        check(run(["llvm-nm", "--undefined-only", "--just-symbol-name",
                   name + ".obj"], work).split() == refs, "undefined")
        verify(obj, {"battery": "ed12f811b952037a31294bf775c4345fde2a7911b82b0dbb91ea88b93e882438",
                     "capacity": "206ef4befdd2a0eebaf68555e8ede4605f0e0b62d9d9e333db7d80d092530bc2"}[name])
        print(name, "ARM64 COFF", sha256(obj).hexdigest())
    run(["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
         "/timestamp:0", "/wx", "/noimplib", "/out:pair.dll",
         "/export:venus_capacity_consensus", "battery.obj", "capacity.obj"], work)
    image = (work / "pair.dll").read_bytes()
    verify(image, "73fdfb6ae61ec656565d88d40c7c5d8582d18af4ff5429dff7c8034be0d06db2")
    info = run(["llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports",
                "pair.dll"], work)
    check("Machine: IMAGE_FILE_MACHINE_ARM64 " in info and
          "AddressOfEntryPoint: 0x0\n" in info and "Import {" not in info and
          info.count("Export {") == 1 and "Name: venus_capacity_consensus\n" in info,
          "PE profile")
    print("Two-object ARM64 PE", sha256(image).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
