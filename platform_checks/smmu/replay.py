"""A09. Compare SMMU interrupt positions without inferring DMA ownership."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify


apps = [*range(129, 151), *range(213, 225), *range(347, 378), *range(427, 433)]
tail = [*range(433, 442), 444, 450, 451, 453, 455, 456, 457, *range(722, 730), 739]
profiles = [(0x15000000, 0x100000, [96, 97]+apps+tail, apps),
            (0x03da0000, 0x20000, [704, 705]+list(range(710, 720)), [*range(712, 721), 735])]


def fixture(base, span, lines, acpi):
    dt = b"".join(pack(">III", 0, n-32, 4) for n in lines)
    raw = pack("<BHBII", 134, 9, 1, base, span)
    raw += b"".join(pack("<BHBBI", 137, 6, 3, 1, n) for n in acpi)
    raw += bytes([121, 0])
    context = {key: i for i, key in enumerate(lines[2:])}
    expected = [256+context[n] if n in context else -2 for n in acpi]
    return dt, raw, expected


def emit():
    for base, span, lines, acpi in profiles:
        dt, raw, results = fixture(base, span, lines, acpi)
        yield "{" + str(len(dt)) + "," + str(len(raw)) + "," + str(len(results)) + ","
        for row in (dt, raw, results):
            yield "{" + ",".join(map(str, row)) + "},"
        yield "},\n"


GIC = "/soc/interrupt-controller@17a00000"


def board(tree, index):
    base, span, _, _ = profiles[index]
    label, extra = [("apps", 0x15182000), ("kgsl", 0x03dc2000)][index]
    path = f"/soc/{label}-smmu@{base:x}"
    p, soc, gic = tree[path], tree["/soc"], tree[GIC]
    root, = cells(tree["/"]["interrupt-parent"])
    check(ufs.index(tree)[root] == GIC and gic["compatible"] == b"arm,gic-v3\0" and
          cells(gic["#interrupt-cells"]) == (3,) and gic["interrupt-controller"] == b"" and
          "interrupts-extended" not in p and not any(k in q for q in (soc, p)
          for k in ("interrupt-parent", "interrupt-map")), "GIC")
    check(cells(tree["/"]["#address-cells"]) == (2,) and
          cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,) and
          cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "translation")
    check(p["compatible"] == b"qcom,qsmmu-v500\0" and
          cells(p["reg"]) == (base, span, extra, 32), "ranges")
    check(cells(p["#global-interrupts"]) == cells(p["#iommu-cells"]) == (2,), "counts")
    check(p["interrupts"] == fixture(*profiles[index])[0], "interrupt order")
    return path


def declarations(clean, index):
    base, span, _, numbers = profiles[index]
    body = interfaces.block(clean, "Device", f"MMU{index}")
    uid = ["Zero", "One"][index]
    check('Name (_HID, "QCOM1A09")' in body and f"Name (_UID, {uid})" in body and
          re.search(r"Name \(_DEP, Package \((One|0x01)\) \{ \\_SB\.PEP0 \}\)", body), "identity")
    if index:
        check("Method (_STA, 0, NotSerialized) { Return (0x0F) }" in body, "status")
    start = "Method (_CRS, 0, NotSerialized) { Return (ResourceTemplate () { "
    region = f"Memory32Fixed (ReadWrite, 0x{base:08X}, 0x{span:08X}, ) "
    irq = "Interrupt (ResourceConsumer, Edge, ActiveHigh, Exclusive, ,, ) "
    sequence = " ".join(irq + f"{{ 0x{number:08X}, }}" for number in numbers)
    check(start + region + sequence + " }) }" in body, "resource order")


def generic(text, index):
    base, span, lines, _ = profiles[index]
    label = ["apps", "adreno"][index]
    block = text.split(f"{label}_smmu: iommu@{base:x} {{")[1].split("};")[0]
    check("#global-interrupts = <2>;" in block and "#iommu-cells = <2>;" in block and
          f"reg = <0 0x{base:08x} 0 0x{span:x}>;" in block, "generic range")
    seq = ", ".join(f"<GIC_SPI {line-32} IRQ_TYPE_LEVEL_HIGH>" for line in lines)
    check("interrupts = " + seq + ";" in " ".join(block.split()), "generic IRQ list")


def private(samples, merged, source):
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        for index in range(2):
            path = board(tree, index)
            p = tree[path]
            ints = p["interrupts"]
            changes = [(k, p[k][:-1]) for k in
                       ("reg", "interrupts", "#global-interrupts", "#iommu-cells", "compatible")]
            changes += [("interrupts", ints[:24]+ints[36:48]+ints[24:36]+ints[48:]),
                        ("interrupts-extended", b"")]
            for key, value in changes:
                reject(lambda t: board(t, index), {**tree, path: {**p, key: value}})
    aml = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], p)
        s = (p / "ref.dsl").read_text()
        clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", s, flags=re.S).split())
    text = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    for index, offset in enumerate([0xb22c, 0xb51e]):
        _, raw, _ = fixture(*profiles[index])
        check(aml.count(raw) == 1 and aml.find(raw) == offset, "template")
        declarations(clean, index)
        for token in ("QCOM1A09", "Edge,", ".PEP0", f"0x{profiles[index][3][-1]:08X},"):
            reject(lambda s: declarations(s, index), clean.replace(token, "changed"))
        generic(text, index)
        for token in ("#global-interrupts", "IRQ_TYPE_LEVEL_HIGH", "GIC_SPI"):
            reject(lambda s: generic(s, index), text.replace(token, "changed"))
    print("Four trees, DSDT and generic DTS, 70 negatives")


PINS = {
    "smmu.c": "0ecaf5d22e2c4644ee7066a248936432b91dee9906701cbaf6f8cb1423b62548",
    "matrix.c": "d1202ea09c8af6f1683261adb40e0753df3e920dddd226ffc38ebbbc2b83e004",
    "oracle": "11921fbe4fe3f7a61fd7de44b7eca87b1569711e45a4543cf99c99b9ec72ffd4",
    "ELF": "34fdd8d45fc4e1e2eae37ed0e00174bdbf538a12e033f604197474a920b9955c",
    "COFF": "4e48148ce5f45ce24d52ea07a6f1892e63108af877d6e4aab66e0f0a34db113a",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("smmu.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/smmu", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("smmu.c", (work / "smmu.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 2, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["smmu.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "smmu.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("i >= 2", "i >= 1", 6),
        ("line < 32", "line <= 32", 7),
        ("line > 1019", "line >= 1019", 8),
        ("spi > 987", "spi >= 987", 9),
        ("mode != 1", "mode != 2", 10),
        ("line < 32", "line < 31", 7),
        ("line > 1019", "line > 1020", 8),
        ("spi > 987", "spi > 988", 9),
        ("line <= previous", "line < previous", 5),
        ("spi+32 <= previous", "spi+32 < previous", 5),
        ("index >= count", "index > count", 1),
        ("mode == trigger", "mode != trigger", 2),
        ("raw[m-1] != 0", "raw[m-1] == 17", 11),
        ("raw[m-2] != 0x79", "raw[m-2] < 0x79", 11),
        ("p[0] != 0x89", "p[0] < 0x89", 11),
        ("p[1] != 6", "p[1] > 6", 11),
        ("p[2] ||", "p[2] == 17 ||", 11),
        ("be(p) != 0", "be(p) == 17", 12),
        ("line <= previous", "line == previous", 13),
        ("spi+32 <= previous", "spi+32 == previous", 13),
        ("result = (int)i - 2", "result = (int)i - 1", 2),
        ("result = -2", "result = -1", 6),
        ("p[4] != 1", "p[4] > 1", 11),
        ("mode != 4", "mode > 4", 12),
    ]:
        with mutant(work / "smmu.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "smmu.c", "/Fosmmu.obj"], work)
    obj = (work / "smmu.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "smmu.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "smmu.obj"], work)
    check(symbols.split() == ["venus_smmu_position"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
