"""A06. Ordered interrupt slots and conditional GpioClx bank layouts."""
import argparse
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
from struct import unpack_from
from hashlib import sha256
import json
import platform
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import ufs, boot, interfaces
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from contracts.gpio.replay import classify


EXPECTED = [(9, 240)] * 4 + [(9, 764), (9, 552), (3, 273), (3, 274),
                              (3, 301), (3, 409), (3, 732), (1, 679), (3, 685)]


def template(data):
    # Restricted to the pinned GIO0 buffer, excluding its AML wrapper.
    check(len(data) == 131 and data[:12] == bytes.fromhex("860900010000100f00003000")
          and data[-2:] == b"\x79\x00", "resource envelope")
    rows = []
    for offset in range(12, 129, 9):
        tag, length, flags, count, number = unpack_from("<BHBBI", data, offset)
        check((tag, length, count) == (137, 6, 1), "interrupt envelope")
        rows.append((flags, number))
    check(rows == EXPECTED, "interrupt order or attributes")
    return rows


def disassembly(text):
    controller = interfaces.block(text, "Device", "GIO0")
    crs = controller.split("Method (_CRS,")[1].split("Return (RBUF)")[0]
    matches = re.findall(r"Interrupt \(ResourceConsumer, (Level|Edge), ActiveHigh, "
                         r"(Shared|Exclusive), ,, \)\s*\{\s*0x([A-F0-9]+),\s*\}", crs)
    check(len(matches) == crs.count("Interrupt (") == 13, "interrupt count")
    return [(1 + 2*(mode == "Edge") + 8*(share == "Shared"), int(num, 16))
            for mode, share, num in matches]


def layouts(slots, pins, query):
    check(1 <= len(slots) <= 64 and query in pins, "scope")
    found = []
    for width in range(1, 65):
        for last in range(1, width+1):
            ends = list(accumulate([width]*(len(slots)-1) + [last]))
            if all(0 <= pin < ends[-1] for pin in pins):
                bank = bisect_right(ends, query)
                found.append((width, ends[-1], bank, slots[bank]))
    return found


def private(samples, docs):
    def doc(name, pin):
        return boot.source(boot.read(docs, name), pin)

    fw = doc("general-purpose-i-o--gpio-.md", "6f9bcbf4e1ae750864d988cef04f46879d41fbeb")
    rules = doc("partitioning-a-gpio-controller-into-banks-of-pins.md",
                "e3f55e330be64fb573629da02b83ed48efa96f4c")
    boot.sequence(fw, "64 or fewer", "the first interrupt listed is assigned to bank 0",
                  "listed once for each bank", "Shared")
    boot.sequence(rules, "maximum bank size", "64 pins", "TotalPins", "NumberOfPinsPerBank",
                  "last bank can have any number", "integer formula")
    name = "venus-dsdt.aml"
    aml = verify(boot.read(samples, name), ufs.PINS[name])
    resource = aml[60297:60428]
    rows = template(resource)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        check(rows == disassembly(boot.read(work, "ref.dsl").decode()), "iASL mismatch")
    faults = [resource[:i] for i in range(len(resource))]
    faults.extend(resource[:i] + bytes([b ^ 1]) + resource[i+1:] for i, b in enumerate(resource))
    faults.extend([resource + b"\0", resource[:12] + resource[39:],
                   resource[:48] + resource[57:66] + resource[48:57] + resource[66:]])
    for fault in faults:
        try:
            template(fault)
        except ValueError:
            continue
        raise ValueError("accepted changed resource")
    pins = [pin for _, _, pin, _ in classify(aml)]
    check(len(pins) == 63 and max(pins) == 640 and pins.count(320) == 1, "pins")
    slots = [number for _, number in rows]
    unique = list(dict.fromkeys(slots))
    check(len(unique) == 10 and not layouts(unique, pins, 320), "deduplication")
    actual = layouts(slots, pins, 320)
    oracle = [(w, t, 320//w, slots[320//w])
              for w in range(1, 65) for t in range(641, 833) if (t+w-1)//w == 13]
    check(actual == oracle and len(actual) == 767, "layouts")
    counts = Counter((bank, irq) for _, _, bank, irq in actual)
    check(counts == {(5, 552): 649, (6, 273): 118}, "ambiguity")
    print(json.dumps(dict(conditional=sorted(counts.items()), rejected=len(faults),
                          deduplicated_layouts=0, routing="UNKNOWN"), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("banks.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/banks", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["banks.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "banks.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("width > 64", "width >= 64", 1),
        ("width > 64", "width > 65", 4),
        ("slots > 64", "slots >= 64", 4),
        ("slots > 64", "slots > 65", 4),
        ("highest_reference >= total", "highest_reference > total", 2),
        ("query >= total", "query > total", 2),
        ("total <= width", "total < width", 2),
        ("total > width", "total >= width", 1),
        ("slots - 1", "slots - 0", 1),
        ("query / width", "query % width", 1),
        ("query / width", "(query & 255) / width", 1),
    ]:
        with mutant(work / "banks.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "bdab437396df58c45aa552d38158dc4cc2ef7f681212d36138a6714ae0abc285")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "banks.c", "/Fobanks.obj"], work)
    obj = (work / "banks.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "banks.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "banks.obj"], work)
    check(symbols.split() == ["venus_bank_index"], "exports")
    verify(obj, "3c14a37c65f89706f8b1ddd90124195d13f682933010a38f88c9bd9c33baa99b")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "DOCS"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
