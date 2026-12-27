"""A06. Compare ordered GIO0 numbers with PDC projections, without binding."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from contracts.banks.replay import template
from contracts.gpio.replay import classify
from platform_checks.pdc.replay import PDC, RANGES, compare
from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify


def projection(pairs):
    # Invert the ranges, then look up the TLMM line by parent input.
    inputs = {}
    for start, spi, length in RANGES:
        inputs.update(zip(range(spi+32, spi+32+length), range(start, start+length)))
    inverse = {pin: line for line, pin in pairs}
    check(len(inputs) == 168 and len(inverse) == len(set(inverse.values())) == len(pairs),
          "ambiguous reference")
    return {gsi: inverse[pin] for gsi, pin in inputs.items() if pin in inverse}


def private(samples, merged, vendor, upstream):
    def mapping(folder, name, oid, symbol):
        source = boot.source(boot.read(folder, name), oid)
        body = source.split(symbol + "[] = {")[1].split("};")[0]
        rows = re.findall(r"\{\s*(\d+),\s*(\d+)\s*\}", body)
        check(len(rows) == body.count("{") == 79, "pair inventory")
        return [(int(line), int(pin)) for line, pin in rows]

    pairs = mapping(vendor, "pinctrl-lahaina.c", "ca7b3e63c14532014977068913cb2765218f311d",
                    "lahaina_pdc_map")
    check(pairs == mapping(upstream, "pinctrl-sm8350.c",
                           "8bd278c97171bf31aa9c6e37353ea4d810f0ea96", "sm8350_pdc_map"),
          "wake map drift")
    for i in range(4):
        name = f"m{i-1}.dtb" if i else "venus-android.dtb"
        data = boot.read(merged if i else samples, name)
        tree, = ufs.forest(verify(data, boot.MERGED[i-1] if i else ufs.PINS[name]))
        compare(tree)
        tlmm = tree["/soc/pinctrl@f000000"]
        parent, = cells(tlmm["wakeup-parent"])
        check(tlmm["compatible"] == b"qcom,lahaina-pinctrl\0" and
              ufs.index(tree)[parent] == PDC and cells(tlmm["interrupts"]) == (0, 208, 4),
              "TLMM parent")
        for props in tree.values():
            for value in props.values():
                check(b"gpio169\0" not in value and
                      tlmm["phandle"] + (169).to_bytes(4, "big") not in value, "line marker")
    name = "venus-dsdt.aml"
    aml = verify(boot.read(samples, name), ufs.PINS[name])
    slots = template(aml[60297:60297+131])
    routes = projection(pairs)
    hits = [(i, gsi, routes[gsi]) for i, (_, gsi) in enumerate(slots) if gsi in routes]
    check(hits == [(5, 552, 169)] and (169, 70) in pairs, "slot intersection")
    pins = [pin for kind, _, pin, _ in classify(aml) if kind == 0]
    check(len(pins) == 17 and 169 not in pins, "GpioInt inventory")
    print("Four trees, ordered intersections", hits)
    return pairs


def fixture(work, pairs):
    lookup = projection(pairs)
    expected = [lookup.get(i, -2) for i in range(32, 1020)]
    results = [-3 if x in range(52, 60) else x for x in expected]
    text = ("static const uint32_t ranges[][3] = {" +
            ",".join("{%d,%d,%d}" % row for row in RANGES) + "};\n" +
            "static const uint32_t pairs[][2] = {" +
            ",".join("{%d,%d}" % row for row in pairs) + "};\n" +
            "static const int expected[] = {" + ",".join(map(str, results)) + "};\n")
    (work/"integration/wake.inc").write_bytes(text.encode())
    print(len(pairs), "pairs, 988 projections", sha256(text.encode()).hexdigest())


def exercise(work, pairs):
    for name in ("integration/wake.c", "integration/wake.h", "integration/test_wake.c",
                 "integration/requirements.h", "integration/venus_offline.h",
                 "platform_checks/pdc/pdc.c", "tests/linux_start.S",
                 *(f"tools/{s}.h" for s in "battery buttons camera finger gamut gpi h4 haptic layout nfc panel pci_intx rtc storage swr tm7 ufs_clock usb_irq".split())):
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.relative_to(work), dest.name))
    fixture(work, pairs)
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/wake.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_wake.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "platform_checks/pdc/pdc.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "platform_checks/pdc/pdc.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("j = 0;", "j = i ? i-1 : 0;", 6),
        ("gsi < 32", "gsi < 31", 1),
        ("gsi > 1019", "gsi > 1020", 1),
        ("!count || ", "", 1),
        ("line > 202", "line > 203", 3),
        ("pairs[j][0] == line || ", "", 2),
        (" || pairs[j][1] == pin", "", 2),
        ("if (spi < 0)", "if (spi == -1)", 1),
        ("answer = line", "return line", 1),
        ("+ 32 == gsi", "+ 31 == gsi", 5),
        ("line >= 52", "line > 52", 5),
        ("line <= 59", "line < 59", 5),
        ("? -3", "? -2", 5),
        ("(int)line", "(int)pin", 5),
        ("i < count;", "i + 1 < count;", 1),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "wake.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "447ef47559aed2925ff6dce265e5e538efb6127c5c6d887f51ca494a52a8dc81")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(nm+["--defined-only", name], work).split() == ["venus_wake_line"], "definition")
    check(run(nm+["--undefined-only", name], work).split() == ["venus_pdc_spi"], "dependency")
    print(name, sha256(obj).hexdigest(), "venus_wake_line requires venus_pdc_spi")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", nargs=4, type=Path)
    args = parser.parse_args()
    pairs = private(*args.private) if args.private else [(i, 167-i) for i in range(168)]
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), pairs)
