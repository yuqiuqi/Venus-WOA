"""Fixed archive comparison only. Never accepts installed or arbitrary tables."""
import argparse
import re
import subprocess
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory

from tools import boot, ufs, usb
from tools.ufs import cells, check, verify

PINS = {
    "DBG2": ("dc4492d38f5c9148f30001eb8a4c690ee39db457a4ef4caf9a284c6b5318a264", 126),
    "SPCR": ("a696ec29770b7e3c2fd8dd2e9a75443cae6e62e40af0e1561339d65b5b0fd9ec", 241),
    "DSDT": (ufs.PINS["venus-dsdt.aml"], 0),
}


def pinned(name, data):
    digest, residue = PINS[name]
    verify(data, digest)
    check(sum(data) % 256 == residue, "unexpected archive residue")
    return data


def fields(d, s):
    """Compare selected fields in the observed revision-1 shape, without OEM decoding."""
    for data, sig, size, rev in ((d, b"DBG2", 1050, 1), (s, b"SPCR", 80, 2)):
        check(len(data) == size and unpack_from("<4sIB", data) == (sig, size, rev), "header")
    pos, count = unpack_from("<II", d, 36)
    check((pos, count) == (44, 5), "directory")
    serial = None
    ports = []
    for index in range(count):
        prefix = unpack_from("<BHB9H", d, pos)
        length, regs, path, gas, sizes = (prefix[j] for j in (1, 2, 4, 10, 11))
        if index == 0:
            expected = (1, 70, 1, 10, 38, 0, 0, 0x8000, 19, 0, 22, 34)
            label = b"UARD"
        else:
            expected = (1, 234, 2, 10, 54, 148, 86, 0x8003, 0x5143, 0, 22, 46)
            label = b"URS0" if index % 2 else b"URS1"
        # Exact tuples fix all entry-relative offsets before any variable read.
        check(prefix == expected, "unsupported record shape")
        entry = d[pos:pos+length]
        check(entry[path:path+10] == b"\\_SB." + label + b"\0", "namespace")
        for j in range(regs):
            desc = unpack_from("<BBBBQ", entry, gas+12*j)
            check(desc[:4] == (0, 32, 0, 32), "unexpected raw GAS encoding")
            size, = unpack_from("<I", entry, sizes+4*j)
            check(size == (0xfffff if index and not j else 4096), "extent")
            if not index:
                serial = desc[4]
                check(s[36] == prefix[8] and s[40:52] == entry[gas:gas+12], "console identity")
            elif j == 0:
                ports.append(desc[4])
            else:
                check(ports[-1] == desc[4], "paired addresses")
        pos += length
    check(pos == len(d) and ports == [0xa600000, 0xa800000]*2, "controller order")
    for offset in (114, 348):
        differences = [j for j in range(234) if d[offset+j] != d[offset+468+j]]
        check(differences == [102, 106, 107, 115], "opaque difference locations")
    irq, = unpack_from("<I", s, 54)
    check(serial == 0x98c000 and s[52] == 8 and irq == 386, "SPCR profile")
    return serial, irq, tuple(ports[:2])


def namespace(text, base, ports):
    flat = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    check(flat.count("Device (UARD)") == 1, "serial device")
    body = flat.split("Device (UARD)")[1].split("Device (", 1)[0]
    boot.sequence(body, '"QCOM1A16"', r"\_SB.PEP0", "Method (_CRS", "Name (RBUF",
                  f"Memory32Fixed (ReadWrite, 0x{base:08X}, 0x00004000,",
                  "Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, )",
                  "{ 0x0000027C,", "GpioInt", "Return (RBUF)")
    declarations = usb.asl(text)
    check(tuple(a for a, _ in declarations) == tuple((p, 0xfffff) for p in ports), "URS resources")
    return declarations


def stock_tree(data, base, irq, declarations):
    tree, = ufs.forest(data)
    gic, = cells(tree["/"]["interrupt-parent"])
    root = tree[ufs.index(tree)[gic]]
    check(root["compatible"] == b"arm,gic-v3\0" and cells(root["#interrupt-cells"]) == (3,)
          and root["interrupt-controller"] == b"", "interrupt domain")
    soc = tree["/soc"]
    check(cells(soc["ranges"]) == (0, 0, 0, 0xffffffff)
          and cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,), "bus")
    uart = "/soc/qcom,qup_uart@98c000"
    check(ufs.string(tree["/aliases"]["serial0"]) == uart, "alias")
    for path, addr, vector, status in (
        (uart, base, 636, b"ok\0"),
        ("/soc/spi@a84000", 0xa84000, irq, b"disabled\0"),
        ("/soc/i2c@a84000", 0xa84000, irq, b"disabled\0"),
    ):
        props = tree[path]
        for node in (props, soc):
            check(not {"interrupt-parent", "interrupt-map", "interrupts-extended"} & node.keys(),
                  "indirect routing")
        check(cells(props["reg"]) == (addr, 0x4000) and props["status"] == status, "node")
        kind, spi, flags = cells(props["interrupts"])
        check(kind == 0 and flags == 4 and spi + 32 == vector, "SPI projection")
    usb.compare(data, declarations)


def audit(acpi, stock):
    d, s, dsdt = (pinned(k, boot.read(acpi, k+".aml")) for k in ("DBG2", "SPCR", "DSDT"))
    base, irq, ports = fields(d, s)
    raw, patch = (verify(boot.read(stock, name), ufs.PINS["stock-selective/"+name])
                  for name in ("dtb.img", "dtbo.img"))
    bases = list(ufs.split(raw))
    check(len(bases) == 10 and len(boot.MERGED) == 3, "variant count")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"table.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=work, check=True, timeout=30,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        declarations = namespace(boot.read(work, "table.dsl").decode(), base, ports)
        (work/"entry.dtbo").write_bytes(ufs.overlay(patch))
        for i, pin in enumerate(boot.MERGED):
            (work/"base.dtb").write_bytes(bases[i])
            name = f"tree{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=work, check=True, timeout=300)
            stock_tree(verify(boot.read(work, name), pin), base, irq, declarations)
    print(f"RAW ONLY | serial {base:#x} | SPCR {irq} != DSDT and three DT projections 636")
    print("DBG2 revision 1 | URS0 and URS1 twice each | installed routing UNKNOWN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acpi", type=Path)
    parser.add_argument("stock", type=Path)
    args = parser.parse_args()
    audit(args.acpi, args.stock)
