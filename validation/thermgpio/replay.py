"""Static thermal zone inventory and exact detached GPIO comparisons."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha1, sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

DIR = ROOT/"validation/thermgpio"
IDS = ("QCOM1AC8", "QCOM1AC9", "QCOM1ACA", "QCOM1ACB")
ZONES = ("TZ15", "TZ16", "TZ17", "TZ18")
PINS = (192, 256, 320, 384)
BODIES = (
    "7927245bd4d52529a1c72929b0a45b233f0c05f4a64b82e41cdd91671bdfae5a",
    "25832682efc98fd29762fdbb617507a6cf8aa46ad04bec675ce7164d21a0adb2",
    "bd57408f527fc9e391cd6428a1d83cb433579242f3688a1b9fcdea4b8d2ec8fc",
    "248606234e066ca457b8521880266a190350dc70a3e080754aba72a0e30eb289",
)


def models(path, pin, section):
    data = boot.read(path.parent, path.name)
    check(sha1(b"blob %d\0" % len(data) + data).hexdigest() == pin, "INF identity")
    text = data.decode("utf-16")
    rows = text.split("[" + section + ".NTARM64.10.0...16299]")[1].split("[")[0]
    return re.findall(r"%(\w+)(?:\.DeviceDesc)?%\s*=\s*(\w+),\s*ACPI\\(QCOM\w+)", rows)


def private(samples, pep, mdm, gpio, vector):
    p = models(pep, "5c16ce9397f73cffe0d783a86fdc21a2dda52794", "QC")
    m = models(mdm, "4f45703c3c062382394c50bbfade0249634471bd", "Standard")
    g = models(gpio, "9bceedfb11696d5afd455cafc1ac0eb36d785190", "Qualcomm")
    check(("PMIC", "Pep_Device", IDS[0]) in p, "PEP")
    raw = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    pm = interfaces.block(clean, "Device", "PM01")
    verify(pm.encode(), "ec3e4af01b7ecc51da686a0bdd6e3d70c037523372303d99be21275c89af0ff7")
    boot.sequence(pm, "QCOM1A2D", "_UID, One", "_DEP", "PMIC", "0x00000201")
    check(g == [("DeviceDesc", "PMIO_Inst", "QCOM1A2D")], "controller")
    groups = defaultdict(list)
    counts = Counter()
    local = []
    names = re.findall(r"ThermalZone \((\w+)\)", clean)
    check(len(names) == 32 and "_TMP" not in clean, "zone inventory")
    for name in names:
        body = interfaces.block(clean, "ThermalZone", name)
        hid, = re.findall(r'Name \(_HID, "(\w+)"\)', body)
        uid, = re.findall(r'Name \(_UID, (\w+)\)', body)
        groups[hid].append((name, uid))
        family, = ([label for label, install, key in p if key == hid and install == "Pep_Device"] +
                   ["MDM" for _, install, key in m if key == hid and install.startswith("ThermalMDM_")])
        counts[family] += 1
        if "_CRS" in body:
            local.append(name)
            idx = ZONES.index(name)
            verify(body.encode(), BODIES[idx])
            check((hid, uid, family) == (IDS[idx], "Zero", "PMIC"), "model")
            boot.sequence(body, "GpioInt (Edge, ActiveHigh, " + ("Shared" if idx else "Exclusive"),
                          "PullUp", "PM01", f"0x{PINS[idx]:04X}", "_DEP", "PEP0", "PMIC")
            offset = (0x16069, 0x162ba, 0x164c8, 0x166d6)[idx]
            check(raw[offset:offset+35] == vector[35*idx:35*(idx+1)], "descriptor")
    duplicates = {key: rows for key, rows in groups.items() if len(rows) > 1}
    check(duplicates == {"QCOM1A58": [("TZ0", "Zero"), ("TZ1", "One")],
                         "QCOM1A59": [("TZ2", "Zero"), ("TZ3", "One")],
                         "QCOM1A64": [("TZ59", "Zero"), ("TZ38", "Zero")]}, "collisions")
    check(tuple(local) == ZONES and counts == dict(TSENS=14, ADC=8, PMIC=4, BCL=1, MMRM=1, MDM=4),
          "reference families")
    print("32 zones", len(groups), "IDs", sorted(counts.items()))


def cases(work):
    source = verify(boot.read(DIR, "pins.asl"),
                    "0b422a86d13c84358041b2c880386849ca60bcfd02905360ef077026ba0f8452")
    (work/"pins.asl").write_bytes(source)
    run(["iasl", "pins.asl"], work)
    aml = verify(boot.read(work, "pins.aml"),
                 "e7a83da35cd2008e704985cfbacc9d6d9ce40a152079688534e14cb816678839")
    data = ('static char ids[][9] = {"' + '","'.join(IDS) + '"};\n'
            "static const int pins[] = {" + ",".join(map(str, PINS)) + "};\n"
            "static uint8_t raw[] = {" + ",".join(map(str, aml[-142:])) + "};\n").encode()
    (work/"vectors.inc").write_bytes(data)
    verify(data, "d2fc3933b8b9deaa064fd19749093e156b08ff07bfc171fa8da9ae9c49c1431e")
    print("vectors", sha256(data).hexdigest())
    return aml[-142:-2]


def exercise(work):
    for name in ("pins.c", "test_pins.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_pins.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "pins.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "pins.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("length != 8", "length > 8", 1),
        ("length != 8", "length < 8", 1),
        ("uid != 0", "(uint8_t)uid != 0", 1),
        ("bytes != 35", "bytes < 35", 1),
        ("bytes != 35", "bytes > 35", 2),
        ("i < 7", "i < 6", 5),
        ("slot ? 9u : 1u", "slot ? 1u : 9u", 2),
        ("word(p+23)", "p[23]", 6),
        ("word(p+14)", "p[14]", 4),
        ("word(p+21)", "p[21]", 4),
        ("i < sizeof", "i + 1 < sizeof", 4),
        ("p[16] ||", "p[16] > 1 ||", 4),
    ]:
        with mutant(work/"pins.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "pins.c", "/Fopins.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "pins.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_thermal_pin" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "pins.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        pair = cases(Path(tmp))
        if args.private:
            private(*args.private, pair)
        exercise(Path(tmp))
