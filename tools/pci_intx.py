"""Offline numeric PCI INTx comparison. Never evaluates AML or accesses PCI."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

from . import boot, cpu, interfaces, ufs
from .platform_probe import architecture
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check, verify

ROUTES = ((181, 182, 183, 184), (466, 467, 470, 471))
GIC = "/soc/interrupt-controller@17a00000"


def oracle(data, parent, pin):
    if len(data) != 160 or not 0 < parent < 0xffffffff or not 0 <= pin < 4:
        return -1
    ids = []
    for selector, row in enumerate(struct.iter_unpack(">8I", data)):
        if row[:5] != (0, 0, 0, selector, parent) or row[-1] != 4:
            return -1
        try:
            ids.append(cpu.irq(row[5:], 0)[0])
        except ValueError:
            return -1
    return ids[1:][pin]


def seed(parent, values):
    return b"".join(struct.pack(">8I", 0, 0, 0, i, parent, 0, spi, 4)
                    for i, spi in enumerate(values))


def cases():
    parent = 0x90123456
    base = seed(parent, [140, 149, 150, 151, 152])
    for pin in range(4):
        yield base, parent, pin, ROUTES[0][pin]
    for pos in range(160):
        for bit in range(8):
            data = bytearray(base)
            data[pos] ^= 1 << bit
            pin = bit % 4
            yield data, parent, pin, oracle(data, parent, pin)
    for bad in (0, 0xffffffff):
        yield seed(bad, range(5)), bad, 0, -1
    for pin in (4, 0xffffffff):
        yield base, parent, pin, -1
    for spi, expected in [(0, 32), (987, 1019), (988, -1), (0xffffffff, -1)]:
        yield seed(1, [1, 2, 3, 4, spi]), 1, 3, expected
    yield base, 1, 0, -1


def table(path, extra):
    lines = ["static const struct { uint8_t map[160]; uint32_t parent, pin; int result; } rows[] = {"]
    for data, parent, pin, expected in [*cases(), *extra]:
        check(oracle(data, parent, pin) == expected, "independent comparison")
        lines.append("{{%s},%du,%du,%d}," % (",".join(map(str, data)), parent, pin, expected))
    path.write_bytes(("\n".join(lines) + "\n};\n").encode())
    print("rows", len(lines)-1, "oracle SHA256", sha256(path.read_bytes()).hexdigest())


def matrix(work, extra):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    table(work / "intx.inc", extra)
    for name in ("tools/pci_intx.c", "tools/pci_intx.h", "tests/intx_matrix.c", "tests/linux_start.S"):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_bytes((ROOT / name).read_bytes())
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", "-I."]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "tests/intx_matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["tools/pci_intx.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "tools/pci_intx.c", "guest.o", "tests/linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("bytes != 160", "bytes < 160", 5),
        ("parent == 0 || ", "", 2),
        ("parent == UINT32_MAX || ", "", 2),
        ("pin >= 4", "pin >= 3", 3),
        ("cell(r + 12) != i", "cell(r + 12) > i", 2),
        ("cell(r + 16) != parent", "cell(r + 16) > parent", 2),
        ("cell(r + 20) != 0", "cell(r + 20) > 1", 2),
        ("spi >= 988", "spi > 988", 2),
        ("cell(r + 28) != 4", "cell(r + 28) > 4", 2),
        ("i == pin + 1", "i == pin", 3),
        ("(int)spi + 32", "(int)spi + 31", 3),
        ("id = (int)spi", "return (int)spi", 2),
    ]:
        with mutant(work / "tools/pci_intx.c", old, new):
            test(code)
    check(test(0) == before, "restored guest")
    print("ARM64 Linux ELF SHA256", before)


def routes(text, index):
    num = ("Zero", "One")[index]
    reg = f"PRP{index}"
    check(text.count(f"Name ({reg}, 0xFFFFFFFF)") == 1, "raw sentinel")
    dev = interfaces.block(text, "Device", f"PCI{index}")
    boot.sequence(dev, r"\_SB.PEP0", r"\_SB.QPPX", 'EisaId ("PNP0A08")',
                  f"Name (_UID, {num})", f"Name (_SEG, {num})", "Name (_BBN, Zero)",
                  "Name (_PRT, Package (0x04)", "Method (_STA, 0, NotSerialized)",
                  f"If (({reg} == One)) {{ Return (0x0F) }} Else {{ Return (Zero) }}")
    body = dev.split("Name (_PRT, Package (0x04) { ", 1)[1].split(" })", 1)[0]
    entries = body.split(" }, ")
    check(len(entries) == 4 and entries[-1].endswith(" }"), "route count")
    entries[-1] = entries[-1][:-2]
    result = []
    for row, pin in zip(entries, ("Zero", "One", "0x02", "0x03")):
        m = re.fullmatch(r"Package \(0x04\) \{ 0xFFFF, " + pin + r", Zero, (0x[0-9A-F]+)", row)
        check(m, "hardwired pin")
        result.append(int(m[1], 16))
    check(tuple(result) == ROUTES[index], "ACPI routes")
    return result


def bridge(tree, refs, index):
    path = ("/soc/qcom,pcie@1c00000", "/soc/qcom,pcie@1c08000")[index]
    node, gic = tree[path], tree[GIC]
    parent, = cells(gic["phandle"])
    handle, = cells(node["interrupt-parent"])
    check(refs[parent] == GIC and refs[handle] == path and
          gic["compatible"] == b"arm,gic-v3\0" and gic["interrupt-controller"] == b"" and
          cells(gic["#interrupt-cells"]) == (3,) and "#address-cells" not in gic, "parent")
    check(node["compatible"] == b"qcom,pci-msm\0" and
          cells(node["cell-index"]) == cells(node["linux,pci-domain"]) == (index,) and
          node.get("status") == (None if index == 0 else b"disabled\0"), "bridge")
    check(cells(node["#address-cells"]) == (3,) and cells(node["#interrupt-cells"]) == (1,) and
          cells(node["interrupt-map-mask"]) == (0, 0, 0, 0xffffffff) and
          cells(node["interrupts"]) == (0, 1, 2, 3, 4) and
          node["interrupt-names"] == b"int_global_int\0int_a\0int_b\0int_c\0int_d\0", "selectors")
    return node["interrupt-map"], parent


def private(root, merged, sources):
    check(boot.trace(sources)["checked_blobs"] == 18, "source trace")
    lib = boot.source(boot.read(sources, "lib"), "1c35cb5f33b599592a1e23e788e0735bdcc96192")
    boot.sequence(lib, "PRP0  = 1;", "PRP1  = 0;", "&STOR, 4);",
                  "SIGNATURE_32('P', 'R', 'P', '0'), &PRP0, 4);",
                  "SIGNATURE_32('P', 'R', 'P', '1'), &PRP1, 4);")
    raw = verify(boot.read(root, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "table.aml").write_bytes(raw)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=work, timeout=30, check=True,
                       stdout=subprocess.DEVNULL)
        text = boot.read(work, "table.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    acpi = [routes(clean, i) for i in range(2)]
    boot.sequence(clean, "Method (_HPE, 2, Serialized)", "PRP0 = One", "PRP0 = 0xFFFFFFFF",
                  "PRP1 = One", "PRP1 = 0xFFFFFFFF")
    extra = []
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(root, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        refs = ufs.index(tree)
        wlan = tree["/soc/qcom,cnss-qca6490@b0000000"]
        check(wlan["compatible"] == b"qcom,cnss-qca6490\0" and
              cells(wlan["qcom,wlan-rc-num"]) == (0,), "CNSS index")
        for index in range(2):
            data, parent = bridge(tree, refs, index)
            for pin, expected in enumerate(acpi[index]):
                extra.append((data, parent, pin, expected))
    check(len(extra) == 32, "private coverage")
    return extra


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    inputs = private(*args.private) if args.private else []
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve(), inputs)
    print("private pin comparisons", len(inputs), "installed bridge state UNKNOWN")
