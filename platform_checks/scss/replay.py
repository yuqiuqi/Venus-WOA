"""S01-S05 and R02. Compare reference SCSS and normalized GIC resources."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.pdc import replay as pdc
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

TX = "/soc/qcom,msm-audio-apr/qcom,q6core-audio/bolero-cdc/tx-macro@3220000/tx_swr_master"
LOADER = "/soc/qcom,ssc@5c00000"
SENSORS = "/soc/qcom,msm-ssc-sensors"
SMP = "/soc/qcom,smp2p-dsps/slave-kernel"
RESOURCE = pack("<BHBBIBB", 137, 6, 3, 1, 198, 121, 0)


def generate(work):
    # Construct the entire supported language for each side independently.
    aml = {pack("<BHBBIBB", 137, 6, flags, 1, gsi, 121, 0): (gsi, flags == 3)
           for gsi in range(32, 1020) for flags in (1, 3)}
    dt = {pack(">III", 0, spi, flags): (gsi, flags == 1)
          for spi, gsi in enumerate(range(32, 1020)) for flags in (1, 4)}
    reverse = {v: k for k, v in dt.items()}
    rows = []
    outcomes = set()

    def add(a, b):
        if a not in aml or b not in dt:
            result = -1
        else:
            x, y = aml[a]
            u, v = dt[b]
            result = int(x != u) + 2*int(y != v)
        outcomes.add(result)
        rows.append("{{" + ",".join(map(str, a + b)) + "}," + str(result) + "},")

    for a, (number, edge) in aml.items():
        add(a, reverse[number, edge])
        add(a, reverse[number, not edge])
        other = 32 if number == 1019 else number + 1
        add(a, reverse[other, edge])
        add(a, reverse[other, not edge])
    for edge in (True, False):
        for gsi in (31, 1020):
            add(pack("<BHBBIBB", 137, 6, 3 if edge else 1, 1, gsi, 121, 0), reverse[198, edge])
        for spi in (988, 0xffffffff):
            add(RESOURCE, pack(">III", 0, spi, 1 if edge else 4))
    base = RESOURCE + pack(">III", 0, 166, 4)
    for i, initial in enumerate(base):
        for value in range(256):
            if value != initial:
                altered = base[:i] + bytes([value]) + base[i+1:]
                add(altered[:11], altered[11:])
    check(len(rows) == 13777 and outcomes == {-1, 0, 1, 2, 3}, "case count")
    ranges = ",".join("{%d,%d,%d}" % r for r in pdc.RANGES)
    (work / "cases.inc").write_text(
        "static const uint32_t ranges[][3] = {" + ranges + "};\n"
        "static const struct { uint8_t data[23]; int result; } rows[] = {\n"
        + "\n".join(rows) + "\n};\n")


def compare(tree):
    pdc.compare(tree)
    refs = ufs.index(tree)
    ssc, sensors, tx = (tree[k] for k in (LOADER, SENSORS, TX))
    check(ssc["compatible"] == b"qcom,pil-tz-generic\0" and
          sensors["compatible"] == b"qcom,msm-ssc-sensors\0" and
          ssc["status"] == sensors["status"] == b"ok\0" and
          ssc["qcom,firmware-name"] == sensors["qcom,firmware-name"] == b"slpi\0" and
          cells(ssc["reg"]) == (0x5c00000, 0x4000), "loader identity")
    check("interrupts" not in tx and "interrupts" not in ssc and
          tx["compatible"] == b"qcom,swr-mstr\0" and
          tx["interrupt-names"] == b"swr_master_irq\0swr_wake_irq\0", "audio identity")
    g, kind, spi, flags, parent, wake, sense = cells(tx["interrupts-extended"])
    check(refs.get(g) == pdc.GIC and refs.get(parent) == pdc.PDC and
          (kind, spi, flags, wake, sense) == (0, 166, 4, 130, 4), "TX routes")
    route = cells(ssc["interrupts-extended"])
    check(ssc["interrupt-names"] == b"qcom,wdog\0qcom,err-fatal\0qcom,proxy-unvote\0"
          b"qcom,err-ready\0qcom,stop-ack\0" and len(route) == 15 and
          refs.get(route[0]) == pdc.PDC and route[1:3] == (9, 4) and
          cells(tree[SMP]["#interrupt-cells"]) == (2,) and
          all(refs.get(h) == SMP for h in route[3::3]) and
          route[4::3] == (0, 2, 1, 3) and route[5::3] == (0,)*4, "SSC routes")


def declarations(clean):
    scss = interfaces.block(clean, "Device", "SCSS")
    sen2 = interfaces.block(clean, "Device", "SEN2")
    check('Name (_HID, "QCOM1A93")' in sen2 and 'Name (_CID, "QCOM1A67")' in sen2
          and r"\_SB.SCSS" in sen2 and 'Name (_HID, "QCOM1A1F")' in scss and
          "Interrupt (ResourceConsumer, Edge, ActiveHigh, Exclusive, ,, ) { 0x000000C6, }"
          in scss, "ACPI identity")
    verify(scss.encode(), "6675f495ebbf6a7abf28155a217197118618c6a8e0cb1b28a8dff71ea899db0f")
    verify(sen2.encode(), "a455236a0a508955e22479598d58b058c6246ff04b310ae6baaba279644b00d3")


def upstream(text):
    pdc.upstream(text)
    block = text.partition("slpi: remoteproc@5c00000 {")[2].partition("};")[0]
    check('compatible = "qcom,sm8350-slpi-pas";' in block and
          'interrupt-names = "wdog",' in block and
          "interrupts-extended = <&pdc 9 IRQ_TYPE_EDGE_RISING>," in block, "upstream watchdog")


def private(samples, merged, source):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    check(raw[43537:43548] == RESOURCE and raw.count(RESOURCE) == 1, "SCSS template")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    declarations(clean)
    for token in ("QCOM1A67", "QCOM1A93", "QCOM1A1F", "0x000000C6", "Edge"):
        reject(declarations, clean.replace(token, "unknown"))
    ref = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    upstream(ref)
    reject(upstream, ref.replace("pdc 9 IRQ_TYPE_EDGE_RISING", "pdc 9 IRQ_TYPE_LEVEL_HIGH"))
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        compare(tree)
        key = "interrupts-extended"
        tx, wd = tree[TX][key], tree[LOADER][key]
        for path, field, value in [
            (TX, key, wd[:4] + tx[4:]), (TX, key, tx[:8] + pack(">I", 198) + tx[12:]),
            (TX, key, tx[:12] + pack(">I", 1) + tx[16:]), (TX, key, tx[:16]),
            (TX, "interrupt-names", b"swr_master_irq\0"), (TX, "interrupts", b""),
            (LOADER, key, tx[:4] + wd[4:]), (LOADER, key, wd[:8] + pack(">I", 1) + wd[12:]),
            (LOADER, key, wd[:15] + wd[16:]), (SENSORS, "qcom,firmware-name", b"adsp\0"),
        ]:
            reject(compare, {**tree, path: {**tree[path], field: value}})
    print("SCSS, SEN2, TX, SSC, four trees and Linux reference, 46 rejected changes")


def templates(work):
    blocks = []
    for name, trigger in (("EDG0", "Edge"), ("LVL0", "Level")):
        blocks.append(f"Name ({name}, ResourceTemplate () {{ "
                      f"Interrupt (ResourceConsumer, {trigger}, ActiveHigh, Exclusive) {{198}} }})")
    (work / "probe.asl").write_text(
        'DefinitionBlock ("", "SSDT", 2, "VENUS", "IRQCHECK", 1) {\n'
        + "\n".join(blocks) + "\n}\n")
    run(["iasl", "probe.asl"], work)
    data = boot.read(work, "probe.aml")
    check(data.count(RESOURCE) == data.count(RESOURCE[:3] + b"\x01" + RESOURCE[4:]) == 1,
          "synthetic descriptor encoding")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    templates(work)
    generate(work)
    for name in ("scss.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/scss", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    (work / "pdc.c").write_bytes(boot.read(ROOT / "platform_checks/pdc", "pdc.c"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["scss.c", "pdc.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "scss.c", "pdc.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("return delta;", "return delta == 1 ? 0 : delta;", 3),
        ("gsi > 1019", "gsi > 1020", 3),
        ("spi > 987", "spi > 988", 3),
        ("na != 11", "na < 11", 1),
        ("nd != 12", "nd < 12", 1),
        ("a[0] != 137", "a[0] == 138", 3),
        ("a[4] != 1", "a[4] == 2", 3),
        ("a[10] != 0", "a[10] == 1", 3),
        ("gsi < 32", "gsi <= 32", 3),
        ("gsi > 1019", "gsi >= 1019", 3),
        ("spi > 987", "spi >= 987", 3),
        ("kind != 0", "kind == 1", 3),
        ("sense != 4", "sense != 8", 2),
        ("spi + 32", "spi + 31", 2),
        ("a[3] == 3", "a[3] == 1", 2),
        ("delta |= 2", "delta = 2", 2),
    ]:
        with mutant(work / "scss.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "37e7161b967bbd0f65545f4cce97e6a57dc7f9b0558226d6a6878e40f742889c")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "scss.c", "/Foscss.obj"], work)
    obj = (work / "scss.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "scss.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "scss.obj"], work)
    check(symbols.split() == ["venus_scss_diff"], "exports")
    verify(obj, "738427cf536e64e28ffac3036565bb4d768bec5b929698b80764aca21bb29c41")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
