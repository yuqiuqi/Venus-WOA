"""Read-only A06 screening on the existing pinned inputs."""
import argparse
from hashlib import sha256
import json
import platform
import re
from collections import Counter
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory
from tools import ufs, boot, interfaces
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify, cells


def classify(data):
    raw = []
    for m in re.finditer(re.escape(b"\\_SB.GIO0\0"), data):
        pos = m.start()-25
        check(pos >= 0, "negative start")
        fields = unpack_from("<BHBBHHBHHHBHHHH", data, pos)
        tag, size, rev, kind, flags, _, _, _, _, pins, index, src, vendor, n, pin = fields
        check((tag, rev, flags, pins, src, vendor) == (140, 1, 1, 23, 25, 35), "layout")
        check((n == 0 and kind in (0, 1) and index == 0) or
              (n == 1 and kind == 1 and index <= 3), "profile")
        check(size == 32+n and data[pos+35:pos+35+n] == b"\1"*n, "vendor")
        raw.append((kind, index, pin, n))
    return raw


def private(samples, merged, sources):
    def source(name, oid):
        return boot.source(boot.read(sources, name), oid)

    board = source("pinctrl-lahaina.c", "ca7b3e63c14532014977068913cb2765218f311d")
    common = source("pinctrl-msm.c", "788e3781a93667ec4704502c6e80e19f52329003")
    header = source("amlresrc.h", "7c3bd4ab60fce749bd0f86441e24cb421fd2bf54")
    boot.sequence(header, "struct aml_resource_gpio", "revision_id", "connection_type", "int_flags",
                  "pin_table_offset", "res_source_index", "res_source_offset", "vendor_offset", "vendor_length")
    boot.sequence(board, "[203] = UFS_RESET", "lahaina_reserved_gpios[]", "52, 53, 54, 55, 56, 57, 58, 59, -1",
                  ".reserved_gpios = lahaina_reserved_gpios", ".ngpios = 204", "qcom,lahaina-pinctrl")
    boot.sequence(common, "msm_gpio_init_valid_mask", "if (reserved)", "clear_bit(reserved[i], valid_mask)",
                  "chip->ngpio = ngpio", "chip->init_valid_mask = msm_gpio_init_valid_mask")
    for i in range(4):
        key = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        dt = verify(boot.read(samples if not i else merged, key),
                    ufs.PINS[key] if not i else boot.MERGED[i-1])
        tree, = ufs.forest(dt)
        node = tree["/soc/pinctrl@f000000"]
        check(node["compatible"] == b"qcom,lahaina-pinctrl\0" and
              cells(node["reg"]) == (0xf000000, 0x1000000) and
              cells(node["interrupts"]) == (0, 208, 4) and
              cells(node["#gpio-cells"]) == (2,) and node["gpio-controller"] == b"", "TLMM")
    key = "venus-dsdt.aml"
    aml = verify(boot.read(samples, key), ufs.PINS[key])
    raw = classify(aml)
    with TemporaryDirectory() as td:
        w = Path(td)
        (w/"ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], w)
        text = boot.read(w, "ref.dsl").decode()
    asl = []
    for part in text.split("Gpio")[1:]:
        if not part.startswith(("Int (","Io (")) or r'"\\_SB.GIO0"' not in part[:230]:
            continue
        body = part[:700].split("// Pin list", 1)
        index = int(re.search(r'GIO0", (0x..), ResourceConsumer',body[0])[1],16)
        pin = int(re.fullmatch(r"\s*(0x[0-9A-F]{4})\s*",body[1].split("}")[0])[1],16)
        vendor = int("RawDataBuffer (0x01)" in body[0])
        asl.append((int(part.startswith("Io")),index,pin,vendor))
    check(len(raw) == len(asl) == 63 and raw == asl, "disagreement")
    controller = interfaces.block(text, "Device", "GIO0")
    boot.sequence(controller, '"QCOM1A0C"', 'Method (_CRS,', "Memory32Fixed (ReadWrite,",
                  "0x0F100000,", "0x00300000,", "Return (RBUF)")
    outside = Counter(r for r in raw if r[2] >= 204)
    expected = Counter((0, 0, pin, 0) for pin in range(320, 641, 64))
    expected.update({(1, i, 255, 1): count for i, count in enumerate([23, 1, 1, 2])})
    check(outside == expected and not any(52 <= r[2] <= 59 or r[2] == 203 for r in raw), "domain")
    vendor_inside = sorted(r[2] for r in raw if r[2] < 204 and r[3])
    check(vendor_inside == [38, 94, 97], "vendor controls")

    def reject(data):
        try:
            check(classify(data) == asl, "reference mismatch")
        except ValueError:
            return
        raise AssertionError("unexpected match")

    tested = 0
    for m in re.finditer(re.escape(b"\\_SB.GIO0\0"), aml):
        start = m.start()-25
        for offset in (0,1,2,3,4,5,6,*range(14,35)):
            pos = start+offset
            reject(aml[:pos]+bytes([aml[pos]^1])+aml[pos+1:])
            tested += 1
        if aml[start+21] == 1:
            reject(aml[:start+35]+b"\0"+aml[start+36:])
            tested += 1
        reject(aml[:start+34])
        tested += 1
    check(tested == 1857, "fault coverage")
    print(json.dumps(dict(total=len(raw), outside=sorted(outside.items()), binding="UNKNOWN",
                          vendor_inside=vendor_inside, rejected=tested), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("gpio.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/gpio", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["gpio.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "gpio.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("pin >= 204", "pin > 204", 2),
        ("pin == 203", "pin == 202", 2),
        ("pin >= 52", "pin > 52", 2),
        ("pin <= 59", "pin < 59", 2),
        ("word(p+23)", "p[23]", 2),
        ("2u + p[16]", "2u + (p[16] & 1)", 2),
        ("n != 35 && n != 36", "n != 35", 2),
        ("word(p+14)", "p[14]", 4),
        ("word(p+19)", "p[19]", 4),
        ("i < sizeof controller", "i + 1 < sizeof controller", 4),
        ("p[35] != 1", "p[35] == 0", 4),
        ("profile != 1", "profile > 1", 5),
        ("p[16] > 3", "p[16] > 4", 5),
        ("unsigned category = 0;", "if (p[7]) return -1;\n    unsigned category = 0;", 6),
        ("p[16] != 0", "p[16] > 1", 5),
    ]:
        with mutant(work / "gpio.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "721150d12badf6581d2888fe509d78417b5f96926620463ed96a0abc7a2d05a9")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "gpio.c", "/Fogpio.obj"], work)
    obj = (work / "gpio.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "gpio.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "gpio.obj"], work)
    check(symbols.split() == ["venus_gpio_domain"], "exports")
    verify(obj, "d646a1989f73dd53fb76042a5b83f34f3530fc5aa3e0cc4721a3d9ab65654152")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
