"""A11/P06. Compare SPMI intervals and one controller interrupt. No hardware access."""
import argparse
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.first import replay as first
from platform_checks.pdc import replay as pdc
from tools import boot, interfaces, ufs
from tools.reverse_review import run
from tools.ufs import cells, check, verify

NODE = "/soc/qcom,spmi@c440000"
WINDOWS = [(0xc440000, 0x1100), (0xc600000, 0x2000000), (0xe600000, 0x100000),
           (0xe700000, 0xa0000), (0xc40a000, 0x26000)]
NAMES = ["core", "chnls", "obsrvr", "intr", "cnfg"]


def number(ranges, pin):
    # Prevalidated triples. Require a unique translation for this input.
    hits = [spi + pin - start for start, spi, size in ranges if start <= pin < start + size]
    check(len(hits) == 1, "route count")
    return hits[0] + 32


def gaps(span, regions):
    cursor, size = span
    end = cursor + size
    check(regions and 0 <= cursor < end <= 2**32, "outer interval")
    holes = []
    for start, length in sorted(regions):
        check(cursor <= start and length > 0 and start + length <= end, "subregion")
        if start > cursor:
            holes.append((cursor, start - cursor))
        cursor = start + length
    if cursor < end:
        holes.append((cursor, end - cursor))
    return holes


def reference(samples):
    name = "venus-dsdt.aml"
    data = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], work)
        clean = first.projection(boot.read(work, "ref.dsl").decode())
    bus, pmic, gpio = [interfaces.block(clean, "Device", k) for k in ("SPMI", "PMIC", "PM01")]
    verify(bus.encode(), "58398644406b30ee4ed6d0d4ff82633e1d5442634d455b0c035778f16f59f34d")
    verify(pmic.encode(), "10116ad65455cff695d2f150974f9c968253854ac0d41e5fc105a65a8c1155af")
    check(r"Package (One) { \_SB.SPMI }" in pmic and r"Package (One) { \_SB.PMIC }" in gpio,
          "dependency chain")
    memory, = re.findall(r"Memory32Fixed \(ReadWrite, (0x\w+), (0x\w+), ", bus)
    irq, = re.findall(r"Interrupt \(ResourceConsumer, Level, ActiveHigh, Shared, ,, \) "
                      r"\{ (0x\w+), \}", gpio)
    return tuple(int(x, 16) for x in memory), int(irq, 16)


def upstream(text):
    pdc.upstream(text)
    bus = text.partition("spmi_bus: spmi@c440000 {")[2].partition("};")[0]
    reg = bus.partition("reg = ")[2].partition(";")[0]
    parsed = tuple(int(x, 16) for x in re.findall(r"0x[0-9a-f]+", reg))
    check(parsed == tuple(v for base, size in WINDOWS for v in (0, base, 0, size)),
          "upstream regions")
    check('reg-names = "' + '", "'.join(NAMES) + '";' in bus and
          'interrupt-names = "periph_irq";' in bus and
          "interrupts-extended = <&pdc 1 IRQ_TYPE_LEVEL_HIGH>;" in bus, "upstream IRQ")


def board(tree, span, irq):
    pdc.compare(tree)
    props = tree[NODE]
    handle, pin, flags = cells(props["interrupts-extended"])
    check(props["compatible"] == b"qcom,spmi-pmic-arb\0" and
          props["interrupt-names"] == b"periph_irq\0" and "interrupts" not in props and
          ufs.index(tree).get(handle) == pdc.PDC and (pin, flags) == (1, 4), "SPMI route")
    check(number(pdc.RANGES, pin) == irq, "controller number")
    raw = cells(props["reg"])
    ranges = list(zip(raw[::2], raw[1::2], strict=True))
    check(ranges == WINDOWS and props["reg-names"] == ("\0".join(NAMES)+"\0").encode(),
          "named regions")
    return gaps(span, ranges)


def audit(samples, merged, source, drivers):
    def read(path, pin):
        data = boot.read(drivers, path)
        reject(lambda b: boot.source(b, pin), data[:-1])
        return " ".join(boot.source(data, pin).split())

    bus = read("qcom-pdc.c", "52d77546aacb9526a8856c9338965bd4ee7e63b7")
    gic = read("irq-gic-v3.c", "3de351e66ee844f8ac0f9d25be6f36cbd2ac2770")
    boot.sequence(bus, "((r)->parent_base + (p) - (r)->pin_base)",
                  "parent_fwspec.param[0] = 0;", "parent_fwspec.param[1] = pin_to_hwirq(region, hwirq);")
    boot.sequence(gic, "if (is_of_node(fwspec->fwnode))", "case 0: /* SPI */",
                  "*hwirq = fwspec->param[1] + 32;")
    dts = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    upstream(dts)
    for marker in ("0x0c440000", "obsrvr", "&pdc 1 IRQ_TYPE_LEVEL_HIGH", "0 480 40"):
        reject(upstream, dts.replace(marker, "changed"))
    span, irq = reference(samples)
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        holes = board(tree, span, irq)
        print(i, irq, [(hex(a), hex(b)) for a, b in holes])
        prop = tree[NODE]
        handle = cells(prop["interrupts-extended"])[0]
        for key, value in [("interrupts-extended", pack(">3I", *row)) for row in
                           [(handle, 0, 4), (handle, 1, 1), (0, 1, 4)]] + [
                ("interrupts", bytes(12)), ("reg", prop["reg"][:-4]), ("reg-names", b"")]:
            reject(lambda p: board({**tree, NODE: p}, span, irq), {**prop, key: value})
        reject(lambda n: board(tree, span, n), irq-32)
    print("Four controller comparisons. PM01 pin routing UNKNOWN.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("samples", "merged", "source", "drivers"):
        parser.add_argument(key, type=Path)
    audit(**vars(parser.parse_args()))
