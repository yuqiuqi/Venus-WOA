"""P07. Compare detached, correlated ACPI scalar records with initial declarations."""
import argparse
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.zones.replay import declaration
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


FIELDS = ("_PSV", "_CRT", "_TC1", "_TC2", "_TSP")
VALUES = {38: (3680, 3880, 0, 20, 50), 59: (3680, 3930, 1, 2, 10)}


def cases():
    for zone, values in VALUES.items():
        def row(field, value):
            header = pack("<4s4sIIQ", f"TZ{zone}".encode(), field.encode(), 0x10325476, 0, 20)
            return header + pack("<4sIIHHI", b"AeoB", 20, 1, 0, 4, value)

        records = [row(k, v) for k, v in zip(FIELDS, values, strict=True)]
        for order in permutations(range(5)):
            yield zone, b"".join(records[i] for i in order), 0
        for i in range(5):
            for j in range(5):
                if i != j:
                    copy = records.copy()
                    copy[i] = records[j]
                    yield zone, b"".join(copy), -1
        for mask in range(32):
            sample = [row(k, 0xffffffff if mask & (1 << i) else v)
                      for i, (k, v) in enumerate(zip(FIELDS, values, strict=True))]
            yield zone, b"".join(reversed(sample)), mask


def emit():
    for zone, payload, result in cases():
        yield "{{" + ",".join(map(str, payload)) + f"}},{zone},{result}}},\n"


def compare(clean):
    for zone, values in VALUES.items():
        name = f"TZ{zone}"
        body = interfaces.block(clean, "ThermalZone", name)
        for method, expected in zip(FIELDS, values, strict=True):
            field = "T" + method[1:]
            match = re.search(r"Name \(" + field + r", (Zero|One|0x[0-9A-F]+)\)", body)
            check(match is not None, "missing " + field)
            number = {"One": "1", "Zero": "0"}.get(match[1], match[1])
            check(int(number, 0) == expected, "initial " + field)
            ref = "\\_SB." + name + "." + field
            check(interfaces.block(body, "Method", method + ", 0, NotSerialized") ==
                  "{ Return (" + ref + ") }", "method")
            check(clean.count(ref + " = Arg1") == int(method != "_CRT"), "assignment count")
        check("_TMP" not in body and "_CRS" not in body, "local reporting")
        declaration(name, body)


def private(samples):
    data = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], p)
        text = (p / "ref.dsl").read_text()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    compare(clean)
    for zone in VALUES:
        name = f"TZ{zone}"
        body = interfaces.block(clean, "ThermalZone", name)
        for method in FIELDS:
            field = "T" + method[1:]
            reject(compare, clean.replace(body, body.replace("Name (" + field, "Name (FAIL")))
            reject(compare, clean.replace("Return (\\_SB." + name + "." + field, "Return (FAIL"))
            if method != "_CRT":
                reject(compare, clean.replace(name + "." + field + " = Arg1", "changed"))
    print("Two zones and 28 altered disassemblies")


PINS = {
    "thermal.c": "8c861cd9c04d296a07aca4279091d87e7952fe0b88ac356b2c761497d2e064ee",
    "matrix.c": "30daebc86992209ab9fa1c53a75621e7830606d772ece6b291cebe8d071b612a",
    "oracle.inc": "f411180c412afc708405c40eaeecdaa2a8b585658f628ecea9c0cc7912482da5",
    "guest": "e054678a40c0f0e639e584579af65b1be87d611d7ab61234a8a53ca7f270df3a",
    "thermal.obj": "edd9ee3f8f5b5bb7f2a5d2eb343f9a5152af74a9993559c6c5d876f942bca720",
    "zones.obj": "ba5a91f872cf66f581a1ffa1c1a023b5f0aaf689616dafd8b19c481873cc67d8",
    "zones.dll": "3a964a0a7ef807fdba0a99eb6f3dba5bb8e6f9c969942fa37aeea25ba559d160"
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
    zones = boot.read(ROOT / "platform_checks/zones", "zones.c")
    (work / "zones.c").write_bytes(verify(zones,
        "3eb3716a5f1928beb8229e02ae0fe9474670692e00ae34819159ff0b497ae6ad"))
    for name in ("thermal.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/thermal", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("thermal.c", (work / "thermal.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 344, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle.inc", vectors))
    reject(lambda data: pinned("oracle.inc", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["thermal.c", "zones.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "thermal.c", "zones.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("guest", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("n != 220", "n != 222", 2),
        ("!epoch", "epoch == 1", 2),
        ("return zone;", "return -1;", 2),
        ("sta59, sta38);", "sta38, sta59);", 2),
        ("zone == 59 ?", "zone != 59 ?", 2),
        ("le(p+8) != epoch", "(uint16_t)le(p+8) != (uint16_t)epoch", 4),
        ("le(p+12) ||", "(uint16_t)le(p+12) ||", 4),
        ("le(p+16) != 20", "(uint16_t)le(p+16) != 20", 4),
        ("le(p+20))", "(uint16_t)le(p+20))", 4),
        ("AeoB", "AeoC", 2),
        ("le(p+28)", "(uint16_t)le(p+28)", 4),
        ("le(p+32)", "(uint16_t)le(p+32)", 4),
        ("le(p+36)", "(le(p+36) & 0xffff0000u)", 4),
        ("le(p+40)", "(uint16_t)le(p+40)", 4),
        ("i<5", "i<4", 4),
        ("p+=44", "p+=43", 2),
        ("j<5", "j<4", 4),
        ("seen |=", "seen =", 3),
        ("diff |=", "diff =", 3),
        ("initial[zone == 59]", "initial[zone != 59]", 2),
        ("diff |= 1 << j", "diff |= 1 << i", 3),
        ("p[3] == s[3]", "p[3] != s[3]", 2),
    ]:
        with mutant(work / "thermal.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    for name in ("thermal", "zones"):
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", name+".c", "/Fo"+name+".obj"], work)
        obj = name+".obj"
        data = (work / obj).read_bytes()
        check(data[:2] == b"\x64\xaa", "ARM64 COFF")
        refs = ["venus_zone_pair"] if name == "thermal" else []
        check(run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work).split()
              == refs, "dependency")
        print(obj, pinned(obj, data))
    link = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib", "/out:zones.dll", "/export:venus_zone_snapshot",
            "thermal.obj"]
    diag = run(link, work, rc=1)
    check(diag == "lld-link: error: undefined symbol: venus_zone_pair\n"
          ">>> referenced by thermal.obj:(venus_zone_snapshot)\n" and
          not (work / "zones.dll").exists(), "missing provider")
    run(link + ["zones.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports",
                "zones.dll"], work)
    check("Machine: IMAGE_FILE_MACHINE_ARM64 " in info and "AddressOfEntryPoint: 0x0\n" in info
          and "Import {" not in info and info.count("Export {") == 1 and
          "Name: venus_zone_snapshot\n" in info, "PE")
    print("Diagnostic PE", pinned("zones.dll", (work/"zones.dll").read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, metavar="SAMPLES")
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
