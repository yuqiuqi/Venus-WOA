"""V08. Compare a single synthetic HFI codec property."""
import argparse
from hashlib import sha256
import platform
import re
from itertools import product
from struct import pack
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

PINS = {
    "vidc_hfi.h": "f8c28516c2c51462861e5019c42c5d714c70214c",
    "vidc_hfi_helper.h": "dcd1247acbcb6d100039b0deefc5ea7b80ff676e",
    "hfi_response_handler.c": "b129dec72f31d8fbc26328a42ea4fe73bdacac7b",
    "hfi_msgs.h": "8c2e17b0d36f092071d9c8c72123ba3704c712fb",
    "hfi_helper.h": "f44059f19505a0b33e582f8c6c0723bf7f6ce30b",
    "hfi_msgs.c": "0a041b4db9efc549621de07dd13b4a3a37a70d11",
    "hfi_parser.c": "3df241dc3a118bcdeb2c28a6ffdb907b644d5653",
}


def private(root):
    data = {k: boot.source(boot.read(root, k), v) for k, v in PINS.items()}
    for name in ("vidc_hfi_helper.h", "hfi_helper.h"):
        for codec, value in BITS.items():
            rows = re.findall(r"^#define HFI_VIDEO_CODEC_" + codec + r"\s+(0x\w+)$",
                              data[name], re.M)
            check(len(rows) == 1 and int(rows[0], 16) == value, "mask " + codec)
    check(re.search(r"^#define HFI_MSG_SYS_INIT\s+0x20001$", data["hfi_msgs.h"], re.M),
          "message")
    check(re.search(r"^#define HFI_PROPERTY_PARAM_CODEC_SUPPORTED\s+0x1009$",
                    data["hfi_helper.h"], re.M), "property")
    print("Seven Git blobs verified, eight codec constants and two Linux IDs")


BITS = {"H264": 2, "HEVC": 8192, "VP9": 16384, "MPEG2": 16}


def generate(work):
    def mask(names):
        return sum(BITS[n] for n in names)

    decoder = set(BITS)
    encoder = {"HEVC", "H264"}
    frame = [28, 0x20001, 0, 1, 0x1009, mask(decoder), mask(encoder)]
    rows = []

    def values(words):
        return ",".join(map(str, pack("<7I", *words)))

    def add(words, result):
        rows.append("{{%s},%d}," % (values(words), result))

    for index, result in enumerate((-2, -2, -3, -4, -4, -5, -5)):
        for bit in range(32):
            altered = frame.copy()
            altered[index] ^= 1 << bit
            if index >= 5 and frame[index] & (1 << bit):
                add(altered, -6 if index == 5 else -7)
            else:
                add(altered, result)
    for error in (1, 3, 0x01001002, 0xffffffff):
        add([*frame[:2], error, 0, 0, 0, 0], -3)
    for flags in product((0, 1), repeat=8):
        d = {name for name, bit in zip(BITS, flags[:4]) if bit}
        e = {name for name, bit in zip(BITS, flags[4:]) if bit}
        status = -5 if e - encoder else -6 if d != decoder else -7 if e != encoder else 0
        add([*frame[:5], mask(d), mask(e)], status)
    check(len(rows) == 484, "fixture count")
    (work / "fixtures.inc").write_text(
        "static const uint8_t sample[29] = {" + values(frame) + ",0};\n"
        "static const struct { uint8_t bytes[28]; int result; } cases[] = {\n"
        + "\n".join(rows) + "\n};\n")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("hfi.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/hfi", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["hfi.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "hfi.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != 28", "size < 28", 1),
        ("size != 28", "size > 28", 2),
        ("((uint32_t)b[3] << 24)", "0u", 4),
        ("word(p) != 28", "word(p) < 28", 4),
        ("0x20001", "0x20002", 3),
        ("word(p + 8) != 0", "(uint16_t)word(p + 8) != 0", 4),
        ("word(p + 12) != 1", "word(p + 12) > 1", 4),
        ("0x1009", "0x1008", 3),
        ("dec & ~decode", "(uint16_t)dec & ~decode", 4),
        ("enc & ~encode", "enc & ~decode", 4),
        ("dec != decode", "dec == 0", 4),
        ("enc != encode", "enc == 0", 4),
    ]:
        with mutant(work / "hfi.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "d041ddf5dc2bb2866bb15f5405800e3867fdd90d3397fc0da0c3f01beac6872b")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "hfi.c", "/Fohfi.obj"], work)
    obj = (work / "hfi.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "hfi.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "hfi.obj"], work)
    check(symbols.split() == ["venus_hfi_compare"], "exports")
    verify(obj, "e0124ee63613b3177defef8d360807f549765d9a039b40570fee48be50aa04c4")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, metavar="HFI")
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
