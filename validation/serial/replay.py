"""Reproduce a serial resource revision change without executing AML."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from struct import pack

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check
from validation.map_windows.replay import silent

from tools import touch, ufs
from platform_checks.tsc import absent

DIR = ROOT / "validation/serial"


def examples(work):
    check("version 20250404" in run(["iasl", "-v"], work), "iASL revision")
    frames = []
    for name, rev, bus, args, fields, path in [
        ("I2cSerialBus", 1, 1, "0x38, ControllerInitiated, 400000, AddressingMode7Bit",
         pack("<IH", 400000, 56), "I2C5"),
        ("I2cSerialBusV2", 2, 1, "0x38, ControllerInitiated, 400000, AddressingMode7Bit",
         pack("<IH", 400000, 56), "I2C5"),
        ("SpiSerialBusV2", 2, 2, "5, PolarityLow, FourWireMode, 8, ControllerInitiated, "
         "123456, ClockPolarityHigh, ClockPhaseFirst", pack("<IBBBH", 123456, 8, 0, 1, 5), "LAB0")
    ]:
        src = ('DefinitionBlock ("", "SSDT", 2, "VENUS", "OFFLINE", 1) {'
               'Name (TEST, ResourceTemplate () {' + name + '(' + args +
               r', "\\_SB.' + path + '", 0, ResourceConsumer)})}')
        (work/"lab.asl").write_text(src)
        run(["iasl", "lab.asl"], work)
        aml = boot.read(work, "lab.aml")
        payload = pack("<BBBBHBH", rev, 0, bus, 2, 0, 1, len(fields)) + fields
        payload += b"\\_SB." + path.encode() + b"\0"
        frame = pack("<BH", 142, len(payload)) + payload
        check(aml[36:42] == b"\x08TEST\x11" and
              aml[42:] == bytes((len(frame)+5, 10, len(frame)+2)) + frame + b"\x79\0",
              "SSDT resource encoding")
        frames.append(aml[45:-2])
    return frames


def private(root, work, frames):
    raw = ufs.verify(boot.read(root, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    check(absent(raw, 95253, b"TSC5") == 95690, "TSC5 extent")
    (work/"board.aml").write_bytes(raw)
    run(["iasl", "-d", "board.aml"], work)
    text = boot.read(work, "board.dsl").decode()
    touch.asl(text)
    start = text.index("Device (TSC5)")
    check("I2cSerialBusV2 (0x0038," in text[start:start+1200], "disassembly spelling")
    check(raw[95327:95338] == b"\x00\x08RBUF\x11\x48\x06\x0a\x64"
          and raw[95338:95366] == frames[0] and b"QCOM1A0E" not in raw, "DSDT witness")
    print("TSC5 offset 95338 revision 1, V2 spelling, literal QCOM1A0E absent")


def exercise(work):
    for status, reason in [(1, "reserved status"), (41, "unexpected test diagnostic")]:
        probe = "import sys; print('diagnostic', file=sys.stderr); sys.exit(%d)" % status
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("profile.c", "test_profile.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_profile.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "profile.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "profile.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("n != 22 + t", "n < 22 + t", 43),
        ("i < 10", "i < 9", 42),
        ("p[4] || ", "", 42),
        ("p[3] == 1", "p[3] <= 3", 42),
        ("!p[17]", "p[17] == 1", 41),
        ("le16(p+19)", "p[19]", 42),
        ("hz == 400000", "hz <= 400000", 42),
    ]:
        with mutant(work/"profile.c", old, new):
            test(code)
    check((work/"profile.c").read_bytes() == boot.read(DIR, "profile.c"), "source")
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "profile.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_serial_profile\n" in info
          and "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        frames = examples(work)
        if args.private:
            private(args.private, work, frames)
        (work/"vectors.h").write_text(
            "static const unsigned sizes[] = {28,28,31};\n"
            "static const unsigned char vectors[3][31] = {\n" +
            "".join("{" + ",".join(map(str, f)) + "},\n" for f in frames) + "};\n")
        print("frames SHA256", sha256(b"".join(frames)).hexdigest())
        exercise(work)
