"""Pinned USB child interrupt comparison. Unprivileged, offline, no AML execution."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory

from . import boot, usb, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check

COFF = "5ad79da4171a8f630e7cadb6dff4ad65e7211edcaee9b90a2fa5edb970690b94"
PDC = "/soc/interrupt-controller@b220000"
OFFSETS = {"USB0": 0x13ecf, "UFN0": 0x140a2, "USB1": 0x142ac, "UFN1": 0x144cc}


def encode(ids):
    records = []
    for i, number in enumerate(ids):
        # Consumer, active high, shared. All except core marked wake capable.
        flags = 1 | 8 | (16 if i else 0) | (2 if i >= 3 else 0)
        records.append(struct.pack("<BHBBI", 137, 6, flags, 1, number))
    return b"".join(records) + b"\x79\0"


def oracle(raw, route):
    if len(route) not in (2, 5) or len(raw) != 9 * len(route) + 2:
        return -1
    ids = tuple(number for _, _, _, _, number in struct.iter_unpack("<BHBBI", raw[:-2]))
    if raw != encode(ids):
        return -1
    for group in (ids, route):
        if len(set(group)) != len(group) or not all(32 <= x < 1020 for x in group):
            return -1
    return sum(2**i for i, pair in enumerate(zip(ids, route)) if pair[0] != pair[1])


def synthetic():
    for route in [(32, 1019), (77, 901, 405, 301, 602)]:
        raw = encode(route)
        for size in range(len(raw), -1, -1):
            yield raw[:size], route
        yield raw + b"\0", route
        for i in range(len(raw)*8):
            copy = bytearray(raw)
            copy[i//8] ^= 1 << (i % 8)
            yield bytes(copy), route
        for n in (0, 31, 32, 1019, 1020, 0xffffffff, route[1]):
            other = (n, *route[1:])
            yield raw, other
            yield encode(other), route
        for mask in range(1 << len(route)):
            yield raw, tuple(200+i if mask >> i & 1 else v for i, v in enumerate(route))
        for count in (0, 1, 3, 4, 6):
            unsupported = tuple(range(100, 100+count))
            yield raw, unsupported
            if count < 5:
                yield encode(unsupported), unsupported


def templates(raw, text):
    clean = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    result = {}
    for name, pos in OFFSETS.items():
        function = name.startswith("UFN")
        count = 2 if function else 5
        size = count * 9 + 2
        prefix = b"\x08_CRS\x11" + bytes((size + 3, 10, size))
        check(raw[pos-len(prefix):pos] == prefix, "fixed buffer header")
        spans = re.findall(r"^            Device \(" + name +
                           r"\)\s*\{(.*?)^            \}", clean, re.M | re.S)
        body, = spans
        address = "One" if function else "Zero"
        check(re.search(r"^                Name \(_ADR, " + address + r"\)", body, re.M)
              and re.search(r"^                Name \(_S0W, 0x03\)", body, re.M), "child attributes")
        template, = re.findall(r"^                Name \(_CRS, ResourceTemplate \(\)\s*\{(.*?)^                \}\)",
                               body, re.M | re.S)
        matches = re.findall(r"Interrupt \(ResourceConsumer, (Level|Edge), ActiveHigh, "
                             r"(Shared(?:AndWake)?), ,, \)\s*\{\s*(0x[0-9A-F]+),\s*\}", template)
        check(len(matches) == count and template.count("Interrupt (") == count, "interrupt count")
        for i, (sense, sharing, _) in enumerate(matches):
            check(sense == ("Edge" if i >= 3 else "Level") and
                  sharing == ("SharedAndWake" if i else "Shared"), "IRQ attributes")
        ids = tuple(int(x[2], 16) for x in matches)
        payload = raw[pos:pos+size]
        check(payload == encode(ids), "binary and iASL disagreement")
        result[name] = payload
    return result


def routes(data, declarations):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    gic, = cells(tree["/"]["interrupt-parent"])
    node = tree[PDC]
    check(node["compatible"] == b"qcom,lahaina-pdc\0" and
          cells(node["interrupt-parent"]) == (gic,), "PDC layout")
    ranges = cells(node["qcom,pdc-ranges"])
    by_pin = {}
    for start, base, count in zip(ranges[::3], ranges[1::3], ranges[2::3], strict=True):
        check(0 < count <= 988 and start + count <= 2**32 and base + count <= 988, "PDC range")
        for pin, number in zip(range(start, start+count), range(base+32, base+count+32)):
            check(pin not in by_pin, "overlap")
            by_pin[pin] = number
    check([k for k, v in by_pin.items() if v == 563] == [81], "inverse number")
    compared = usb.compare(data, declarations)
    for i, address in enumerate(("a600000", "a800000")):
        n = tree["/soc/ssusb@" + address]
        check(n["qcom,use-pdc-interrupts"] == b"", "PDC marker")
        dp, a, fa, power, kind, spi, fp, ss, b, fb, dm, c, fc = cells(n["interrupts-extended"])
        check(all(refs[h] == PDC for h in (dp, ss, dm)) and power == gic and kind == 0
              and (a, b, c) == ((12, 16, 13) if i else (14, 17, 15))
              and (fa, fp, fb, fc) == (1, 4, 4, 1), "wrapper pins")
        route = (170 if i else 165, spi+32, by_pin[b], by_pin[c], by_pin[a])
        check(compared[i]["dt_irq"] == list(zip(route, (4, 4, 4, 1, 1))), "ordered route")
        yield route


def private(samples, merged, work):
    def read(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])
    raw = read("venus-dsdt.aml")
    (work / "dsdt.aml").write_bytes(raw)
    run(["iasl", "-d", "dsdt.aml"], work)
    text = boot.read(work, "dsdt.dsl").decode()
    buffers = templates(raw, text)
    for pos in OFFSETS.values():
        for offset in (-1, 3, 5):
            changed = bytearray(raw)
            changed[pos + offset] ^= 1
            try:
                templates(changed, text)
            except ValueError:
                continue
            raise RuntimeError("missed descriptor drift")
    declarations = usb.asl(text)
    trees = [read("venus-android.dtb")]
    for i, pin in enumerate(boot.MERGED):
        trees.append(ufs.verify(boot.read(merged, f"m{i}.dtb"), pin))
    for tree in trees:
        for i, route in enumerate(routes(tree, declarations)):
            for name, expected, mask in [(f"USB{i}", route, 4*i), (f"UFN{i}", route[:2], 0)]:
                check(oracle(buffers[name], expected) == mask, "unexpected mismatch " + name)
                yield buffers[name], expected


def matrix(work, cases):
    lines = []
    for raw, route in cases:
        check(len(raw) <= 48 and len(route) <= 6, "case size")
        data = ",".join(map(str, raw)) or "0"
        ids = ",".join(f"{n}u" for n in route) or "0"
        lines.append(f"{{{{{data}}},{{{ids}}},{len(raw)},{len(route)},{oracle(raw, route)}}}")
    header = ("static const struct row {uint8_t data[48]; uint32_t route[6]; "
              "size_t size, count; int want;} rows[]={\n" + ",\n".join(lines) + "};\n")
    (work / "irq_cases.inc").write_text(header, encoding="ascii")
    sources = ["tools/usb_irq.c", "tests/usb_irq_matrix.c"]
    for name in [*sources, "tools/usb_irq.h", "tests/linux_start.S"]:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())

    def test(rc):
        flags = ["-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", *sources, "-o", "host"], work)
        run(["./host"], work, rc=rc)
        for i, source in enumerate(sources + ["tests/linux_start.S"]):
            opts = flags + ["-ffreestanding"] if i < 2 else []
            run(["clang", "--target=aarch64-linux-gnu", *opts, "-c", source, "-o", f"{i}.o"], work)
        run(["ld.lld", "-static", "-e", "_start", "0.o", "1.o", "2.o", "-o", "guest"], work)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256((work / "guest").read_bytes()).hexdigest()

    restored = test(0)
    for before, after, rc in [("if (!data ||", "if (!data) return 0;\n    if (!data ||", 1),
                              ("if (!data ||", "if (!route) return 0;\n    if (!data ||", 1),
                              ("count != 2 && count != 5", "count != 2 && count != 3 && count != 5", 2),
                              ("p[3] != flags[i]", "(p[3] | 16) != (flags[i] | 16)", 2),
                              ("id >= 1020", "id >= 1019", 5),
                              ("1 << i", "1 << (i + 1)", 4)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fousb_irq.obj"], work)
    ufs.verify(boot.read(work, "usb_irq.obj"), COFF)
    print("cases", len(lines), "ELF", restored, "COFF", COFF)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        rows = list(synthetic())
        if args.private:
            rows.extend(private(*args.private, folder))
        matrix(folder, rows)
