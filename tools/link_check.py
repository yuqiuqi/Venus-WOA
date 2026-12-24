"""Local Windows ARM64 PE link experiment. Never load or retain the image."""
from hashlib import sha256
from struct import unpack_from
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from . import evidence
from .ufs import check, verify

EXPORTS = sorted(("venus_overlap", "venus_mask_match", "venus_spi_match",
                  "venus_ufs_clocks", "venus_usb_irq_diff", "venus_battery_sample",
                  "venus_check", "venus_panel_us", "venus_finger", "venus_tx_index"))


def run(work, *args):
    return subprocess.check_output(args, cwd=work, stdin=subprocess.DEVNULL, timeout=60)


COOKIES = {b"__security_cookie", b"__security_check_cookie"}
PARTIAL = [name for name in EXPORTS if name != "venus_usb_irq_diff"]


def blocked(result):
    ref = b">>> referenced by usb_irq.obj:(venus_usb_irq_diff)"
    expected = [b"lld-link: error: undefined symbol: " + name + b"\n" + ref + b"\n" + ref
                for name in COOKIES]
    blocks = result.stderr.rstrip(b"\n").split(b"\n\n")
    check(result.returncode == 1 and not result.stdout and
          sorted(blocks) == sorted(expected),
          "unexpected full link")


def build(work):
    objects = []
    for row in evidence.report()["helpers"]:
        name = row["helper"]
        obj = name + ".obj"
        run(evidence.ROOT, "clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
            "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
            "/clang:-ffreestanding", "/c", "tools/" + name + ".c",
            "/Fo" + str(work / obj))
        verify((work / obj).read_bytes(), row["arm64_coff"])
        symbols = run(work, "llvm-nm", "--undefined-only", "--just-symbol-name", obj)
        check(set(symbols.split()) == (COOKIES if name == "usb_irq" else set()), "undefined")
        objects.append(obj)
    base = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib"]
    result = subprocess.run(base + ["/out:full.dll"] + ["/export:" + n for n in EXPORTS]
                           + objects, cwd=work, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    blocked(result)
    print(result.stderr.decode().strip())
    check(not (work / "full.dll").exists(), "unexpected full image")
    run(work, *base, "/out:probe.dll", *("/export:" + n for n in PARTIAL),
        *(obj for obj in objects if obj != "usb_irq.obj"))
    return (work / "probe.dll").read_bytes()


PIN = "9e1720709323630624ea70958f470036c9538a4a407c4d21ae5a6199aead9716"


def audit(data):
    """Exact LLD 19.1.7 profile only. Never use to approve arbitrary binaries."""
    check(len(data) == 3072 and data[:2] == b"MZ", "size")
    pe = 120
    check(unpack_from("<I", data, 60) == (pe,) and data[pe:pe+4] == b"PE\0\0", "signature")
    check(unpack_from("<HHIIIHH", data, pe+4) == (0xaa64, 2, 0, 0, 0, 240, 0x2022), "COFF")
    opt = pe + 24
    check(unpack_from("<H", data, opt) == (0x20b,), "PE32+")
    check(unpack_from("<I", data, opt+16) == (0,), "entry")
    check(unpack_from("<III", data, opt+108) == (16, 0x2009, 280), "directories")
    check(data[opt+120:opt+240] == bytes(120), "non-export directory")
    for i, (name, rva, size, raw, flags) in enumerate((
            (b".text", 4096, 1536, 1024, 0x60000020),
            (b".rdata", 8192, 512, 2560, 0x40000040))):
        section = opt+240+40*i
        check(data[section:section+8] == name.ljust(8, b"\0") and
              unpack_from("<III12xI", data, section+12) == (rva, size, raw, flags), "sections")
    # This fixed export directory starts nine bytes into .rdata.
    base = 2560 + 9
    count, named, addresses, names, ordinals = unpack_from("<5I", data, base+20)
    check(count == named == len(PARTIAL), "exports")

    def offset(rva, size):
        check(0x2009 <= rva <= 0x2009 + 280 - size, "export bounds")
        return base + rva - 0x2009

    for i, expected in enumerate(PARTIAL):
        idx, = unpack_from("<H", data, offset(ordinals + 2*i, 2))
        check(idx == i, "ordinal")
        address, = unpack_from("<I", data, offset(addresses + 4*i, 4))
        check(4096 <= address < 4096 + 1536 and address % 4 == 0, "code")
        text, = unpack_from("<I", data, offset(names + 4*i, 4))
        n = len(expected) + 1
        start = offset(text, n)
        check(data[start:start+n] == expected.encode() + b"\0", "name")
    return PARTIAL.copy()


def experiment():
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        image = build(work)
        symbols = audit(image)
        verify(image, PIN)
        report = run(work, "llvm-readobj", "--file-headers", "--coff-exports",
                     "--coff-imports", "probe.dll")
        check(b"Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)" in report and
              b"AddressOfEntryPoint: 0x0\n" in report and b"Import {" not in report and
              re.findall(r"^  Name: (.*)$", report.decode(), re.M) == symbols, "LLVM")
        return sha256(image).hexdigest()


if __name__ == "__main__":
    first = experiment()
    check(first == experiment(), "repeat")
    print("Eight-object link BLOCKED on usb_irq security runtime symbols.")
    print("Seven-object no-entry PE only.", len(PARTIAL), "exports. SHA256", first)
    print("WDK NOT_ATTEMPTED. Windows NOT_RUN. Physical NOT_TESTED.")
