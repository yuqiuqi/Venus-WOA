"""S08. Passive, snapshot-specific infrared SPI clock comparison."""
import argparse
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, gpi, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

RATES = (7372800, 14745600, 19200000, 29491200, 32000000, 48000000,
         64000000, 75000000, 80000000, 96000000, 100000000)


def generate(work):
    divisors, rows = [], []
    for factor in (1, 2):
        target = 1920000 * factor
        # Exhaust the bounded integer divisors, independently of the C ceiling calculation.
        choices = [next(d for d in range(1, 54) if Fraction(r, d) <= target) for r in RATES]
        scores = [Fraction(r, d) for r, d in zip(RATES, choices, strict=True)]
        exact = [i for i, score in enumerate(scores) if score == target]
        check(exact == ([2, 5, 9] if factor == 1 else [2, 9]), "exact rates")
        divisors.append("{" + ",".join(map(str, choices)) + "}")
        for mask in range(1, 2048):
            available = [i for i in range(11) if mask & (1 << i)]
            best = max(available, key=lambda i: int(scores[i]))
            rows.append("{%d,%d}," % (best, best in exact))
    check(len(rows) == 4094, "subset count")
    (work / "cases.inc").write_text(
        "static const unsigned divisors[2][11] = {" + ",".join(divisors) + "};\n"
        "static const struct { unsigned winner; int exact; } cases[4094] = {\n"
        + "\n".join(rows) + "\n};\n")


PINS = {
    "ir": "ee7831e1e81a30add5f5230fca3be259d06fc908",
    "spi": "9478561a04575c6245033a4c3cb32bd12da6053e",
    "geni": "b5d5aa995cbe955d1c941abea630782706507d8b",
    "gcc": "d2a88a522b7403ec89d0c395ccdd8e900d926b78",
    "ids": "3d8c5c853afbead61aa95fc9dbdd34910c6f3bab",
    "rcmake": "48d23433b3c0698b6b7e535f8f65af46b84042f6",
    "genimake": "09c2048fe5c2a85e5b20214554b26c6e61896a24",
    "spimake": "b30efcaad5268bf9594b80e988c71428c5469480",
}
HOST = "/soc/spi@984000"
CHILD = HOST + "/ir-spi@0"
GCC = "/soc/qcom,gcc@100000"


def compare(tree):
    gpi.extract(tree)
    refs = ufs.index(tree)
    node, child, gcc = (tree[p] for p in (HOST, CHILD, GCC))
    clocks = cells(node["clocks"])
    check(gcc["compatible"] == b"qcom,lahaina-gcc\0syscon\0" and
          cells(gcc["#clock-cells"]) == (1,) and
          node["clock-names"] == b"se-clk\0m-ahb\0s-ahb\0" and
          len(clocks) == 6 and all(refs.get(p) == GCC for p in clocks[::2]) and
          clocks[1::2] == (84, 126, 127), "clock identity")
    check(cells(node["spi-max-frequency"]) == (50000000,) and
          cells(child["spi-max-frequency"]) == (19200000,), "ceilings")


def declarations(files):
    # Revision-specific observations. Inputs are independently blob-pinned.
    ir, spi, gcc = (files[k] for k in ("ir", "spi", "gcc"))
    check('"ir-spi"' in ir and
          re.findall(r"#define\s+IR_SPI_DEFAULT_FREQUENCY\s+(\d+)", ir) == ["1920000"] and
          re.findall(r"#define\s+IR_SPI_BIT_PER_WORD\s+(\d+)", ir) == ["32"] and
          ir.count("speed_hz = IR_SPI_DEFAULT_FREQUENCY;") == 2, "request")
    check('"qcom,spi-geni"' in spi and "SPI_BPW_RANGE_MASK(4, 32)" in spi and
          "mas->oversampling = 1;" in spi and "mas->oversampling = 2;" in spi and
          "geni_se_clk_freq_match(" in spi and "clk_round_rate(" in files["geni"], "controller")
    for name, clock in (("WRAP0_S1", 84), ("WRAP_0_M_AHB", 126), ("WRAP_0_S_AHB", 127)):
        check(re.findall(r"#define\s+GCC_QUPV3_" + name + r"_CLK\s+(\d+)", files["ids"]) ==
              [str(clock)], "clock index")
    branch = gcc.partition("clk_branch gcc_qupv3_wrap0_s1_clk = {")[2].partition("};")[0]
    src = gcc.partition("clk_rcg2 gcc_qupv3_wrap0_s1_clk_src = {")[2].partition("};")[0]
    table = gcc.partition("freq_tbl ftbl_gcc_qupv3_wrap0_s0_clk_src[] = {")[2].partition("};")[0]
    check("[GCC_QUPV3_WRAP0_S1_CLK] = &gcc_qupv3_wrap0_s1_clk.clkr" in gcc and
          "&gcc_qupv3_wrap0_s1_clk_src.clkr.hw" in branch and
          ".freq_tbl = ftbl_gcc_qupv3_wrap0_s0_clk_src," in src and
          tuple(map(int, re.findall(r"F\((\d+),", table))) == RATES, "clock source")
    for key, config, obj in (("rcmake", "IR_SPI", "ir-spi"),
                             ("spimake", "SPI_MSM_GENI", "spi-msm-geni"),
                             ("genimake", "MSM_GENI_SE", "msm-geni-se")):
        check(f"obj-$(CONFIG_{config}) += {obj}.o" in " ".join(files[key].split()), "build rule")


def private(samples, merged, source):
    files = {k: boot.source(boot.read(source, k), digest) for k, digest in PINS.items()}
    declarations(files)
    for key, token in (("ir", "1920000"), ("spi", "qcom,spi-geni"), ("geni", "clk_round_rate"),
                       ("gcc", "ftbl_gcc_qupv3_wrap0_s0_clk_src"), ("ids", "WRAP0_S1"),
                       ("rcmake", "IR_SPI"), ("genimake", "MSM_GENI_SE"), ("spimake", "SPI_MSM_GENI")):
        reject(declarations, {**files, key: files[key].replace(token, "unknown")})
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        compare(tree)
        clocks = tree[HOST]["clocks"]
        for path, key, value in [
            (HOST, "clocks", clocks[8:16] + clocks[8:]),
            (HOST, "clocks", pack(">I", 0) + clocks[4:]),
            (HOST, "clock-names", b"se-clk\0"), (GCC, "#clock-cells", pack(">I", 2)),
            (HOST, "compatible", b"qcom,geni-spi\0"),
            (HOST, "spi-max-frequency", pack(">I", 19200000)),
            (CHILD, "spi-max-frequency", pack(">I", 1920000)),
            (CHILD, "reg", pack(">I", 1)),
        ]:
            reject(compare, {**tree, path: {**tree[path], key: value}})
    print("Eight MiCode blobs, four trees, 40 rejected changes")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("infrared.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/infrared", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["infrared.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "infrared.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("!mask", "mask == 2048", 1),
        ("mask > 2047", "mask > 4095", 1),
        ("factor > 2", "factor > 3", 1),
        ("index >= 11", "index > 11", 1),
        ("!divider", "divider == 54", 1),
        ("divider > 53", "divider == 54", 1),
        ("i < 11", "i < 10", 2),
        ("score > highest", "score >= highest", 2),
        ("target - 1", "target", 2),
        ("i == index", "i != index", 2),
        ("d == divider", "d <= divider", 3),
        ("rate == target * d", "rate != target * d", 2),
    ]:
        with mutant(work / "infrared.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "29a82466ed1a39171d352aaf96b9f4716aca0f81dc5982a0d1fcd62df54fafa1")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "infrared.c", "/Foinfrared.obj"], work)
    obj = (work / "infrared.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "infrared.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "infrared.obj"], work)
    check(symbols.split() == ["venus_ir_observation"], "exports")
    verify(obj, "64419d41ed71dc7f412b07d9368d9ff591d2dd977c1d8ed199f1c1b7faf610f4")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
