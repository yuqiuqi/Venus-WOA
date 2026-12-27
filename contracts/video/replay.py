"""V08. Read-only video and display resource comparison."""
import argparse
from hashlib import sha256
import json
import platform
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import ufs, boot, interfaces
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify, cells
from tools import profile, touch
from itertools import product
from struct import pack


def encode(base, length, irq, line):
    def item(tag, body):
        return pack("<BH", tag, len(body)) + body

    memory = item(0x86, pack("<BII", 1, base, length))
    interrupt = item(0x89, pack("<BBI", 1, 1, irq))
    body = pack("<BBHHBHHHBHHHH", 1, 1, 1, 0, 1, 0, 0, 23, 0, 25, 35, 0, line)
    return memory + interrupt + item(0x8c, body + b"\\_SB.GIO0\0") + b"\x79\0"


def generate(work):
    def values(data):
        return ",".join(map(str, data))

    sample = encode(0x12345000, 0x2000, 350, 0x1234)
    rows = []
    for base, size, irq, pin in product(
            (0, 0x12345000, 0xffffe000, 0xffffffff), (0, 1, 8192, 0xffffffff),
            (0, 31, 32, 350, 1019, 1020, 0xffffffff), (0, 52, 0x1234, 65535)):
        expected = -1
        if size and base + size <= 1 << 32 and 32 <= irq < 1020:
            expected = int((base, size) == (0x12345000, 8192)) + 2*(irq == 350) + 4*(pin == 0x1234)
        rows.append("{{%s},%d}," % (values(encode(base, size, irq, pin)), expected))
    check(len(rows) == 448, "oracle")
    (work / "synthetic.inc").write_text(
        "static uint8_t sample[59] = {" + values(sample) + ",0};\n"
        "static const struct { uint8_t bytes[58]; int expected; } cases[] = {\n"
        + "\n".join(rows) + "\n};\n")


VIDEO = "/soc/qcom,vidc@aa00000"
PANEL = "/soc/qcom,mdss_mdp@ae00000/qcom,mdss_dsi_k2_38_08_0a_dsc_cmd"
GIC = "/soc/interrupt-controller@17a00000"


def declarations(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    gpu = interfaces.block(clean, "Device", "GPU0")
    boot.sequence(gpu, '"QCOM1A36"', "Method (_CRS,", "Name (ABUF, ResourceTemplate ()",
                  "Return (ABUF)", "Method (RESI,", "Name (AINF, Package (0x13)", "Return (AINF)")
    abuf = gpu.split("Name (ABUF, ResourceTemplate ()")[1].split("Return (ABUF)")[0]
    info = gpu.split("Name (AINF, Package (0x13)")[1].split("Return (AINF)")[0]
    labels = re.findall(r'"RESOURCE", "(\w+)", "(\w+)"', info)
    resources = re.findall(r"(Memory32Fixed|Interrupt|GpioIo) \(", abuf)
    check(len(labels) == len(resources) == 17 and labels[-3:] == [
        ("VIDEO_REGS", "VIDEO"), ("VIDC_INTERRUPT", "VIDEO"), ("DSI_PANEL_RESET", "DISPLAY")
    ] and resources[-3:] == ["Memory32Fixed", "Interrupt", "GpioIo"], "resource suffix")
    check(abuf.endswith(
        "Memory32Fixed (ReadWrite, 0x0AA00000, 0x00100000, ) "
        "Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) { 0x000000CE, } "
        "GpioIo (Exclusive, PullUp, 0x0000, 0x0000, IoRestrictionNone, "
        r'"\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 0x0026 } }) '), "suffix values")


def compare(tree):
    refs = ufs.index(tree)
    video = tree[VIDEO]
    check(video["compatible"] == b"qcom,msm-vidc\0qcom,lahaina-vidc\0" and
          video["status"] == b"okay\0" and cells(video["reg"]) == (0xaa00000, 0x100000),
          "video window")
    parent, = cells(tree["/"]["interrupt-parent"])
    check("interrupt-parent" not in video and "interrupt-parent" not in tree["/soc"] and
          "interrupts-extended" not in video and refs.get(parent) == GIC and
          tree[GIC]["compatible"] == b"arm,gic-v3\0" and cells(tree[GIC]["#interrupt-cells"]) == (3,),
          "interrupt controller")
    check(cells(video["interrupts"]) == (0, 206-32, 4), "video interrupt")
    provider, pin, flags = cells(tree[PANEL]["qcom,platform-reset-gpio"])
    check(refs.get(provider) == "/soc/pinctrl@f000000" and (pin, flags) == (24, 0), "panel reset")


def reject(function, argument):
    try:
        function(argument)
    except ValueError:
        return
    raise ValueError("unexpected match")


def private(samples, merged):
    name = "venus-dsdt.aml"
    aml = verify(boot.read(samples, name), ufs.PINS[name])
    check(aml[46921:46979] == encode(0xaa00000, 0x100000, 206, 38), "raw suffix")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    regions = profile.asl(text)
    declarations(text)
    for old, new in [("VIDEO_REGS", "GFX_REGS"), ("VIDC_INTERRUPT", "OTHER"),
                     ("DSI_PANEL_RESET", "OTHER"), ("0x0AA00000", "0x0AB00000"),
                     ("0x000000CE,", "0x000000CF,"), ("0x0026", "0x0018")]:
        reject(declarations, text.replace(old, new))
    for i in range(4):
        name = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        blob = verify(boot.read(samples if not i else merged, name),
                      ufs.PINS[name] if not i else boot.MERGED[i-1])
        profile.compare(blob, regions)
        check(touch.compare(blob)["panel"] == PANEL, "linked panel")
        tree, = ufs.forest(blob)
        compare(tree)
        for path, key, value in [
            (VIDEO, "status", b"disabled\0"), (VIDEO, "reg", pack(">II", 0xaa00000, 0x10000)),
            (VIDEO, "interrupt-parent", b""), (VIDEO, "interrupts-extended", b""),
            (VIDEO, "interrupts", pack(">III", 0, 206, 4)), (GIC, "#interrupt-cells", pack(">I", 2)),
            (PANEL, "qcom,platform-reset-gpio", tree[PANEL]["qcom,platform-reset-gpio"][:4] +
             pack(">II", 38, 0)),
        ]:
            reject(compare, {**tree, path: {**tree[path], key: value}})
    print(json.dumps(dict(trees=4, window=[0xaa00000, 0x100000], spi=174, gsi=206,
                          gio0=38, tlmm=24, binding="UNKNOWN", rejected=34), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("video.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/video", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["video.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "video.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != sizeof shape", "size < sizeof shape", 1),
        ("start == base", "(uint16_t)start == (uint16_t)base", 3),
        ("length == bytes", "(uint16_t)length == (uint16_t)bytes", 3),
        ("start == base &&", "start == base ||", 3),
        ("pin == line", "(uint8_t)pin == (uint8_t)line", 3),
        ("irq == spi + 32", "(uint8_t)irq == (uint8_t)(spi + 32)", 3),
        ("i < sizeof shape", "i + 1 < sizeof shape", 4),
        ("i < 12", "i < 13", 4),
        ("irq < 32", "irq <= 32", 5),
        ("irq >= 1020", "irq > 1020", 5),
        ("size - 1 <=", "size - 1 <", 5),
        ("spi > 987", "spi > 988", 6),
        ("line > 65535", "line >= 65535", 6),
    ]:
        with mutant(work / "video.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "2bd190af8b8d30c1553670a209d9066a6ff9da6339c57d8d86be41493adeb52b")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "video.c", "/Fovideo.obj"], work)
    obj = (work / "video.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "video.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "video.obj"], work)
    check(symbols.split() == ["venus_video_compare"], "exports")
    verify(obj, "fe46772536e9c503d84b05eaf93891341141e228e3c2006fdf8d9f1473da0d3c")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
