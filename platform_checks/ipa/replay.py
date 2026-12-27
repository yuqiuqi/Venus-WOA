"""N04. Compare a narrow static IPA template against Venus observations."""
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

SAMPLE = [[0x1e40000, 0x60000, 686, 3], [0x1e00000, 0x30000, 464, 3]]


def resource(base, size, irq, flags):
    return pack("<BHBIIBHBBI", 134, 9, 1, base, size, 137, 6, flags, 1, irq)


def expected(rows):
    (a, b, i, _), (c, d, j, _) = rows
    if i == j or not (a+b <= c or c+d <= a):
        return -1
    mask = 0
    board_rows = [(0x1e00000, 0x84000, 686), (0x1e04000, 0x23000, 464)]
    for n, (row, reference) in enumerate(zip(rows, board_rows)):
        base, size, num, mode = row
        start, length, line = reference
        if not size or base+size > 2**32 or not 32 <= num <= 1019 or mode not in (1, 3):
            return -1
        if num != line:
            mask |= 1 << n
        if mode == 3:
            mask |= 4 << n
        if (base, size) != (start, length):
            mask |= 16 << n
        if not 0x1e00000 <= base < base+size <= 0x1e84000:
            mask |= 64 << n
    if not (c <= 0x1e04000 and c+d >= 0x1e27000):
        mask |= 256
    return mask


def cases():
    yield SAMPLE
    fields = [
        [0, 0x1dfffff, 0x1e00000, 0x1e04000, 0x1e04001, 0x1e30000,
         0xfffa0000, 0xfffa0001, 0xfffd0000, 0xffffffff],
        [0, 1, 0x22fff, 0x23000, 0x26fff, 0x27000, 0x40000, 0x44000, 0x44001, 0x84000, 0xffffffff],
        [0, 31, 32, 464, 686, 687, 1019, 1020, 0xffffffff],
        range(256),
    ]
    for n in range(2):
        for k, values in enumerate(fields):
            for value in values:
                rows = [r.copy() for r in SAMPLE]
                rows[n][k] = value
                yield rows
    yield [[0x1e00000, 0x84000, 686, 1], [0x1e84000, 0x23000, 464, 1]]
    yield [[0x1e40000, 0x44000, 687, 3], [0x1e04000, 0x23000, 464, 1]]


def emit():
    for rows in cases():
        raw = b"".join(resource(*r) for r in rows) + bytes([121, 0])
        yield "{{" + ",".join(map(str, raw)) + "}," + str(expected(rows)) + "},\n"


NODE = "/soc/qcom,ipa@1e00000"
GIC = "/soc/interrupt-controller@17a00000"
SMMU = "/soc/apps-smmu@15000000"
ROLES = ["ap", "wlan", "uc", "11ad"]


def board(tree):
    ref = ufs.index(tree)
    soc, p = tree["/soc"], tree[NODE]
    root, = cells(tree["/"]["interrupt-parent"])
    check(ref[root] == GIC and tree[GIC]["compatible"] == b"arm,gic-v3\0" and
          cells(tree[GIC]["#interrupt-cells"]) == (3,) and
          tree[GIC]["interrupt-controller"] == b"" and "interrupts-extended" not in p and
          not any(k in prop for k in ("interrupt-parent", "interrupt-map")
                  for prop in (soc, p)), "parent")
    check(cells(tree["/"]["#address-cells"]) == (2,) and
          cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,) and
          cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "translation")
    check(cells(p["qcom,ipa-hw-ver"]) == (19,) and p["compatible"] == b"qcom,ipa\0", "hw")
    check(cells(p["reg"]) == (0x1e00000, 0x84000, 0x1e04000, 0x23000) and
          p["reg-names"] == b"ipa-base\0gsi-base\0", "memory")
    check(cells(p["interrupts"]) == (0, 654, 4, 0, 432, 4) and
          p["interrupt-names"] == b"ipa-irq\0gsi-irq\0", "irqs")
    check(tree[SMMU]["compatible"] == b"qcom,qsmmu-v500\0" and
          cells(tree[SMMU]["#iommu-cells"]) == (2,), "SMMU")
    for j, role in enumerate(ROLES):
        q = tree[NODE + "/ipa_smmu_" + role]
        h, sid, flags = cells(q["iommus"])
        check(q["compatible"] == f"qcom,ipa-smmu-{role}-cb\0".encode() and
              ref[h] == SMMU and (sid, flags) == (0x5c0+j, 0), "stream")


def declarations(clean):
    body = interfaces.block(clean, "Device", "IPA")
    parts = [
        r"Name (_DEP, Package (0x06) { \_SB.PEP0, \_SB.RPEN, \_SB.TREE, \_SB.MMU0, \_SB.GLNK, \_SB.IPC0 })",
        'Name (_HID, "QCOM1A6A")', "Method (_CRS, 0, NotSerialized) { Return (ResourceTemplate () {",
        "Memory32Fixed (ReadWrite, 0x01E40000, 0x00060000, )",
        "Interrupt (ResourceConsumer, Edge, ActiveHigh, Exclusive, ,, ) { 0x000002AE, }",
        "Memory32Fixed (ReadWrite, 0x01E00000, 0x00030000, )",
        "Interrupt (ResourceConsumer, Edge, ActiveHigh, Exclusive, ,, ) { 0x000001D0, }",
        "}) } Device (NTAD) { Name (_ADR, One) }",
    ]
    check(parts[0] in body and parts[1] in body and " ".join(parts[2:]) in body, "declarations")
    check(r"Scope (\_SB.IPA) { Method (_STA, 0, NotSerialized) { Return (Zero) } }" in clean, "status")


def generic(text):
    block = " ".join(text.split("ipa: ipa@1e40000 {")[1].split("};")[0].split())
    for marker in ('compatible = "qcom,sm8350-ipa";',
                   "iommus = <&apps_smmu 0x5c0 0x0>, <&apps_smmu 0x5c2 0x0>;",
                   'reg-names = "ipa-reg", "ipa-shared", "gsi";',
                   "reg = <0 0x01e40000 0 0x8000>, <0 0x01e50000 0 0x4b20>, <0 0x01e04000 0 0x23000>;",
                   "interrupts-extended = <&intc GIC_SPI 655 IRQ_TYPE_EDGE_RISING>,"
                   " <&intc GIC_SPI 432 IRQ_TYPE_LEVEL_HIGH>, <&ipa_smp2p_in 0 IRQ_TYPE_EDGE_RISING>,"
                   " <&ipa_smp2p_in 1 IRQ_TYPE_EDGE_RISING>;",
                   'interrupt-names = "ipa", "gsi", "ipa-clock-query", "ipa-setup-ready";'):
        check(marker in block, marker)


def private(samples, merged, source):
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(raw, digest))
        board(tree)
        for key in ["reg", "reg-names", "interrupts", "interrupt-names", "qcom,ipa-hw-ver"]:
            reject(board, {**tree, NODE: {**tree[NODE], key: tree[NODE][key][:-1]}})
        for j, role in enumerate(ROLES):
            path = NODE + "/ipa_smmu_" + role
            other = NODE + "/ipa_smmu_" + ROLES[(j+1) % 4]
            reject(board, {**tree, path: {**tree[path], "iommus": tree[other]["iommus"]}})
        reject(board, {**tree, NODE: {**tree[NODE], "interrupts-extended": b""}})
    aml = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    template = b"".join(resource(*r) for r in SAMPLE) + bytes([121, 0])
    check(aml.count(template) == 1 and aml.find(template) == 0x11cb1, "template")
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], p)
        s = (p / "ref.dsl").read_text()
        clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", s, flags=re.S).split())
        declarations(clean)
        for token in ("QCOM1A6A", "0x000002AE", "0x000001D0", "Edge,", r"Scope (\_SB.IPA)"):
            reject(declarations, clean.replace(token, "changed"))
    text = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    generic(text)
    for token in ("GIC_SPI 655", "IRQ_TYPE_LEVEL_HIGH", "0x5c2"):
        reject(generic, text.replace(token, "changed"))
    print("Four trees, DSDT and generic DTS, 48 negatives")


PINS = {
    "ipa.c": "8edab24079d1ac18891d1fe8c95bb4ca18c6264636bcda8d4342eacaa3cd6b6a",
    "oracle": "a8543a7d2965a915ecc9700edb098a1706a20d9d3c04dfa0d30d500706e27f7d",
    "ELF": "c963982f620603ddc9f257302c78228793c47b41fd13855d14a7de822a9c0807",
    "COFF": "b4aa39a9f55ec1322727e286500f5b5b93ba558795e37f241e644714eb65be3b",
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
    for name in ("ipa.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/ipa", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("ipa.c", (work / "ipa.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    check(expected(SAMPLE) == 124 and vectors.count(b"\n") == 575, "oracle")
    lines = vectors.splitlines(keepends=True)
    lines[1], lines[2] = lines[2], lines[1]
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["ipa.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "ipa.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != 44", "size < 44", 1),
        ("size != 44", "size > 44", 1),
        ("data[43] != 0", "data[43] == 17", 3),
        ("0x01000986", "0x01000987", 2),
        ("p[12] != 0x89", "p[12] < 0x89", 3),
        ("p[13] != 6", "p[13] > 6", 3),
        ("p[14] ||", "p[14] == 17 ||", 3),
        ("p[16] != 1", "p[16] > 1", 3),
        ("p[15] != 3", "p[15] > 3", 4),
        ("!length", "length == 7", 4),
        ("end[i] > (", "end[i] >= (", 4),
        ("irq[i] < 32", "irq[i] <= 32", 4),
        ("irq[i] > 1019", "irq[i] >= 1019", 4),
        ("irq[0] == irq[1]", "irq[0] == 10", 4),
        ("654 + 32", "655 + 32", 2),
        ("1 << i", "1 << 0", 4),
        ("|= 4 << i", "|= 4 << 0", 2),
        ("start[i] != bases[i] ||", "start[i] != bases[i] &&", 4),
        ("end[i] > bases[0]", "end[i] >= bases[0]", 4),
        ("start[i] < bases[0]", "start[i] <= bases[0]", 2),
        ("start[0] < end[1]", "start[0] <= end[1]", 4),
        ("start[1] < end[0]", "start[1] <= end[0]", 4),
        ("64 << i", "64 << 0", 4),
        ("start[1] > bases[1]", "start[1] >= bases[1]", 4),
        ("end[1] < bases[1]", "end[1] <= bases[1]", 4),
    ]:
        with mutant(work / "ipa.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "ipa.c", "/Foipa.obj"], work)
    obj = (work / "ipa.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "ipa.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "ipa.obj"], work)
    check(symbols.split() == ["venus_ipa_resources"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
