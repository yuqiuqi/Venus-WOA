"""P02. Classify isolated USB observations without a transport or charging policy."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack, unpack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check



# Local evidence labels, independent of the six LE wire words.
PROPERTIES = {(1, 1): 0, (2, 1): 0, (1, 2): 7, (2, 2): 6}


def expected(trace, data):
    profile, field, direction, pending, opened, received, age = unpack("<4B3I", trace)
    key = (profile, field)
    if (key not in PROPERTIES or (direction, pending) != (1, 1)
            or opened == 0 or opened != received or age >= 1000):
        return -1
    prefix = pack("<4I", 32778, 1, 50, PROPERTIES[key])
    if len(data) != 24 or data[:16] != prefix or data[20:] != bytes(4):
        return -1
    value = int.from_bytes(data[16:20], "little")
    if field == 1 and value not in (0, 1):
        return -1
    return value


def cases():
    for key, prop in PROPERTIES.items():
        trace = pack("<4B3I", *key, 1, 1, 257, 257, 999)
        frame = pack("<6I", 32778, 1, 50, prop, 1, 0)
        for i in range(40):
            for bit in range(8):
                row = bytearray(trace + frame)
                row[i] ^= 1 << bit
                yield row[:16], row[16:]
        for word in [0, 1, 2, 3, 6, 7, 10, 0x32, 0x100, 0x80000000, 0xffffffff]:
            for value in (0, 1, 2, 6, 0x7fffffff, 0x80000000, 0xffffffff):
                yield trace, pack("<6I", 32778, 1, 50, word, value, 0)
        for age in [0, 1, 998, 999, 1000, 1001, 0xffffffff]:
            for start, end in [(0, 0), (1, 1), (1, 2), (0xffffffff, 0xffffffff)]:
                yield pack("<4B3I", *key, 1, 1, start, end, age), frame
        for direction in (0, 1, 2, 255):
            for pending in (0, 1, 2, 255):
                yield pack("<4B3I", *key, direction, pending, 1, 1, 3), frame


def emit():
    for trace, frame in cases():
        yield "{{" + ",".join(map(str, trace+frame)) + "}," + str(expected(trace, frame)) + "LL},\n"


SOURCES = {
    "qti_battery_charger.c": "ce0db5a32b882bf84f9e103d1d9ceacb3a189c25",
    "mi_glink.h": "ea0b102a484bef2ca11a9bdfae915ec563dc9673",
    "qcom_battmgr.c": "3c2837ef3461730369b52a4edb096795a531926a",
    "linux_glink.h": "7cddf10277528ef219ebd4f9f1abed4c3da97c25",
}


def constant(text, name):
    values = re.findall(r"^#define\s+" + name + r"\s+(0x[0-9a-fA-F]+|\d+)\s*$", text, re.M)
    check(len(values) == 1, name)
    return int(values[0], 0)


def declaration(text, name):
    blocks = re.findall(r"\b" + name + r"(?:\[\w*\]\s*=)?\s*\{([^{}]*)\};", text)
    check(len(blocks) == 1, name)
    return blocks[0]


def mappings(sources):
    mi, mh, upstream, uh = (sources[key] for key in SOURCES)
    for header, spelling in [(mh, "u32"), (uh, "__le32")]:
        words = declaration(header, "pmic_glink_hdr").split()
        check(words == [spelling, "owner;", spelling, "type;", spelling, "opcode;"], "header")
    for text, name, value in [
        (mi, "MSG_OWNER_BC", 32778), (uh, "PMIC_GLINK_OWNER_BATTMGR", 32778),
        (mi, "MSG_TYPE_REQ_RESP", 1), (uh, "PMIC_GLINK_REQ_RESP", 1),
        (mi, "BC_USB_STATUS_GET", 50), (upstream, "BATTMGR_USB_PROPERTY_GET", 50),
        (mi, "BC_WAIT_TIME_MS", 1000),
    ]:
        check(constant(text, name) == value, name)
    names = [field.strip() for field in declaration(mi, "usb_property_id").split(",") if field.strip()]
    check(len(set(names)) == len(names) and all(re.fullmatch(r"USB_\w+", n) for n in names),
          "implicit enum")
    vendor = declaration(mi, "usb_prop_map")
    linux = declaration(upstream, "sm8350_usb_prop_map")
    for field, label in [(1, "ONLINE"), (2, "USB_TYPE")]:
        prop = "POWER_SUPPLY_PROP_" + label
        a = re.findall(r"\[(USB_\w+)\]\s*=\s*" + prop + r"\s*,", vendor)
        b = re.findall(r"\[" + prop + r"\]\s*=\s*(USB_\w+)\s*,", linux)
        check(len(a) == len(b) == 1, "map")
        check(names.index(a[0]) == PROPERTIES[1, field] and
              constant(upstream, b[0]) == PROPERTIES[2, field], "property ID")


def private(folder):
    sources = {name: boot.source(boot.read(folder, name), digest) for name, digest in SOURCES.items()}
    mappings(sources)
    for name, text in sources.items():
        reject(lambda raw: boot.source(raw, SOURCES[name]), text.encode() + b" ")
    for name, token in [
        ("mi_glink.h", "opcode;"), ("linux_glink.h", "owner;"),
        ("qti_battery_charger.c", "BC_USB_STATUS_GET"),
        ("qcom_battmgr.c", "BATTMGR_USB_PROPERTY_GET"),
        ("qti_battery_charger.c", "[USB_ADAP_TYPE]"),
        ("qcom_battmgr.c", "[POWER_SUPPLY_PROP_USB_TYPE]"),
        ("qti_battery_charger.c", "USB_VOLT_NOW,"),
        ("qcom_battmgr.c", "USB_ONLINE"),
    ]:
        reject(mappings, {**sources, name: sources[name].replace(token, "changed")})
    print("Four source files, 12 negatives")


PINS = {
    "wired.c": "64eae51a547434a8265015ba0fa64d77ecfa4f2a9a0e6e813093c73a4bbb5f99",
    "matrix.c": "fa49e74585e3979805e35e27c1df9c24d726f07e486dde6a1ce76ef11eedd800",
    "oracle": "b5620bec1c68bb709a16353fe9e40ee9a5a5d6c86b6eb9b21e5ce48e8465ea7b",
    "ELF": "ccf42bfd2b24a1fcc6dc3551dbe3b0ec1cae6273194142bcef7b5259fd37265e",
    "COFF": "b1881f6d5e3de5c7840e56e735cb6992c05f24918cf19b9703de971a61021825",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("wired.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/wired", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("wired.c", (work / "wired.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 1764, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["wired.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "wired.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("length != 16", "length < 16", 1),
        ("length != 16", "length > 16", 1),
        ("size != 24", "size < 24", 1),
        ("size != 24", "size > 24", 1),
        ("trace[0] != 2", "trace[0] > 2", 5),
        ("trace[2] != 1", "trace[2] == 0", 3),
        ("trace[3] != 1", "trace[3] > 1", 4),
        ("!generation", "generation == 23", 5),
        ("generation != word(trace+8)", "generation < word(trace+8)", 5),
        ("word(trace+12) >= 1000", "word(trace+12) > 1000", 5),
        ("word(trace+12) >= 1000", "word(trace+12) >= 999", 5),
        ("7u : 6u", "6u : 7u", 5),
        ("property = 0;", "property = 1;", 2),
        ("word(frame) != 32778", "word(frame) < 32778", 5),
        ("word(frame+4) != 1", "word(frame+4) > 1", 5),
        ("word(frame+8) != 0x32", "word(frame+8) < 0x32", 5),
        ("word(frame+12) != property", "word(frame+12) < property", 5),
        ("word(frame+20) != 0", "word(frame+20) == 19", 5),
        ("value > 1", "value >= 1", 2),
        ("value > 1", "value > 2", 5),
        ("return value;", "return (int32_t)value;", 5),
        ("case 2:", "case 3:", 5),
    ]:
        with mutant(work / "wired.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "wired.c", "/Fowired.obj"], work)
    obj = (work / "wired.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "wired.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "wired.obj"], work)
    check(symbols.split() == ["venus_usb_observation"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, metavar="SOURCE")
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
