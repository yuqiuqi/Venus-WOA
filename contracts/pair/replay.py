"""A06. Compare narrow GIO0 declaration pairs."""
import argparse
from hashlib import sha256
import platform
import re
from itertools import product
from struct import pack, unpack_from
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import boot, ufs, interfaces
from contracts.video.replay import declarations
from contracts.gpio.replay import classify
from contracts.video.replay import reject
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

def descriptor(pin, irq=False, shared=False, pull=1, vendor=False):
    flags = 8 * shared + 5 * irq
    fields = (1, int(not irq), 1, flags, pull, 0, 5000 * irq, 23, 0, 25, 35, int(vendor), pin)
    body = pack("<BBHHBHHHBHHHH", *fields) + b"\\_SB.GIO0\0" + b"\1" * vendor
    return pack("<BH", 140, len(body)) + body


def generate(work):
    entries = {}
    for pin in (38, 92, 0, 51, 60, 202):
        for shared, pull, vendor in product((False, True), (1, 3), (False, True)):
            entries[descriptor(pin, False, shared, pull, vendor)] = (pin, False, shared, pull, vendor)
        entries[descriptor(pin, True, True)] = (pin, True, True, 1, False)
    for pin in (52, 59, 203, 204, 255, 294, 65535):
        entries[descriptor(pin)] = None
    for offset, value in [(0, 0), (7, 4), (8, 1), (9, 2), (10, 1), (11, 1),
                          (12, 1), (13, 1), (24, 2), (25, 0)]:
        changed = bytearray(descriptor(38))
        changed[offset] = value
        entries[bytes(changed)] = None
    entries[descriptor(38, True)] = None
    entries[descriptor(38, True, True, 3)] = None
    shifted = bytearray(descriptor(38, vendor=True))
    shifted[16] = 1
    entries[bytes(shifted)] = None

    changed = bytearray(descriptor(38, True, True))
    changed[12] = 0
    entries[bytes(changed)] = None

    def pair(a, b):
        if not a or not b:
            return -1
        if a[0] != b[0]:
            return 0
        return sum(1 << i for i, flag in enumerate((
            True, a[1] != b[1], not all((a[2], b[2])), a[3] != b[3],
            any((a[4], b[4])), a[2] != b[2])) if flag)

    def braced(data):
        return "{" + ",".join(map(str, data)) + "}"

    check(len(entries) == 75, "case count")
    cases = ["{" + braced(data) + "," + str(len(data)) + "}," for data in entries]
    rows = [braced(pair(a, b) for b in entries.values()) + "," for a in entries.values()]
    (work / "cases.inc").write_text(
        "static const struct {uint8_t p[36]; unsigned n;} cases[] = {\n"
        + "\n".join(cases) + "\n};\nstatic const int expected[][75] = {\n"
        + "\n".join(rows) + "\n};\n")


def occurrences(aml):
    rows = classify(aml)
    offsets = [m.start()-25 for m in re.finditer(re.escape(b"\\_SB.GIO0\0"), aml)]
    groups = defaultdict(list)
    for off, (_, index, pin, _) in zip(offsets, rows, strict=True):
        if pin < 204:
            groups[index, pin].append(off)
    repeats = {k: v for k, v in groups.items() if len(v) > 1}
    check(len(rows) == 63 and sum(map(len, groups.values())) == 30 and
          repeats == {(0, 92): [712, 747], (0, 38): [46942, 85776]}, "groups")
    for offset, item in [
        (712, descriptor(92, True, True)), (747, descriptor(92, False, True)),
        (46942, descriptor(38)), (85776, descriptor(38, False, True, 3, True))
    ]:
        check(aml[offset:offset+len(item)] == item, "declaration")


def owners(text):
    declarations(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    gpu, switch, sd = (interfaces.block(clean, "Device", name)
                       for name in ("GPU0", "CFSA", "SDC2"))
    for block, status in ((gpu, "0x0F"), (sd, "Zero")):
        check(block.count("Method (_STA,") == 1 and
              "Method (_STA, 0, NotSerialized) { Return (" + status + ") }" in block, "status")
    check("_STA" not in switch and '"FSA04480"' in switch and '"QCOM2466"' in sd, "scope")
    endpoint = r'"\\_SB.GIO0", 0x00, ResourceConsumer, , '
    io = "GpioIo ({}, {}, 0x0000, 0x0000, IoRestrictionNone, " + endpoint
    check(io.format("Exclusive", "PullUp") + ") { 0x0026 }" in gpu and
          io.format("Shared", "PullNone") + "RawDataBuffer (0x01) { 0x01 }) { 0x0026 }" in switch,
          "pin 38")
    irq = "GpioInt (Edge, ActiveBoth, Shared, PullUp, 0x1388, " + endpoint
    check(irq + ") { 0x005C } " + io.format("Shared", "PullUp") + ") { 0x005C }" in sd, "pin 92")
    for block in (sd, switch):
        boot.sequence(block, "Method (_CRS,", "Name (RBUF, ResourceTemplate ()", "GpioIo (", "Return (RBUF)")


def private(samples, sources):
    header = boot.source(boot.read(sources, "amlresrc.h"), "7c3bd4ab60fce749bd0f86441e24cb421fd2bf54")
    fields = boot.source(boot.read(sources, "rsserial.c"), "1b937d88980f3bd92bebdccd5a7ef272b26f867b")
    boot.sequence(header, "struct aml_resource_gpio", "int_flags", "pin_config", "drive_strength",
                  "debounce_timeout", "pin_table_offset", "res_source_index", "vendor_length")
    boot.sequence(fields, "acpi_rs_convert_gpio", "data.gpio.shareable", "gpio.int_flags", "3}",
                  "data.gpio.triggering", "data.gpio.polarity", "data.gpio.pin_config")
    name = "venus-dsdt.aml"
    aml = verify(boot.read(samples, name), ufs.PINS[name])
    occurrences(aml)
    for offset in (712, 747, 46942, 85776):
        for index in range(7, 14):
            change = bytearray(aml)
            change[offset+index] ^= 1
            reject(occurrences, change)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    owners(text)
    for old, new in (("0x0026", "0x0027"), ("0x005C", "0x005D"),
                     ("0x1388", "0x1389"), ("PullNone", "PullDown")):
        reject(owners, text.replace(old, new))
    print("Two repeated keys below 204, four raw descriptors, three scopes, 32 changes rejected")


def link(work):
    symbol = "venus_gpio_pair"
    for name, external in (("gpio", "venus_gpio_domain"), ("pair", symbol)):
        obj = name + ".obj"
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", name+".c", "/Fo"+obj], work)
        raw = (work / obj).read_bytes()
        check(raw[:2] == b"\x64\xaa", "ARM64 COFF")
        undefined = run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work)
        check(undefined.split() == (["venus_gpio_domain"] if name == "pair" else []), "dependency")
        exports = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name", obj], work)
        check(exports.split() == [external], "external")
        verify(raw, {"gpio": "d646a1989f73dd53fb76042a5b83f34f3530fc5aa3e0cc4721a3d9ab65654152",
                     "pair": "f8aeb16e658f186eeb51cc52eadfe26798fbc328ec1cc7c4787b246729861d30"}[name])
        print(obj, sha256(raw).hexdigest())
    base = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib", "/export:" + symbol, "pair.obj"]
    failure = run(base + ["/out:missing.dll"], work, rc=1)
    expected = ["lld-link: error: undefined symbol: venus_gpio_domain"]
    expected += [">>> referenced by pair.obj:(venus_gpio_pair)"] * 2
    check(failure.splitlines() == expected and not (work / "missing.dll").exists(),
          "missing dependency")
    run(base + ["gpio.obj", "/out:pair.dll"], work)
    data = (work / "pair.dll").read_bytes()
    pe, = unpack_from("<I", data, 60)
    opt = pe + 24
    check(data[:2] == b"MZ" and data[pe:pe+6] == b"PE\0\0\x64\xaa" and
          unpack_from("<H", data, opt) == (0x20b,) and
          unpack_from("<I", data, opt+16) == (0,) and
          unpack_from("<I", data, opt+108) == (16,) and
          data[opt+120:opt+240] == bytes(120), "entryless PE")
    report = run(["llvm-readobj", "--coff-imports", "--coff-exports", "pair.dll"], work)
    check("Import {" not in report and report.count("Export {") == 1 and
          "Name: " + symbol + "\n" in report, "single export")
    verify(data, "84473283364b20927a5899caa89394063e55d54e43946e24b917585c97e4070f")
    print("ARM64 link probe", sha256(data).hexdigest())


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    gpio = boot.read(ROOT / "contracts/gpio", "gpio.c")
    verify(gpio, "13843859dba2644dda2e4d8a9e8b7d28ec5ee48ddf2201d6acdec9dfc12dd5d6")
    (work / "gpio.c").write_bytes(gpio)
    for name in ("pair.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/pair", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["pair.c", "gpio.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "pair.c", "gpio.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("domain & 3", "domain & 2", 2),
        ("p[16] != 0", "p[16] > 1", 2),
        ("p[8] ||", "p[8] > 1 ||", 2),
        ("p[9] == 3", "p[9] == 2", 2),
        ("p[12] == 136", "p[12] == 0", 2),
        ("p[7] == 13", "p[7] == 5", 2),
        ("a[23] != b[23]", "a[23] == b[23]", 2),
        ("a[4] != b[4]", "a[4] == b[4]", 2),
        ("!sa || !sb", "!sa && !sb", 2),
        ("a[9] != b[9]", "a[9] == b[9]", 2),
        ("na == 36 ||", "na == 36 &&", 2),
        ("sa != sb", "sa == sb", 2),
    ]:
        with mutant(work / "pair.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "2f77d34e232db6cdcad45491bdbb10410aba392de26800ce10d38456265c8b1b")
    print("Linux ARM64 ELF", before)
    link(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
