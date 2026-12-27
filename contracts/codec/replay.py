"""V08. Synthetic table projection for ordinary Lahaina video."""
import argparse
from hashlib import sha256
import platform
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

PINS = {
    "msm_vidc_platform.c": "fa2e214f4ef79868dc33b82509aa80bf2155592d",
    "msm_vidc_internal.h": "7cd94d1e891ebd442d5a8b469f44c8982041665d",
    "msm_vidc_common.c": "4b3377c88da20ab8f72588fd6f1bca2831259e57",
}
PAIRS = [("DEC", c) for c in ("H264", "HEVC", "VP9", "MPEG2")]
PAIRS += [("ENC", c) for c in ("H264", "HEVC")]
FIELDS = ("FRAME_WIDTH", "FRAME_HEIGHT", "MBS_PER_FRAME", "MBS_PER_SECOND", "FRAMERATE")
DEC = (96, 8192, 96, 8192, 36, 138240, 36, 7833600, 1, 960)
ENC = (128, 8192, 128, 8192, 64, 138240, 64, 7833600, 1, 960)
TABLE = [DEC, DEC, (96, 4096, 96, 4096, 36, 36864, 36, 2211840, 1, 60),
         (96, 1920, 96, 1920, 36, 8160, 36, 244800, 1, 30), ENC, ENC]


def project(text):
    def block(name):
        return text.split(name + "[] = {", 1)[1].split("};", 1)[0]

    pairs = re.findall(r"{(DEC|ENC), (\w+)}", block("default_codecs"))
    check(pairs == PAIRS, "codec list")
    result = {pair: {} for pair in pairs}
    count = 0
    for line in block("lahaina_capabilities").splitlines():
        row = re.fullmatch(r"\s*{CAP_(\w+), (\w+), (\w+), (\d+), (\d+), 1, \d+},", line)
        if row and row[1] in FIELDS:
            count += 1
            for (domain, codec), entry in result.items():
                if row[2] in (domain, "DOMAINS_ALL") and row[3] in (codec, "CODECS_ALL"):
                    entry[row[1]] = int(row[4]), int(row[5])
    check(count == 19, "row count")
    return [tuple(v for key in FIELDS for v in entry[key]) for entry in result.values()]


def private(root):
    data = {k: boot.source(boot.read(root, k), v) for k, v in PINS.items()}
    source = data["msm_vidc_platform.c"]
    check(project(source) == TABLE, "table")
    for old, new in [("2211840", "2211839"), ("244800", "244799"), ("7833600", "7833601")]:
        check(project(source.replace(old, new)) != TABLE, "missed limit drift")
    print("Three Git blobs verified, 19 rows, six profiles, three drift cases")


def generate(work):
    rows = ",\n".join("{" + ",".join(map(str, row)) + "}" for row in TABLE)
    (work / "limits.inc").write_text("static const unsigned limits[6][10] = {\n" + rows + "};\n")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("codec.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/codec", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["codec.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "codec.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("direction > 1", "direction > 2", 1),
        ("codec > 3", "codec > 4", 1),
        ("codec > 1", "codec > 2", 1),
        ("128 : 96", "96 : 96", 1),
        ("1920", "1921", 1),
        ("4096", "4097", 1),
        ("8192", "8193", 1),
        ("fps == 0", "fps == 2", 1),
        ("fps > rate", "fps >= rate", 1),
        ("width - 1", "width", 1),
        ("height - 1", "height", 1),
        ("8160", "8159", 1),
        ("36864", "36863", 1),
        ("blocks > frame", "blocks >= frame", 1),
        ("7833600", "7833599", 1),
        ("blocks * fps >", "blocks * fps >=", 1),
    ]:
        with mutant(work / "codec.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "2d8c3e50a8f9b81005dd482fbd3c8966eb5cabc0ce03060ecb3ca4d3d74b4aa6")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "codec.c", "/Focodec.obj"], work)
    obj = (work / "codec.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "codec.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "codec.obj"], work)
    check(symbols.split() == ["venus_codec_screen"], "exports")
    verify(obj, "f4287b809451b7568a0506ff9acf263a54cd8dae3c87ecd4c5f9181c063f881b")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, metavar="VIDC")
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
