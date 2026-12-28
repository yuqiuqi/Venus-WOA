"""Compare detached BCL declarations. No device, firmware or charging operations."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify
from validation.thermgpio.replay import models

DIR = ROOT/"validation/bcl"


def dt(work, data, names, events):
    tree, = ufs.forest(data)
    bus = "/soc/qcom,spmi@c440000"
    controller = tree[bus]
    check(controller["compatible"] == b"qcom,spmi-pmic-arb\0" and
          controller["interrupt-controller"] == b"" and
          cells(controller["#interrupt-cells"]) == (4,), "arbiter")
    parents = [bus + "/qcom,pm8350c@2", bus + "/qcom,pm8350b@3"]
    check(sorted(k for k, p in tree.items()
                 if b"qcom,bcl-v5" in p.get("compatible", b"").split(b"\0")) ==
          sorted(k + "/bcl@4700" for k in parents), "inventory")
    (work/"input.dtb").write_bytes(data)
    for sid, parent in enumerate(parents, 2):
        node = parent + "/bcl@4700"
        child = tree[node]
        check(all(key not in tree[k] for k in (node, parent)
                  for key in ("interrupt-parent", "interrupts-extended", "#interrupt-cells",
                              "interrupt-map", "status")), "parent walk")
        check(cells(tree[parent]["reg"]) == (sid, 0) and
              cells(child["reg"]) == (0x4700, 0x100), "register identity")
        for field, expected in (("interrupt-names", names), ("interrupts", events[sid-2])):
            line = run(["fdtget", "-t", "bx", "input.dtb", node, field], work)
            check(bytes(int(x, 16) for x in line.split()) == child[field] == expected, field)


def private(samples, merged, pep, pair):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
            data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
            dt(work, verify(data, pin), *pair)
        raw = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    zone = interfaces.block(clean, "ThermalZone", "TZ13")
    verify(zone.encode(), "5e806985aa1652bbba6290f2c3e021cbd0d1bcdf6358a10fec45d4100d957c52")
    boot.sequence(zone, "QCOM1A57", "_DEP", "PEP0", "BCL1")
    check(("BCL", "Pep_Device", "QCOM1A57") in
          models(pep, "5c16ce9397f73cffe0d783a86fdc21a2dda52794", "QC"), "PEP model")
    device = interfaces.block(clean, "Device", "BCL1")
    verify(device.encode(), "f48376b4a86c1aa4c3612f91bd612999ac8ff56d7a35e1e16fef9555e023d704")
    boot.sequence(device, "QCOM1A77", "_DEP", "PMIC", "_CRS", "BCLQ")
    pins = re.findall(r"GpioInt \(Edge, (\w+), Shared, PullUp,[^)]*PM01[^)]*\) \{ (0x\w+) \}", device)
    check(pins == [("ActiveLow" if i == 0 else "ActiveHigh", f"0x{base+i:04X}")
                   for base in (264, 528) for i in range(4)], "pin list")
    labels = re.findall(r'"(PM\d_BCLBIG_\w+)"', device)
    check(labels == [f"PM{n}_BCLBIG_{end}" for n in (3, 7)
                     for end in ("LVL0", "LVL1", "LVL2", "BAN")], "label list")
    print("4 DTs, 6 named interrupts each, 8 ACPI pins, 8 labels, translation UNKNOWN")


def cases(work):
    def array(data):
        return "{" + ",".join(map(str, data)) + "}"

    names = b"bcl-lvl0\0bcl-lvl1\0bcl-lvl2\0"
    events = [b"".join(pack(">4I", sid, 71, level, 0) for level in range(3))
              for sid in (2, 3, 4, 1)]
    data = ("static const int expected[] = {583,839};\n" +
            "static uint8_t names[49] = " + array(names) + ";\n" +
            "static uint8_t events[][49] = {" + ",".join(map(array, events)) + "};\n").encode()
    verify(data, "1e921c4ff92b68fa33b12a8c5c5d7606e255edf4c3c5d05409165e3e9bc6134a")
    (work/"cases.inc").write_bytes(data)
    print("vectors", sha256(data).hexdigest())
    return names, events[:2]


def exercise(work):
    for name in ("levels.c", "test_levels.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_levels.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "levels.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "levels.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("sid << 8", "sid << 7", 1),
        ("chars != sizeof", "chars < sizeof", 2),
        ("chars != sizeof", "chars > sizeof", 2),
        ("bytes != 48", "bytes > 48", 2),
        ("bytes != 48", "bytes < 48", 2),
        ("sid < 2", "sid < 1", 6),
        ("sid > 3", "sid > 4", 6),
        ("i < sizeof", "i+1 < sizeof", 4),
        ("i < 3", "i < 2", 5),
        ("cell(p) != sid", "(uint8_t)cell(p) != sid", 5),
        ("cell(p+4) !=", "(uint8_t)cell(p+4) !=", 5),
        ("cell(p+8) !=", "(uint8_t)cell(p+8) !=", 5),
        ("cell(p+12) !=", "(uint8_t)cell(p+12) !=", 5),
    ]:
        with mutant(work/"levels.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "levels.c", "/Folevels.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "levels.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_bcl_ppid" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "levels.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        pair = cases(Path(tmp))
        if args.private:
            private(*args.private, pair)
        exercise(Path(tmp))
