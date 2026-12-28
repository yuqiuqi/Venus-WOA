"""Static UCS0 comparison. Execute only the original pinned synthetic probe."""
import argparse
from hashlib import sha1, sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from platform_checks.zones import replay as zones
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

DIR = ROOT/"validation/ucs"


def inventory(raw, text, pair):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    body = interfaces.block(clean, "Device", "UCS0").split("OperationRegion (USBC")[0].strip()
    verify(body.encode(), "b3b8f68c44cb1ae28ef9cd74c671a53157978cd3bea6049d4c20d5a323d8e3bc")
    first, second = body.split("Name (CRS1, ResourceTemplate")
    check(first.count("I2cSerialBusV2") == first.count("IC22") == clean.count("IC22") == 2
          and "I2cSerialBus" not in second, "conditional endpoints")
    check(raw[0x14af5:0x14b2d] == pair and raw.count(pair) == 1, "pair mismatch")
    print("UCS0 conditional pair matched")


def models(data):
    digest = sha1(b"blob %d\0" % len(data) + data).hexdigest()
    check(digest == "0e765c9c3746e8631424f537fa148cf6ce983193", "reference INF")
    text = " ".join(data.decode("utf-16").split())
    boot.sequence(text, "[QCOM.NTARM64.10.0...16299]",
                  r"QcUsbC_Device, ACPI\QCOM1AA4",
                  r"QcUsbC_Device_QRDR, ACPI\VEN_QCOM&DEV_1AA4&SUBSYS_QRDR8350")
    for suffix in ("", "_QRDR"):
        binary = "UCS0" + suffix.lstrip("_") + ".bin"
        boot.sequence(text, "[QcUsbC_Device" + suffix + ".NT]",
                      "CopyFiles = Drivers_Dir, Resources_dir_ucs0" + suffix,
                      "[QcUsbC_Device" + suffix + ".NT.HW]",
                      "AddReg = QcUsbC_Resource_ucs0" + suffix,
                      "[Resources_dir_ucs0" + suffix + "] " + binary,
                      "[QcUsbC_Resource_ucs0" + suffix + "]", "%13%\\" + binary)
    print("Two reference model and resource paths")


def private(samples, sources, inf, pair):
    check(boot.trace(sources)["checked_blobs"] == 18, "boot trace")
    zones.updater(boot.source(boot.read(sources, "lib"), "1c35cb5f33b599592a1e23e788e0735bdcc96192"))
    raw = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    zones.defaults(raw)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"reference.aml").write_bytes(raw)
        run(["iasl", "-d", "reference.aml"], work)
        inventory(raw, boot.read(work, "reference.dsl").decode(), pair)
    models(boot.read(inf.parent, inf.name))


def cases(work):
    source = verify(boot.read(DIR, "probe.asl"),
                    "b7ef56dacee8b9e6f90efc6f49549e6d8fdd311580447600d8d92682dc12fa55")
    (work/"probe.asl").write_bytes(source)
    run(["iasl", "probe.asl"], work)
    aml = verify(boot.read(work, "probe.aml"),
                 "d5cd308a082dbff22b2559fece4ec24982da47171906dbb631076df49fb7bd56")
    pair = aml[-58:-2]
    names = ("MTP08350", "QRD08350", "QRDR8350", "qrd08350", "QRD08351")
    values = (0, 1, 2, 3, 4, 259, 0xffffffff)
    rows = []
    for name in names:
        cmd = ";".join(f'execute PICK "{name}" 0x{v:X}' for v in values)
        report = run(["acpiexec", "-b", cmd, "probe.aml"], work)
        picks = [int(v, 16) for v in re.findall(r"\[Integer\] = ([0-9A-Fa-f]+)", report)]
        check(picks == [0xffffffffffffffff if (name, v) == ("QRD08350", 3) else 0
                        for v in values] and "ACPI: No outstanding allocations" in report, "probe")
        for v, pick in zip(values, picks, strict=True):
            for sub in names:
                for size in range(59):
                    expected = -1
                    if name in names[:2] and (sub, size) == (("QRDR8350", 56) if pick else (name, 0)):
                        expected = 0 if pick else 1
                    rows.append('{"%s",%du,"%s",%d,%d},\n' % (name, v, sub, size, expected))
    data = ("static uint8_t pair[] = {" + ",".join(map(str, aml[-58:])) + "};\n"
            "static const struct { char platform[9]; uint32_t value; char sub[9]; "
            "unsigned size; int expected; } rows[] = {\n" + "".join(rows) + "};\n").encode()
    (work/"cases.inc").write_bytes(data)
    verify(data, "1f48e6c2da0aa9161bdd421192b06bf7828454c1eb64b8ee9a0b49742781995b")
    print("rows", len(rows), sha256(data).hexdigest())
    return pair


def exercise(work):
    for name in ("branch.c", "test_branch.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_branch.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "branch.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "branch.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("length != 8", "length > 8", 1),
        ("width != 8", "width < 8", 1),
        ("!serial && !size", "!size", 1),
        ("!serial && !size", "!serial", 1),
        ("length != 8", "length < 8", 1),
        ("width != 8", "width > 8", 1),
        ("subtype != 3", "(uint8_t)subtype != 3", 2),
        ("i < 8", "i < 7", 2),
        ("size != 56", "size < 56", 1),
        ("i < 2", "i < 1", 3),
        ("d[3] != 2", "d[3] > 2", 3),
        ("hz != 400000", "hz > 400000", 3),
        ("d[16] !=", "d[16] > ", 3),
        ("j < sizeof", "j + 1 < sizeof", 3),
    ]:
        with mutant(work/"branch.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "branch.c", "/Fobranch.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "branch.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_ucs_branch" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "branch.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        pair = cases(Path(tmp))
        if args.private:
            private(*args.private, pair)
        exercise(Path(tmp))
