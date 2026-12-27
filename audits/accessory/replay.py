"""U04 fixed IC14 and CFSA profiles. No AML evaluation or bus access."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

BUS = "/soc/i2c@a94000"
SWITCH = BUS + "/fsa4480@42"
SOUND = "/soc/qcom,msm-audio-apr/qcom,q6core-audio/sound"
DP = "/soc/qcom,dp_display@ae90000"
GOODIX = "/soc/fingerprint_goodix"
TLMM = "/soc/pinctrl@f000000"
GIC = "/soc/interrupt-controller@17a00000"


def templates():
    def item(tag, body):
        return pack("<BH", tag, len(body)) + body

    def gpio(flags, pull, pin, vendor):
        body = pack("<BBHHBHHHBHHHH", 1, 1, 1, flags, pull, 0, 0, 23, 0, 25, 35, len(vendor), pin)
        return item(0x8c, body + b"\\_SB.GIO0\0" + vendor)

    end = b"\x79\0"
    controller = item(0x86, pack("<BII", 1, 0xa94000, 0x4000))
    controller += item(0x89, pack("<BBI", 1, 1, 358 + 32))
    serial = pack("<BBBBHBHIH", 1, 0, 1, 2, 0, 1, 6, 100000, 66)
    child = item(0x8e, serial + b"\\_SB.IC14\0")
    return controller + end, child + gpio(8, 3, 38, b"\x01") + gpio(0, 1, 26, b"") + end


def resources(tree):
    refs = ufs.index(tree)
    for name in (SWITCH, SOUND, GOODIX, TLMM, GIC):
        while name:
            check(tree[name].get("status") in (None, b"ok\0", b"okay\0"), "status")
            name = name.rpartition("/")[0]
    check(tree["/"].get("status") in (None, b"ok\0", b"okay\0"), "root")
    soc = tree["/soc"]
    check(cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,)
          and cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "parent cells")
    bus = tree[BUS]
    check(bus["compatible"] == b"qcom,i2c-geni\0" and cells(bus["reg"]) == (0xa94000, 0x4000)
          and cells(bus["#address-cells"]) == (1,) and cells(bus["#size-cells"]) == (0,)
          and bus["qcom,shared"] == b"" and "clock-frequency" not in bus, "bus")
    parent, = cells(tree["/"]["interrupt-parent"])
    check(refs.get(parent) == GIC and tree[GIC]["compatible"] == b"arm,gic-v3\0"
          and cells(tree[GIC]["#interrupt-cells"]) == (3,)
          and all("interrupt-parent" not in tree[n] for n in ("/soc", BUS))
          and tree[GIC]["interrupt-controller"] == b"" and "interrupts-extended" not in bus and cells(bus["interrupts"]) == (0, 358, 4), "IRQ")
    node = tree[SWITCH]
    check(node["compatible"] == b"qcom,fsa4480-i2c\0" and cells(node["reg"]) == (66,)
          and set(node) == {"compatible", "reg", "phandle"}, "switch")
    check([p for p, v in tree.items() if p.rpartition("/")[0] == BUS and
           cells(v.get("reg", b"")) == (66,)] == [SWITCH], "duplicate address")
    for path, key in [(SOUND, "fsa4480-i2c-handle"), (DP, "qcom,dp-aux-switch")]:
        handle, = cells(tree[path][key])
        check(refs.get(handle) == SWITCH, "switch reference")
    check(tree[DP].get("status") == b"disabled\0" and
          cells(tree[SOUND]["qcom,msm-mbhc-usbc-audio-supported"]) == (1,), "consumers")
    provider, line, flags = cells(tree[GOODIX]["goodix,gpio-irq"])
    check(tree[GOODIX]["compatible"] == b"goodix,fingerprint\0" and refs.get(provider) == TLMM
          and tree[TLMM]["compatible"] == b"qcom,lahaina-pinctrl\0"
          and cells(tree[TLMM]["#gpio-cells"]) == (2,) and tree[TLMM]["gpio-controller"] == b""
          and (line, flags) == (38, 0), "fingerprint")


def private(samples, merged, sources, work):
    for name, blob in [
        ("fsa4480-i2c.c", "8de987b2f0872d687503a8823d1ca0e4015eb9cc"),
        ("lahaina.c", "e9e60172d10e0ab98d1fb1b8311b670d38d8bd15"),
        ("dp_aux.c", "ae00856bb3da4367a7d211cd9bb888279e06dd7c"),
    ]:
        text = boot.source(boot.read(sources, name), blob)
        check("SPDX-License-Identifier: GPL-2.0-only" in text.splitlines()[0], "license")
    aml = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    for offset, body in zip((42850, 85748), templates(), strict=True):
        check(aml[offset:offset+len(body)] == body, "ACPI template")
    (work / "table.aml").write_bytes(aml)
    run(["iasl", "-d", "table.aml"], work)
    asl = boot.read(work, "table.dsl").decode()
    for token in ('Device (IC14)', 'Device (CFSA)', 'Name (_HID, "FSA04480")',
                  'Notify (\\_SB.CFSA, \\_SB.CCS2)', 'I2cSerialBusV2 (0x0042, ControllerInitiated, 0x000186A0,'):
        check(asl.count(token) == 1, "iasl " + token)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", asl, flags=re.S).split())
    controller = interfaces.block(clean, "Device", "IC14")
    child = interfaces.block(clean, "Device", "CFSA")
    check('Name (_HID, "QCOM1A10")' in controller and r'\_SB.PEP0' in controller
          and "0x00A94000, 0x00004000" in controller and "{ 0x00000186, }" in controller,
          "controller scope")
    check('Name (_HID, "FSA04480")' in child and r"\\_SB.IC14" in child
          and child.count(r"\\_SB.GIO0") == 2 and "{ 0x0026 }" in child and "{ 0x001A }" in child,
          "child scope")
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        raw = verify(data, digest)
        tree, = ufs.forest(raw)
        resources(tree)
        (work / "view.dtb").write_bytes(raw)

        def get(path, key):
            return tuple(map(int, run(["fdtget", "-t", "u", "view.dtb", path, key], work).split()))

        check(get(BUS, "reg") == (0xa94000, 0x4000) and get(BUS, "interrupts") == (0, 358, 4)
              and get(SWITCH, "reg") == (66,) and get(SWITCH, "phandle") ==
              get(DP, "qcom,dp-aux-switch") == get(SOUND, "fsa4480-i2c-handle")
              and get(GOODIX, "goodix,gpio-irq") == (*get(TLMM, "phandle"), 38, 0), "libfdt")
        for path, key, value, error in [
            (BUS, "interrupts", pack(">III", 0, 390, 4), "IRQ"),
            (SWITCH, "qcom,use-power-supply", pack(">I", 1), "switch"),
            (SOUND, "fsa4480-i2c-handle", tree[TLMM]["phandle"], "switch reference"),
            (DP, "status", b"okay\0", "consumers"),
            (GOODIX, "goodix,gpio-irq", tree[TLMM]["phandle"] + pack(">II", 26, 0), "fingerprint"),
            (BUS + "/alias@42", "reg", pack(">I", 66), "duplicate address"),
        ]:
            try:
                resources({**tree, path: {**tree.get(path, {}), key: value}})
            except ValueError as exc:
                check(str(exc) == error, "fault reason")
            else:
                raise ValueError("missed DT fault")
    print("three source pins, two templates, four trees, 24 DT faults rejected")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    data = b"\0" + b"".join(templates())
    check(len(data) == 125, "sample size")
    (work / "sample.inc").write_text("static uint8_t sample[] = {" + ",".join(map(str, data)) + "};\n")
    for name in ("accessory.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/accessory", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["accessory.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "accessory.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("nb != 23", "nb < 23", 2),
        ("ns != 101", "ns < 101", 2),
        ("0xa94000", "0xa90000", 3),
        ("!= 390", "!= 358", 3),
        ("!= 100000", "!= 400000", 3),
        ("!= 0x42", "!= 0x43", 3),
        ("38U : 26U", "26U : 38U", 3),
        ("i < 10", "i < 9", 4),
        ("p[35] == 1", "p[35] <= 1", 4),
        ("half(p + 14) == 23", "half(p + 14) <= 23", 4),
        ("half(s + 99) != 0x79", "s[99] != 0x79", 4),
        ("diff |= 16", "diff = 16", 5),
    ]:
        with mutant(work / "accessory.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "3559f5d809c155604c1c61caaf6850a7db469b2600aade90ea38a43cf617279a")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "accessory.c", "/Foaccessory.obj"], work)
    obj = (work / "accessory.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "accessory.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "accessory.obj"], work)
    check(symbols.split() == ["venus_accessory_diff"], "exports")
    verify(obj, "a3af2a5b1e0871c7a71eb64dcc7fe3c0355fb4f0d4043c24257629ec58994b78")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.private:
            private(*args.private, Path(tmp).resolve())
        matrix(Path(tmp).resolve())
