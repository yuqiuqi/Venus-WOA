"""Synthetic Bluetooth inbound framing. No serial, power or hardware operations."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
import subprocess
from tempfile import TemporaryDirectory

from . import boot, interfaces, ufs
from .platform_probe import architecture
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check, verify


def table(path):
    types = [-1] * 256
    types[2] = types[4] = 0
    types[252:255] = [-2]*3
    lines = ["static const int types[256] = {" + ",".join(map(str, types)) + "};",
             "static const struct { uint8_t prefix[5]; unsigned total; } headers[] = {"]
    for kind, limit in [(4, 255), (2, 1021)]:
        for length in range(limit+1):
            header = pack("<BBB", 4, 0xfd, length) if kind == 4 else pack("<BHH", 2, 0xfefc, length)
            frame = header + b"\xfd"*length
            prefix = frame[:5].ljust(5, b"\xfc")
            lines.append("{{%s},%d}," % (",".join(map(str, prefix)), len(frame)))
    path.write_bytes(("\n".join(lines) + "\n};\n").encode())
    print("header rows", len(lines)-2, "oracle SHA256", sha256(path.read_bytes()).hexdigest())


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    table(work / "h4.inc")
    for name in ("tools/h4.c", "tools/h4.h", "tests/h4_matrix.c", "tests/linux_start.S"):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_bytes((ROOT / name).read_bytes())
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", "-I."]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "tests/h4_matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["tools/h4.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "tools/h4.c", "guest.o", "tests/linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("bytes < 5", "bytes < 4", 6),
        ("if (!p)", "if (!p && bytes)", 1),
        ("case 0xfd:", "case 0xfb:", 2),
        ("return -2;", "return -1;", 2),
        ("case 4:", "case 5:", 2),
        ("payload > 1021", "payload >= 1021", 3),
        ("payload > 1021", "payload > 1022", 3),
        ("p[3] + 256u * p[4]", "p[4] + 256u * p[3]", 3),
        ("total = 5u", "total = 4u", 3),
        ("total = 3u", "total = 2u", 4),
        ("3u + p[2]", "3u + p[1]", 4),
        ("bytes < total", "bytes <= total", 3),
        ("bytes < 5", "bytes <= 5", 4),
    ]:
        with mutant(work / "tools/h4.c", old, new):
            test(code)
    check(test(0) == before, "restored guest")
    print("ARM64 Linux ELF SHA256", before)


def private(root, merged):
    raw = verify(boot.read(root, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "table.aml").write_bytes(raw)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=work, timeout=30, check=True,
                       stdout=subprocess.DEVNULL)
        text = boot.read(work, "table.dsl").decode()
    interfaces.asl(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    boot.sequence(interfaces.block(clean, "Device", "UR21"),
                  "GpioInt (Level, ActiveHigh", r"\\_SB.GIO0", "0x0047",
                  "Method (_STA, 0, NotSerialized) { Return (0x0B) }")
    boot.sequence(interfaces.block(clean, "Device", "BTH0"),
                  "UartSerialBusV2 (0x0001C200, DataBitsEight, StopBitsOne",
                  "LittleEndian, ParityTypeNone, FlowControlHardware", r"\\_SB.UR21")
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(root, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        refs = ufs.index(tree)
        interfaces.radio(tree, refs)
        uart = tree["/soc/qcom,qup_uart@890000"]
        check(uart["compatible"] == b"qcom,msm-geni-serial-hs\0" and
              cells(uart["qcom,wakeup-byte"]) == (253,) and
              refs[cells(uart["interrupts-extended"])[4]] == "/soc/pinctrl@f000000",
              "UART profile")
    print("four DT wake bytes 0xfd, GPIO 71 level high, raw BTH0 status zero")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
