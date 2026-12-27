"""V06. Passive comparison of GPU0 revision fields."""
import argparse
from hashlib import sha256
import platform
import re
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import boot, ufs, interfaces
from contracts.video.replay import declarations
from contracts.video.replay import reject
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

def fields(raw):
    initial = {}
    for key, pos, width in [("SIDT", 202, 4), ("SJTG", 246, 4), ("SDFE", 128, 2)]:
        token = b"\x08" + key.encode()
        check(raw.count(token) == 1 and raw[pos:pos+5] == token, "Name occurrence")
        check(raw[pos+5] == {4: 12, 2: 11}[width], "integer width")
        initial[key] = int.from_bytes(raw[pos+6:pos+6+width], "little")
    check(initial == dict(SIDT=0xffffffff, SJTG=0xffffffff, SDFE=0xffff), "initial values")


def method(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    block = interfaces.block(clean, "Device", "GPU0")
    check(block.count("Method (_HRV,") == 1, "method count")
    body = block.split("Method (_HRV,")[1].split("Method (")[0].strip()
    verify(body.encode(), "db91757c512c52cd3eb27c39240b0d31701867c26049c15d5c47e5fb41eaa8a7")


def updater(text):
    patterns = (r"\bSIDT\s*=\s*\(\*pSIDT & (0x\w+)\) >> (\d+);",
                r"\bSJTG\s*=\s*\*pSJTG & (0x\w+);")
    check(re.findall(patterns[0], text) == [("0xFF00000", "20")] and
          re.findall(patterns[1], text) == ["0xFFFFF"], "input masks")
    for key, size in (("SIDT", 4), ("SJTG", 4), ("SDFE", 2)):
        letters = ", ".join(repr(c) for c in key)
        check(text.count(f"UpdateNameAslCode(SIGNATURE_32({letters}), &{key}, {size});") == 1,
              "requested width")


def private(samples, sources):
    check(boot.trace(sources)["checked_blobs"] == 18, "boot trace")
    lib = boot.source(boot.read(sources, "lib"), "1c35cb5f33b599592a1e23e788e0735bdcc96192")
    updater(lib)
    for before, after in [("0xFF00000", "0xFFF00000"), ("0xFFFFF;", "0xFFFFFF;"),
                          ("&SDFE, 2);", "&SDFE, 4);")]:
        reject(updater, lib.replace(before, after))
    name = "venus-dsdt.aml"
    aml = verify(boot.read(samples, name), ufs.PINS[name])
    fields(aml)
    for pos in (202, 246, 128):
        for delta in (0, 5, 6):
            altered = bytearray(aml)
            altered[pos + delta] ^= 1
            reject(fields, altered)
    reject(fields, aml + aml[202:212])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    declarations(text)
    method(text)
    for token in ("SJTG", "SIDT", "SDFE"):
        reject(method, text.replace(token, "XXXX"))
    print("GPU0 method and three initializers, 18 source blobs, 16 negative cases")


def evaluate(tier, jtag, family):
    # Interpret the dword inputs by byte position, independently of C shifts.
    low = tier.to_bytes(4, "little")[0] % 16
    high = jtag.to_bytes(4, "big")[0] // 16
    return (6144 if family == 105 else 0) + high * 16 + low


def execute(work, trials):
    source = boot.read(ROOT / "contracts/hrv", "probe.asl")
    verify(source, "9c9b4345605f540af77c2b03b4bc9cb42714947c71ac7c38c931fda94b3a9c20")
    (work / "probe.asl").write_bytes(source)
    run(["iasl", "probe.asl"], work)
    binary = boot.read(work, "probe.aml")
    verify(binary, "97655137e49c4dd178176e20e14ced57982a89524ed4221179b28f14b4aee27b")
    print("Synthetic AML", sha256(binary).hexdigest())
    for start in range(0, len(trials), 16):
        batch = trials[start:start+16]
        commands = ";".join("execute PROJ 0x%X 0x%X 0x%X" % args for args in batch)
        text = run(["acpiexec", "-b", commands, "probe.aml"], work)
        actual = [int(v, 16) for v in re.findall(r"\[Integer\] = ([0-9A-Fa-f]+)", text)]
        check(actual == [evaluate(*args) for args in batch] and
              "ACPI: No outstanding allocations" in text, "synthetic evaluation")


def generate(work):
    trials = [(0xffffffff, 0xffffffff, 0xffff)]
    trials.extend(product(range(16), (n << 28 for n in range(16)), (104, 105)))
    trials.extend(product((16, 255, 256), (0xfffff, 0x100000), (106, 0x169)))
    check(len(trials) == 525 and len({evaluate(*a) for a in trials}) == 512, "coverage")
    execute(work, trials)
    rows = []
    for t, j, f in trials:
        expected = evaluate(t, j, f)
        flags = int(t > 255) + 2 * (j >= 2**20)
        rows.append("{%du,%du,%du,%du,%d}," % (t, j, f, expected, flags))
    (work / "cases.inc").write_text(
        "static const struct { uint32_t t, j, f, rev; int flags; } cases[] = {\n"
        + "\n".join(rows) + "\n};\n")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("hrv.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/hrv", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["hrv.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "hrv.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("family > 65535", "family > 65536", 1),
        ("tier > 255", "tier >= 255", 2),
        ("jtag > 0xfffff", "jtag >= 0xfffff", 2),
        ("tier & 15", "tier & 31", 2),
        ("jtag >> 28", "jtag >> 27", 2),
        ("<< 4", "<< 5", 2),
        ("family == 105", "(uint8_t)family == 105", 2),
        ("0x1800", "0x0800", 2),
        ("revision != value", "(uint16_t)revision != value", 2),
        ("flags |= 2", "flags = 2", 2),
        ("flags |= 4", "flags = 4", 2),
    ]:
        with mutant(work / "hrv.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "2f0c02e78cb221a95b4931bac57ade4840190fb6cb03e4939e7a2b518e7cf48b")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "hrv.c", "/Fohrv.obj"], work)
    obj = (work / "hrv.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "hrv.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "hrv.obj"], work)
    check(symbols.split() == ["venus_hrv_compare"], "exports")
    verify(obj, "6a8ede89c5ec1a60624453e661fec56edbf02a7f663c94f74edf8a77786f50bb")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
