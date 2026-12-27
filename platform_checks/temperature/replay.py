"""P06. Synthetic raw word arithmetic only. No temperature or control output."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import random
import re
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.wired.replay import SOURCES, constant, declaration
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def expected(word):
    signed = int.from_bytes(word.to_bytes(4, "little"), "little", signed=True)
    negative = signed < 0
    # Nearest differs from truncation at residues 5 to 9 in magnitude.
    remainder = abs(signed) % 10
    signed_risk = -(2**31) <= signed < -(2**31)+5 or signed >= 2**31-5
    wraps = word >= 2**32-5
    # Negative inputs truncate to a nonpositive value. Without wrap the
    # unsigned path is strictly positive. The five wrapped cases truncate to 0.
    disagreement = not wraps and (negative or remainder >= 5)
    return (int(not signed_risk and remainder >= 5) + 2*disagreement
            + 4*signed_risk + 8*wraps + 16*negative)


def emit():
    generator = random.Random(8350)
    words = {generator.getrandbits(32) for _ in range(4096)}
    for center in (0, 2**31, 2**32):
        words.update(range(max(0, center-128), min(2**32, center+128)))
    for word in sorted(words):
        yield f"{{{word}u,{expected(word)}}},\n"


HEADERS = {
    "math.h": "0198c92cbe3ef56ee1e3a88c3fbf8f2fa5461bf6",
    "kernel.h": "e9c86256b8c6bf7eee8957bc4776a1318a13f8ba",
    "power_supply.h": "28f503e500dd1c94657fa3469c775ad9b41ae166",
}


def inspect(data):
    vendor, linux = data["qti_battery_charger.c"], data["qcom_battmgr.c"]
    fields = [v.strip() for v in declaration(vendor, "battery_property_id").split(",")]
    check(fields.index("BATT_TEMP") == 13 and constant(linux, "BATT_TEMP") == 12, "property")
    check(re.search(r"\bu32\s+\*prop;", declaration(vendor, "psy_state")), "cache")
    check("int intval;" in declaration(data["power_supply.h"], "power_supply_propval"), "integer")
    path = vendor.partition("static int battery_psy_get_prop(")[2].partition("case POWER_SUPPLY_PROP_TEMP:")[2]
    boot.sequence(path.partition("break;")[0], "defined(CONFIG_BQ_FUEL_GAUGE)",
                  "intval = pst->prop[prop_id]", "intval / 10;", "#else",
                  "DIV_ROUND_CLOSEST((int)pst->prop[prop_id], 10)", "#endif")
    check("unsigned int temperature;" in declaration(linux, "qcom_battmgr_status"), "status")
    callback = linux.partition("static void qcom_battmgr_sm8350_callback(")[2]
    boot.sequence(callback, "unsigned int val;", "case BATT_TEMP:", "val = le32_to_cpu(",
                  "temperature = DIV_ROUND_CLOSEST(val, 10);", "case BATT_TECHNOLOGY:")
    bodies = []
    for header in ("math.h", "kernel.h"):
        body = data[header].partition("#define DIV_ROUND_CLOSEST(x, divisor)")[2].split("\n}", 1)[0]
        boot.sequence(body, "typeof(x)", "typeof(divisor)", "typeof(x))-1",
                      "+ ((__d) / 2)", "- ((__d) / 2)")
        bodies.append(body.split())
    check(bodies[0] == bodies[1], "rounding macro drift")


def private(sources, headers):
    data = {name: boot.source(boot.read(headers, name), pin) for name, pin in HEADERS.items()}
    for name in ("qti_battery_charger.c", "qcom_battmgr.c"):
        data[name] = boot.source(boot.read(sources, name), SOURCES[name])
    inspect(data)
    for name, before in [
        ("math.h", "typeof(x)"), ("kernel.h", "typeof(divisor)"),
        ("power_supply.h", "int intval;"), ("qti_battery_charger.c", "BATT_TEMP"),
        ("qti_battery_charger.c", "intval / 10;"), ("qti_battery_charger.c", "(int)pst->prop"),
        ("qcom_battmgr.c", "unsigned int val;"), ("qcom_battmgr.c", "unsigned int temperature;"),
        ("qcom_battmgr.c", "DIV_ROUND_CLOSEST(val, 10)"),
    ]:
        reject(inspect, {**data, name: data[name].replace(before, "invalid")})
    print("Five source pins and nine altered-source rejections. Firmware unknown.")


PINS = {
    "temperature.c": "23746354da49f7ac70ac80dee7ec55e979a3d109b27289352dc635be53cb0a97",
    "matrix.c": "b3cbb250fcd00569eca71ca7adebc29e8d927f329f2dd3abcd649279bba01009",
    "oracle": "93d95572b317638ea540ae1793fccb0e878129dcbd883aaac203598221c5d38f",
    "ELF": "9bfd994bba53ba85ffbe13c4ad3d2096be939e3c2332d92d9f4a4658093dccaf",
    "COFF": "7c51a3d7848d4e1b07995e732cd0d024ad11d8f6d197a0f88720e8e0fde10c22",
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
    for name in ("temperature.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/temperature", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("temperature.c", (work / "temperature.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 4608, "oracle count")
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
        run(host + flags + ["temperature.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "temperature.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("word > INT32_MAX", "word >= INT32_MAX", 1),
        ("4294967296", "4294967295", 1),
        ("? 16 : 0", "? 0 : 0", 1),
        ("value / 10", "value / 11", 1),
        ("? -5 : 5", "? -4 : 5", 1),
        ("? -5 : 5", "? -5 : 4", 1),
        ("biased < INT32_MIN", "biased <= INT32_MIN", 1),
        ("biased > INT32_MAX", "biased >= INT32_MAX", 1),
        ("else if (biased", "if (biased", 1),
        ("biased / 10", "biased / 9", 1),
        ("(uint64_t)word + 5", "(uint64_t)word + 4", 1),
        ("wide > UINT32_MAX", "wide >= UINT32_MAX", 1),
        ("(uint32_t)wide / 10u", "(int64_t)wide / 10", 1),
        ("result |= 2", "result = 2", 1),
    ]:
        with mutant(work / "temperature.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "temperature.c", "/Fotemperature.obj"], work)
    obj = (work / "temperature.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "temperature.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "temperature.obj"], work)
    check(symbols.split() == ["venus_temperature_conflicts"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
