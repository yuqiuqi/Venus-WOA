"""Offline differential check of copied EFI_TIME fields, with optional source replay."""
import argparse
import calendar
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import platform
from struct import Struct
from tempfile import TemporaryDirectory

from . import boot, ufs
from .platform_probe import architecture
from .reverse_review import ROOT, mutant, run
from .ufs import check

STAMP = Struct("<HBBBBBxIhBx")


def oracle(data):
    y, m, d, hh, mm, ss, ns, zone, daylight = STAMP.unpack(data)
    try:
        datetime(y, m, d, hh, mm, ss)
    except ValueError:
        return False
    return (y >= 1900 and ns < 10**9 and (abs(zone) <= 1440 or zone == 2047)
            and daylight in {0, 1, 3})


def vectors():
    for seconds, expected in [(0, False), (86399, False), (86400, True),
                              (31*86400, True), (32*86400, False), (256*86400, False)]:
        days, rest = divmod(seconds, 86400)
        hours, rest = divmod(rest, 3600)
        minutes, sec = divmod(rest, 60)
        data = STAMP.pack(2019, 1, days % 256, hours, minutes, sec, 0, 0, 0)
        check(oracle(data) == expected, "relative day case")
        yield data
    for year in (1899, 1900, 9999, 10000):
        yield STAMP.pack(year, 12, 31, 0, 0, 0, 0, 0, 0)
    yield STAMP.pack(2019, 1, 1, 0, 0, 0, 10**9, 0, 0)
    for base in [STAMP.pack(2019, 1, 1, 0, 0, 0, 0, 0, 0),
                 STAMP.pack(2000, 2, 29, 23, 59, 59, 999999999, 2047, 3)]:
        for pos in range(16):
            for b in range(256):
                yield base[:pos] + bytes([b]) + base[pos+1:]


def table(path):
    lines = ["static const struct { uint8_t data[16]; int expected; } rows[] = {"]
    for data in vectors():
        lines.append("{{%s},%d}," % (",".join(map(str, data)), oracle(data)))
    count = len(lines) - 1
    lines.append("};\nstatic const uint8_t lengths[400][12] = {")
    for year in range(1900, 2300):
        lines.append("{" + ",".join(str(calendar.monthrange(year, m)[1]) for m in range(1, 13)) + "},")
    path.write_bytes(("\n".join(lines) + "\n};\n").encode())
    print("rows", count, "oracle SHA256", sha256(path.read_bytes()).hexdigest())


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    table(work / "rtc.inc")
    for name in ("tools/rtc.c", "tools/rtc.h", "tests/rtc_matrix.c", "tests/linux_start.S"):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_bytes((ROOT / name).read_bytes())
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", "-I."]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "tests/rtc_matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["tools/rtc.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "tools/rtc.c", "guest.o", "tests/linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("bytes != 16", "bytes < 16", 3),
        ("!p[3]", "0", 4),
        ("p[3] > limit", "p[3] >= limit", 5),
        ("year < 1900", "year < 1899", 4),
        ("year > 9999", "year > 10000", 4),
        ("ns < 1000000000u", "ns <= 1000000000u", 4),
        ("p[14] == 1", "p[14] == 2", 5),
        ("zone == 2047", "zone == 2046", 5),
        ("zone >= -1440", "zone > -1440", 6),
        ("year % 400 == 0", "year % 400 != 0", 4),
        ("p[6] >= 60", "p[6] > 60", 4),
    ]:
        with mutant(work / "tools/rtc.c", old, new):
            test(code)
    check(test(0) == before, "restored guest")
    print("ARM64 Linux ELF SHA256", before)


def private(root, merged, sources):
    check(boot.trace(sources)["checked_blobs"] == 18, "boot trace")
    driver = b"EmbeddedPkg/RealTimeClockRuntimeDxe/RealTimeClockRuntimeDxe.inf"
    check(driver in boot.read(sources, "fdf") and
          b"!include AndromedaPkg/Andromeda.dsc.inc" in boot.read(sources, "dsc") and
          [line.strip() for line in boot.read(sources, "and").splitlines()[460:464]] ==
          [driver + b" {", b"<LibraryClasses>",
           b"RealTimeClockLib|AndromedaPkg/Library/VirtualRealTimeClockLib/VirtualRealTimeClockLib.inf",
           b"}"], "RTC selection")
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(root, "venus-android.dtb")
        tree, = ufs.forest(ufs.verify(blob, digest))
        rtc = tree["/soc/qcom,spmi@c440000/qcom,pmk8350@0/rtc@6100"]
        check(rtc["compatible"] == b"qcom,pmk8350-rtc\0" and
              rtc["reg-names"] == b"rtc\0alarm\0" and
              tuple(ufs.cells(rtc["reg"])) == (0x6100, 0x6200) and
              tuple(ufs.cells(rtc["interrupts"])) == (0, 98, 1, 1), "PMK8350 resource")
    print("RTC source selection and four DT records matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
