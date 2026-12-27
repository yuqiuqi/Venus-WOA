"""V06. Compare graphics windows without selecting an owner."""
import argparse
from hashlib import sha256
import platform
import re
from itertools import product
from struct import pack
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import boot, ufs, interfaces, profile
from contracts.video import replay as video
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify, cells

WINDOWS = [(0x3d00000, 0x3f010), (0x3d60000, 0x3f000), (0xb290000, 0x10000),
           (0xb490000, 0x10000), (0x3d90000, 0x9000), (0x3de0000, 0x10000),
           (0xc200000, 0xffff)]
KGSL = [(0x3d00000, 0x40000), (0x3d61000, 0x800), (0x3de0000, 0x10000),
        (0x3d8b000, 0x2000), (0x6900000, 0x80000), (0x634000, 0x1000), (0x636000, 0x1000)]
GMU = [(0x3d6a000, 0x34000), (0xb290000, 0x10000)]
CLOCK = (0x3d90000, 0x9000)
CX = (0x3d9e000, 0x1000)


def oracle(base, size):
    result = 0
    for i, (x, n) in enumerate(WINDOWS):
        common = min(base + size, x + n) - max(base, x)
        if common > 0:
            result |= 1 << (i if common == size else i + 8)
    return result


def generate(work):
    requests = KGSL + GMU + [CLOCK, CX]
    check([oracle(*r) for r in requests] ==
          [256, 2, 32, 2, 0, 0, 0, 4098, 4, 18, 2], "coverage")
    for x, n in WINDOWS:
        for point in (x, x+n):
            for delta, span in product((-1, 0, 1), (1, 2, n-1, n, n+1)):
                requests.append((point + delta, span))
    ranges = ",".join("{%d,%d}" % pair for pair in WINDOWS)
    rows = ["{%d,%d,%d}," % (x, n, oracle(x, n)) for x, n in requests]
    (work / "cases.inc").write_text(
        "static const uint32_t windows[][2] = {" + ranges + "};\n"
        "static const struct { uint32_t base, size; int result; } cases[] = {\n"
        + "\n".join(rows) + "\n};\n")


GPU = "/soc/qcom,kgsl-3d0@3d00000"
MANAGER = "/soc/qcom,gmu@3d69000"
CC = "/soc/qcom,gpucc@3d90000"
MMU = "/soc/kgsl-smmu@3da0000"
CONTEXT = "/soc/qcom,kgsl-iommu@3da0000/gfx3d_"


def compare(tree):
    video.compare(tree)  # Includes inherited GICv3 identity and cell count.
    refs = ufs.index(tree)
    soc = tree["/soc"]
    check(cells(tree["/"]["#address-cells"]) == (2,) and
          cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,) and
          cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "bus")
    for node, compat, regs, names in [
        (GPU, "qcom,kgsl-3d0", KGSL,
         "kgsl_3d0_reg_memory cx_dbgc rscc isense_cntl qdss_gfx rdpm_cx rdpm_mx"),
        (MANAGER, "qcom,gpu-gmu", GMU, "kgsl_gmu_reg kgsl_gmu_pdc_cfg"),
        (CC, "qcom,lahaina-gpucc\0syscon", [CLOCK], "cc_base"),
        (MMU, "qcom,qsmmu-v500", [(0x3da0000, 0x20000), (0x3dc2000, 32)], "base tcu-base")
    ]:
        d = tree[node]
        check(d["compatible"] == compat.encode() + b"\0" and
              cells(d["reg"]) == sum(regs, ()) and
              d["reg-names"] == names.replace(" ", "\0").encode() + b"\0", node)
    for node, irq, names in [(GPU, (0, 300, 4), b"kgsl_3d0_irq\0"),
                             (MANAGER, (0, 304, 4, 0, 305, 4), b"kgsl_hfi_irq\0kgsl_gmu_irq\0")]:
        d = tree[node]
        check(not {"interrupt-parent", "interrupts-extended"}.intersection(d) and
              cells(d["interrupts"]) == irq and d["interrupt-names"] == names, "interrupt")
    check(cells(tree[MMU]["#iommu-cells"]) == (2,), "SMMU width")
    for node, sid in [(CONTEXT+"user", 0), (CONTEXT+"lpac", 1),
                      (CONTEXT+"secure", 2), (MANAGER, 5)]:
        provider, stream, mask = cells(tree[node]["iommus"])
        check(refs.get(provider) == MMU and (stream, mask) == (sid, 0x400), "stream")


def upstream(text):
    # Pin narrow source slices. No DTS preprocessing or board enablement.
    lines = text.splitlines()

    def segment(first, last):
        return " ".join(" ".join(lines[first-1:last]).split())

    for first, last, title, regs, irqs, ids in [
        (2033, 2053, "gpu: gpu@3d00000", [KGSL[0], CX, KGSL[1]], [300], [0, 1]),
        (2114, 2147, "gmu: gmu@3d6a000", [GMU[0], KGSL[2], GMU[1]], [304, 305], [5]),
        (2160, 2165, "gpucc: clock-controller@3d90000", [CLOCK], [], []),
        (2174, 2178, "adreno_smmu: iommu@3da0000", [(0x3da0000, 0x20000)], [], [])
    ]:
        part = segment(first, last)
        actual = re.findall(r"<0 (0x\w+) 0 (0x\w+)>", part)
        check(part.startswith(title + " {") and
              [(int(x, 16), int(n, 16)) for x, n in actual] == regs and
              re.findall(r"<GIC_SPI (\d+) IRQ_TYPE_LEVEL_HIGH>", part) == list(map(str, irqs)) and
              re.findall(r"<&adreno_smmu (\d+) 0x400>", part) == list(map(str, ids)), title)


def declarations(text):
    video.declarations(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    gpu = interfaces.block(clean, "Device", "GPU0")
    info = gpu.split("Name (AINF, Package (0x13)")[1].split("Return (AINF)")[0]
    labels = re.findall(r'"RESOURCE", "(\w+)", "(\w+)"', info)
    names = ("GFX_REGS GFX_REG_CONT GFX_INTERRUPT GFX_LPAC_INTERRUPT GPU_PDC_SEQ_MEM "
             "GPU_PDC_REGS GPU_CC GPU_RSCC GPU_RPMH_CPRF")
    check(labels[5:14] == [(name, "GRAPHICS") for name in names.split()], "positions")


def private(samples, merged, source):
    name = "venus-dsdt.aml"
    aml = verify(boot.read(samples, name), ufs.PINS[name])
    memory = [pack("<BH BII", 0x86, 9, 1, x, n) for x, n in WINDOWS]
    irqs = [pack("<BH BBI", 0x89, 6, 1, 1, n) for n in (332, 333)]
    check(aml[46819:46921] == b"".join(memory[:2]+irqs+memory[2:]), "raw GPU0")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    regions = profile.asl(text)
    declarations(text)
    video.reject(declarations, text.replace("GPU_CC", "UNKNOWN_CC"))
    dts = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    upstream(dts)
    video.reject(upstream, dts.replace("0x03d6a000", "0x03d69000"))
    video.reject(upstream, dts.replace("adreno_smmu 5", "adreno_smmu 1"))
    for i in range(4):
        name = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        blob = verify(boot.read(samples if not i else merged, name),
                      ufs.PINS[name] if not i else boot.MERGED[i-1])
        profile.compare(blob, regions)
        tree, = ufs.forest(blob)
        compare(tree)
        for node, key, value in [
            (MANAGER, "reg", pack(">IIII", 0x3d69000, 0x34000, *GMU[1])),
            (CC, "reg", pack(">II", CLOCK[0], 0x8000)),
            (GPU, "reg-names", b"cx_mem\0"), (MANAGER, "interrupt-parent", b""),
            (GPU, "interrupts-extended", b""), (MANAGER, "interrupts", pack(">III", 0, 301, 4)),
            (MANAGER, "iommus", tree[CONTEXT+"user"]["iommus"]),
            (MMU, "#iommu-cells", pack(">I", 1)), ("/soc", "ranges", b"")
        ]:
            video.reject(compare, {**tree, node: {**tree[node], key: value}})
    print("GPU0 positions 6-14, four trees, Linux reference, 39 negative cases")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("adreno.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/adreno", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["adreno.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "adreno.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("!count", "count == 9", 1),
        ("!size", "size == 9", 1),
        ("!length", "length == 9", 1),
        ("end > UINT32_MAX", "end >= UINT32_MAX", 3),
        ("last > UINT32_MAX", "last >= UINT32_MAX", 3),
        ("i < count", "i + 1 < count", 1),
        ("start <= last", "start < last", 2),
        ("base <= end", "base < end", 2),
        ("base >= start", "base > start", 2),
        ("last <= end", "last < end", 2),
        ("result |=", "result =", 2),
        ("? 0 : 8", "? 0 : 7", 2),
    ]:
        with mutant(work / "adreno.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "ce02b2976f7ebf723c23a7c9ace2d24a30b8782855c6b30248aafdf0894a1389")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "adreno.c", "/Foadreno.obj"], work)
    obj = (work / "adreno.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "adreno.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "adreno.obj"], work)
    check(symbols.split() == ["venus_adreno_coverage"], "exports")
    verify(obj, "b33623fc54609a24481ab5836d02a57552d18febcf5b5a3642eac3a2ae9b35bf")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
