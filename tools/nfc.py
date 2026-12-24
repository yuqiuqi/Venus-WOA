"""N09 selected ACPI buffers and DT comparison. No AML execution."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory

from . import boot, interfaces, profile, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check

SLOTS = ("_CRS", "NFCS", "NFCP", "NFCF")


def templates():
    # Independent encoding with typed little-endian fields.
    def descriptor(tag, body):
        return pack("<BH", tag, len(body)) + body

    def gpio(kind, pin):
        body = pack("<BBHHBHHHBHHHH", 1, kind, 1, 0, 0, 0, 0, 23, 0, 25, 35, 0, pin)
        return descriptor(0x8c, body + b"\\_SB.GIO0\0") + b"\x79\0"

    serial = pack("<BBBBHBHIH", 1, 0, 1, 2, 0, 1, 6, 400000, 40)
    crs = descriptor(0x8e, serial + b"\\_SB.IC18\0") + gpio(0, 87)
    return (crs, gpio(1, 63), gpio(1, 62), gpio(1, 86))


def generate(work):
    rows = [f"{{{len(data)},{{{','.join(map(str, data))}}}}}" for data in templates()]
    (work / "nfc_cases.inc").write_text(
        "static struct { size_t size; uint8_t bytes[66]; } cases[] = {\n" +
        ",\n".join(rows) + "};\n")


def raw_profile(data):
    # Offsets are meaningful only inside the SHA-pinned, unmodified DSDT.
    check(data[77259:77277] == b"NFCD\x08_HID\x0dNXP1001\0", "device")
    check(data[78354:78363] == b"\x14\x08_STA\0\xa4\0", "status")
    offsets = (77320, 77394, 77440, 77567)
    for name, pos, body in zip(SLOTS, offsets, templates(), strict=True):
        length = b"\x45\x04" if name == "_CRS" else b"\x28"
        prefix = b"\x08" + name.encode() + b"\x11" + length + bytes((10, len(body)))
        check(data[pos-len(prefix):pos] == prefix and data[pos:pos+len(body)] == body,
              "buffer " + name)


def scope(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    node = interfaces.block(clean, "Device", "NFCD")
    check(node.count("Method (_STA,") == 1 and
          "Method (_STA, 0, NotSerialized) { Return (Zero) }" in node, "status")
    for slot, pin in zip(SLOTS, (87, 63, 62, 86), strict=True):
        marker = f"Name ({slot}, ResourceTemplate ()"
        check(node.count(marker) == 1, "slot")
        body = node.split(marker)[1].split("})", 1)[0]
        check(re.findall(r"\{ (0x[0-9A-F]+) \}", body) == [f"0x{pin:04X}"] and
              body.count(r"\\_SB.GIO0") == 1, "pin list")
        kinds = re.findall(r"\b(GpioInt|GpioIo|I2cSerialBusV2) \(", body)
        expected = ["I2cSerialBusV2", "GpioInt"] if slot == "_CRS" else ["GpioIo"]
        check(kinds == expected, "scope")
    for suffix, slot in (("NFPO", "NFCP"), ("NFFO", "NFCF")):
        check(r"Field (\_SB.GIO0." + suffix + r", ByteAcc, NoLock, Preserve) { Connection (\_SB.NFCD."
              + slot + ")" in node, "field connection")
    check(node.count("NFCS") == 1, "NFCS usage")
    for state in ("_PS0", "_PS3"):
        method = interfaces.block(node, "Method", state + ", 0, NotSerialized")
        check(r"\_SB.PEP0.FLD0 = DBUF" in method, "PEP")


def pins(tree):
    refs = ufs.index(tree)
    node = tree["/soc/i2c@884000/sn-nci@28"]
    check(node["pinctrl-names"] == b"default\0sleep\0", "states")
    for i, suffix in enumerate(("active", "suspend")):
        roles = (("enable", 62), ("fwdl", 86), ("clk_req", 63))
        for ref, (role, pin) in zip(cells(node[f"pinctrl-{i}"]), roles, strict=True):
            path = f"/soc/pinctrl@f000000/nfc/nfc_{role}_{suffix}"
            check(refs.get(ref) == path, "mux reference")
            mux = tree[path + "/mux"]
            check(mux["function"] == b"gpio\0" and
                  mux["pins"] == f"gpio{pin}\0".encode(), "mux pin")


def reject(function, value):
    try:
        function(value)
    except ValueError:
        return
    raise ValueError("fault survived")


def private(samples, merged, sources, work):
    def pinned(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])

    data = pinned("venus-dsdt.aml")
    raw_profile(data)
    (work / "ref.aml").write_bytes(data)
    run(["iasl", "-d", "ref.aml"], work)
    text = boot.read(work, "ref.dsl").decode()
    scope(text)
    regions = profile.asl(text)
    for pos in (77259, 77311, 77318, 77320, 77394, 77440, 77567, 78362):
        reject(raw_profile, data[:pos] + bytes([data[pos] ^ 1]) + data[pos+1:])
    for old, new in ((r"Connection (\_SB.NFCD.NFCP)", r"Connection (\_SB.NFCD.NFCS)"),
                     ("Name (NFCF,", "Name (NFCP,"), ("Name (NFCS,", "Name (NFCX,")):
        reject(scope, text.replace(old, new))
    dtbs = [pinned("venus-android.dtb")] + [
        ufs.verify(boot.read(merged, f"m{i}.dtb"), digest)
        for i, digest in enumerate(boot.MERGED)]
    for dtb in dtbs:
        profile.compare(dtb, regions)
        tree, = ufs.forest(dtb)
        pins(tree)
        for role in ("enable", "fwdl", "clk_req"):
            for suffix in ("active", "suspend"):
                path = f"/soc/pinctrl@f000000/nfc/nfc_{role}_{suffix}/mux"
                reject(pins, {**tree, path: dict(tree[path], pins=b"gpio87\0")})
    check(boot.trace(sources)["checked_blobs"] == 18, "boot inventory")
    print("N09 static: four trees, IC18 IRQ 615, NFCD _STA zero, installed status UNKNOWN")


def matrix(work):
    generate(work)
    print("input", sha256((work / "nfc_cases.inc").read_bytes()).hexdigest())
    sources = ["tools/nfc.c", "tests/nfc_matrix.c"]
    for name in [*sources, "tools/nfc.h", "tests/linux_start.S"]:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())

    run(["gcc", "-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all",
         "-c", sources[1], "-o", "matrix.o"], work)

    def test(rc):
        flags = ["-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", sources[0], "matrix.o", "-o", "host"], work)
        run(["./host"], work, rc=rc)
        for i, source in enumerate(sources + ["tests/linux_start.S"]):
            if i and (work / f"{i}.o").exists():
                continue
            opts = flags + ["-ffreestanding"] if i < 2 else []
            run(["clang", "--target=aarch64-linux-gnu", *opts, "-c", source, "-o", f"{i}.o"], work)
        run(["ld.lld", "-static", "-e", "_start", "0.o", "1.o", "2.o", "-o", "guest"], work)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256((work / "guest").read_bytes()).hexdigest()

    restored = test(0)
    for before, after, rc in [
            ("slot > 3", "slot > 4", 5), ("size !=", "size <", 3), ("size !=", "size >", 4),
            ("p[0] != 0x8e", "p[0] == 0x8e", 2),
            ("word(p+1) != 25", "word(p+1) < 25", 6),
            ("word(p+16) != 40", "word(p+16) < 40", 6),
            ("!= 400000", "< 400000", 6), ("i < 10", "i < 9", 6),
            ("p[4] == (slot != 0)", "p[4] <= 1", 6),
            ("word(p+14) == 23", "word(p+14) <= 23", 6),
            ("word(p+17) == 25", "word(p+17) <= 25", 6),
            ("word(p+19) == 35", "word(p+19) >= 35", 6),
            ("word(p+23) == line", "word(p+23) <= line", 6),
            ("word(p+35) == 0x79", "p[35] == 0x79", 6)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fonfc.obj"], work)
    print("COFF", sha256(boot.read(work, "nfc.obj")).hexdigest(), "ELF", restored)
    ufs.verify(boot.read(work, "nfc.obj"), "d715c2550547d3e020ba7822c4893644a287a0dbc4b1f40424a66b158ffb1206")
    check(restored == "50425a91b51e5ce6e9c6950cf86bdf2c8dcce6671b9ddfdf5e10e11b7da83bd9",
          "guest drift")
    check(not run(["llvm-nm", "--undefined-only", "nfc.obj"], work).strip(), "undefined")
    check("Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)" in
          run(["llvm-readobj", "--file-headers", "nfc.obj"], work), "machine")
    print("44880 byte substitutions per architecture, Windows NOT_RUN, physical NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.private:
            private(*args.private, Path(tmp))
        matrix(Path(tmp))
