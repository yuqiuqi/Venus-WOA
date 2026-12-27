"""R01 and R03. Passive amplifier resource comparison. No I2C transactions."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

AMP = "/soc/i2c@a80000"
ALT = "/soc/i2c@a94000"
TLMM = "/soc/pinctrl@f000000"
GIC = "/soc/interrupt-controller@17a00000"
SOUND = "/soc/qcom,msm-audio-apr/qcom,q6core-audio/sound"
PAIR = {64: (15, 44), 66: (42, 116)}


def board(tree):
    refs = ufs.index(tree)
    root, = cells(tree["/"]["interrupt-parent"])
    gpio, gic = tree[TLMM], tree[GIC]
    check(refs.get(root) == GIC and gic["compatible"] == b"arm,gic-v3\0" and
          gic["interrupt-controller"] == b"" and cells(gic["#interrupt-cells"]) == (3,) and
          "interrupt-parent" not in tree["/soc"] and "interrupt-map" not in tree["/soc"], "GIC")
    check(gpio["compatible"] == b"qcom,lahaina-pinctrl\0" and
          gpio["gpio-controller"] == gpio["interrupt-controller"] == b"" and
          cells(gpio["#gpio-cells"]) == cells(gpio["#interrupt-cells"]) == (2,), "TLMM")
    check(not any(k.startswith("i2c") for k in tree["/aliases"]), "alias")
    sound = tree[SOUND]
    check(sound["compatible"] == b"qcom,lahaina-asoc-snd\0" and
          "qcom,msm-is-mars" not in sound, "machine")
    for path, base, spi in [(AMP, 0xa80000, 353), (ALT, 0xa94000, 358)]:
        bus = tree[path]
        check(bus["compatible"] == b"qcom,i2c-geni\0" and bus["status"] == b"ok\0" and
              cells(bus["reg"]) == (base, 16384) and cells(bus["interrupts"]) == (0, spi, 4)
              and cells(bus["#address-cells"]) == (1,) and cells(bus["#size-cells"]) == (0,)
              and "interrupt-parent" not in bus and "interrupts-extended" not in bus, "bus")
    switch = tree[ALT + "/fsa4480@42"]
    check(switch["compatible"] == b"qcom,fsa4480-i2c\0" and cells(switch["reg"]) == (66,),
          "separate switch")
    check({k for k in tree if k.rpartition("/")[0] == AMP and "reg" in tree[k]} ==
          {f"{AMP}/cs35l41@{a:x}" for a in PAIR}, "endpoint inventory")
    for address, (reset, irq) in PAIR.items():
        child = tree[f"{AMP}/cs35l41@{address:x}"]
        h, line, flags = cells(child["reset-gpios"])
        check(child["compatible"] == b"cirrus,cs35l41\0" and cells(child["reg"]) == (address,)
              and child.get("status") == (b"ok\0" if address == 64 else None), "endpoint")
        check(refs.get(h) == TLMM and cells(child["interrupt-parent"]) == (h,) and
              (line, flags) == (reset, 0) and cells(child["interrupts"]) == (irq, 8) and
              "interrupts-extended" not in child, "GPIO pair")
        check(child.get("cirrus,right-channel-amp") == (b"" if address == 64 else None)
              and child.get("sound-name-prefix") == (None if address == 64 else b"RCV\0"), "labels")


def declarations(text):
    check(text.count('"QCOM1A10"') == 3, "controller inventory")
    for name, base, irq in [("I2C5", 0x990000, 637), ("IC14", 0xa94000, 390),
                            ("IC18", 0x884000, 615)]:
        block = interfaces.block(text, "Device", name)
        check('Name (_HID, "QCOM1A10")' in block and r"\_SB.PEP0" in block and
              f"Memory32Fixed (ReadWrite, 0x{base:08X}, 0x00004000," in block and
              f"{{ 0x{irq:08X}, }}" in block, "controller")
    switch = interfaces.block(text, "Device", "CFSA")
    check('Name (_HID, "FSA04480")' in switch and
          r'I2cSerialBusV2 (0x0042, ControllerInitiated, 0x000186A0, AddressingMode7Bit, "\\_SB.IC14"'
          in switch and text.count("I2cSerialBusV2 (0x0042,") == 1, "switch resource")


def generic(text):
    for index, base, spi in [(8, "a80000", 353), (13, "a94000", 358)]:
        sections = text.split(f"i2c{index}: i2c@{base} {{")
        check(len(sections) == 2, "generic controller")
        block = sections[1].split("};")[0]
        check(f"reg = <0 0x00{base} 0 0x4000>;" in block and
              f"interrupts = <GIC_SPI {spi} IRQ_TYPE_LEVEL_HIGH>;" in block, "generic mapping")


def private(samples, merged, source):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        name = "venus-dsdt.aml"
        (work / "ref.aml").write_bytes(verify(boot.read(samples, name), ufs.PINS[name]))
        run(["iasl", "-d", "ref.aml"], work)
        asl = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", asl, flags=re.S).split())
    declarations(clean)
    for token in ("QCOM1A10", "FSA04480", "0x00A94000", "0x00000186", r"\\_SB.IC14"):
        reject(declarations, clean.replace(token, "unknown"))
    dts = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    generic(dts)
    for token in ("GIC_SPI 353", "GIC_SPI 358", "0x00a80000", "0x00a94000"):
        reject(generic, dts.replace(token, "unknown"))
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        board(tree)
        faults = [(AMP, "reg", tree[ALT]["reg"]), (AMP, "interrupts", tree[ALT]["interrupts"]),
                  ("/aliases", "i2c1", AMP.encode() + b"\0"), (SOUND, "qcom,msm-is-mars", b"")]
        for address in PAIR:
            path = f"{AMP}/cs35l41@{address:x}"
            other = tree[f"{AMP}/cs35l41@{address ^ 2:x}"]
            for key in ("reg", "reset-gpios", "interrupts"):
                faults.append((path, key, other[key]))
            faults.extend([(path, "compatible", b"qcom,fsa4480-i2c\0"),
                           (path, "interrupt-parent", tree[GIC]["phandle"]),
                           (path, "status", b"disabled\0"), (path, "sound-name-prefix", b"X\0")])
        for path, key, bad in faults:
            reject(board, {**tree, path: {**tree[path], key: bad}})
    print("Four trees, DSDT and generic DTS, 81 negatives")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("amps.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/amps", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["amps.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "amps.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != 96", "size < 96", 1),
        ("size != 96", "size > 96", 1),
        ("!tlmm", "tlmm == 17", 2),
        ("tlmm == UINT32_MAX", "tlmm == 17", 2),
        ("first == second", "first == 2", 3),
        ("return first;", "return second;", 2),
        ("cell(p) !=", "cell(p) <", 4),
        ("cell(p+4) !=", "cell(p+4) <", 4),
        ("cell(p+8) != 0", "cell(p+8) == 17", 4),
        ("cell(p+12) !=", "cell(p+12) <", 4),
        ("cell(p+16) !=", "cell(p+16) <", 4),
        ("cell(p+24) !=", "cell(p+24) <", 4),
        ("cell(p+32) != 0", "cell(p+32) == 17", 4),
        ("cell(p+36) !=", "cell(p+36) <", 4),
        ("cell(p+44) !=", "cell(p+44) <", 4),
        ("address == 0x40", "address >= 0x40", 4),
        ("address == 0x42", "address >= 0x42", 4),
        ("reset == 15", "reset >= 15", 4),
        ("reset == 42", "reset >= 42", 4),
        ("irq == 44", "irq >= 44", 4),
        ("irq == 116", "irq >= 116", 4),
        ("second < 0", "second == 2", 4),
    ]:
        with mutant(work / "amps.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "71c326c636a4eee447d2760f19832372d59094e7698f084c1ffb02ad78a17443")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "amps.c", "/Foamps.obj"], work)
    obj = (work / "amps.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "amps.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "amps.obj"], work)
    check(symbols.split() == ["venus_amp_pair"], "exports")
    verify(obj, "35040f19ebb8aaeb56caf7348649ed3ff59b3c381bddd002b0a64190f767311b")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
