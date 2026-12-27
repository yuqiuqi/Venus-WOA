"""Offline P06/P07 routing comparison. No register access."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify, cells
from contracts.video.replay import reject

RANGES = ((0, 480, 40), (40, 140, 14), (54, 263, 1), (55, 306, 4),
          (59, 312, 3), (62, 374, 2), (64, 434, 2), (66, 438, 3),
          (69, 86, 1), (70, 520, 54), (124, 609, 31), (155, 63, 1), (156, 716, 12))
PDC = "/soc/interrupt-controller@b220000"
GIC = "/soc/interrupt-controller@17a00000"
CONTROLLERS = ("/soc/tsens@c222000", "/soc/tsens@c223000")
PAIRS = {(c, i) for c, count in enumerate((15, 14)) for i in range(count)}
PINS = ((26, 28, 20), (27, 29, 21))


def generate(work):
    table = {}
    for pin, spi, length in RANGES:
        table.update(zip(range(pin, pin+length), range(spi, spi+length)))
    check(set(table) == set(range(168)) and len(set(table.values())) == 168, "coverage")
    check([[table[p] for p in pins] for pins in PINS] ==
          [[506, 508, 500], [507, 509, 501]], "parent cells")
    rows = ",".join("{%d,%d,%d}" % row for row in RANGES)
    expected = ",".join(str(table[i]) for i in range(168))
    (work / "cases.inc").write_text(
        "static const uint32_t ranges[][3] = {" + rows + "};\n"
        "static const int expected[] = {" + expected + "};\n")


def compare(tree):
    refs = ufs.index(tree)
    bus, pdc, gic = (tree[k] for k in ("/soc", PDC, GIC))
    check(cells(tree["/"]["#address-cells"]) == (2,) and
          cells(bus["#address-cells"]) == cells(bus["#size-cells"]) == (1,) and
          cells(bus["ranges"]) == (0, 0, 0, 0xffffffff), "bus")
    handle, = cells(pdc["interrupt-parent"])
    check(refs.get(handle) == GIC and gic["compatible"] == b"arm,gic-v3\0" and
          cells(gic["#interrupt-cells"]) == (3,) and
          gic["interrupt-controller"] == pdc["interrupt-controller"] == b"", "GIC")
    check(pdc["compatible"] == b"qcom,lahaina-pdc\0" and
          cells(pdc["reg"]) == (0xb220000, 0x30000, 0x17c000f0, 0x60) and
          cells(pdc["#interrupt-cells"]) == (2,) and
          cells(pdc["qcom,pdc-ranges"]) == sum(RANGES, ()), "PDC")
    check({p for p, d in tree.items() if b"qcom,tsens24xx" in
           d.get("compatible", b"").split(b"\0")} == set(CONTROLLERS), "inventory")
    for c, path in enumerate(CONTROLLERS):
        unit = tree[path]
        check(unit["compatible"] == b"qcom,tsens24xx\0" and
              cells(unit["#thermal-sensor-cells"]) == (1,) and
              unit["reg-names"] == b"tsens_srot_physical\0tsens_tm_physical\0" and
              cells(unit["reg"]) == (0xc222000 + c*4096, 8, 0xc263000 + c*8192, 511) and
              not {"interrupt-parent", "interrupts", "status"} & unit.keys(), "controller")
        irq = cells(unit["interrupts-extended"])
        check(unit["interrupt-names"] == b"tsens-upper-lower\0tsens-critical\0tsens-0C\0"
              and len(irq) == 9 and irq[1::3] == PINS[c] and irq[2::3] == (4, 4, 4)
              and all(refs.get(h) == PDC for h in irq[::3]), "route")
    zones = {}
    for path, props in tree.items():
        if "thermal-sensors" not in props:
            continue
        values = cells(props["thermal-sensors"])
        check(len(values) >= 1, "empty reference")
        node = refs.get(values[0])
        if node in CONTROLLERS:
            check(len(values) == 2, "sensor index")
            zones[path] = CONTROLLERS.index(node), values[1]
    check(set(zones.values()) == PAIRS and len(zones) == 49 and
          {p for p, pair in zones.items() if pair == (1, 7)} ==
          {"/soc/thermal-zones/ddr-usr", "/soc/thermal-zones/pop-mem-step"}, "sensor inventory")


def upstream(text):
    # Fixed source revision only. Match the labeled nodes, not arbitrary DTS.
    pdc = text.split("pdc: interrupt-controller@b220000 {", 1)[-1].split("};", 1)[0]
    ranges = pdc.partition("qcom,pdc-ranges = ")[2].partition(";")[0]
    check(tuple(map(int, re.findall(r"\d+", ranges))) == sum(RANGES, ()) and
          "interrupt-parent = <&intc>;" in pdc, "reference PDC")
    for c, address in enumerate(("c263000", "c265000")):
        label = f"tsens{c}: thermal-sensor@{address} {{"
        check(text.count(label) == 1, "reference label")
        block = text.split(label)[1].split("};", 1)[0]
        check(re.findall(r"<&pdc (\d+) IRQ_TYPE_LEVEL_HIGH>", block) ==
              list(map(str, PINS[c][:2])) and block.count("&pdc") == 2 and
              'interrupt-names = "uplow", "critical";' in block and
              f"#qcom,sensors = <{15-c}>;" in block and
              re.findall(r"<0 (0x\w+) 0 (0x\w+)>", block) ==
              [("0x0"+address, "0x1ff"), (f"0x0c22{2+c}000", "0x8")], "reference controller")
    pairs = re.findall(r"thermal-sensors = <&tsens(\d+) (\d+)>;", text)
    check(len(pairs) == 29 and {(int(c), int(i)) for c, i in pairs} == PAIRS, "reference pairs")


def private(samples, merged, source):
    dts = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    upstream(dts)
    for token in ("0 480 40", "pdc 26 IRQ_TYPE_LEVEL_HIGH", "0x0c223000", "&tsens1 13"):
        reject(upstream, dts.replace(token, "invalid"))
    for i in range(4):
        name = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        blob = verify(boot.read(samples if not i else merged, name),
                      ufs.PINS[name] if not i else boot.MERGED[i-1])
        tree, = ufs.forest(blob)
        compare(tree)
        first, second = CONTROLLERS
        zone = "/soc/thermal-zones/ddr-usr"
        irq = tree[first]["interrupts-extended"]
        for node, key, value in [
            (PDC, "interrupt-parent", tree[first]["phandle"]),
            (PDC, "qcom,pdc-ranges", tree[PDC]["qcom,pdc-ranges"][:-4]),
            (GIC, "#interrupt-cells", pack(">I", 2)),
            (first, "reg", tree[second]["reg"]), (first, "reg-names", b""),
            (second, "interrupts", b""), (second, "status", b"disabled\0"),
            (first, "interrupts-extended", irq[:-12]),
            (first, "interrupts-extended", tree[GIC]["phandle"] + irq[4:]),
            (first, "interrupts-extended", irq[:4] + pack(">I", 506) + irq[8:]),
            (first, "interrupts-extended", irq[:-4] + pack(">I", 1)),
            (second, "interrupt-names", b""),
            (zone, "thermal-sensors", tree[second]["phandle"] + pack(">I", 14)),
            (zone, "thermal-sensors", tree[first]["phandle"] + pack(">I", 7)),
        ]:
            reject(compare, {**tree, node: {**tree[node], key: value}})
    print("Four trees, 49 references, 29 controller/index pairs, Linux reference, 60 negatives")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("pdc.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/pdc", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["pdc.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "pdc.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("!count", "count == 15", 1),
        ("!n ||", "n == 169 ||", 2),
        ("x < end", "x + 1 < end", 2),
        ("y < limit", "y + 1 < limit", 2),
        ("i < count", "i + 1 < count", 2),
        ("pin >= a", "pin > a", 3),
        ("pin < end", "pin <= end", 4),
        ("b + (pin - a)", "b", 3),
        ("int result = -2", "int result = 0", 4),
    ]:
        with mutant(work / "pdc.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "19320bc5af988a7f095038297e87df78d9df0d02c96f443b88fe2d03e13889d9")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "pdc.c", "/Fopdc.obj"], work)
    obj = (work / "pdc.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "pdc.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "pdc.obj"], work)
    check(symbols.split() == ["venus_pdc_spi"], "exports")
    verify(obj, "9b4f9ee33bb27afeacbc7c7814d1b7b4f824926eb4f6d0e3ab2796513e37ac07")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
