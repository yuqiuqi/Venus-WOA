"""P01 detached battery property shape checks. No device or model output."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import random
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.wired.replay import SOURCES, constant, declaration, mappings
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


# Semantic selector order is local. The two rows are independent source observations.
IDS = {1: (17, 18, 19, 20, 21), 2: (16, 17, 18, 19, 20)}


def expected(profile, field, data):
    if profile not in IDS or field not in range(1, 6):
        return -1
    if data[:16] != pack("<4I", 32778, 1, 48, IDS[profile][field-1]):
        return -1
    payload = data[16:]
    if field != 3:
        return 0 if len(payload) == 8 and payload[4:] == bytes(4) else -1
    name, sep, unused = payload.partition(b"\0")
    return 1 if len(payload) == 128 and name and sep and not any(unused) else -1


def samples():
    scalar = pack("<2I", 777, 0)
    string = b"X" * 127 + b"\0"
    for profile, props in IDS.items():
        # Match the extrapolated property so only the selector guard can reject.
        for invalid, adjacent in ((0, props[0]-1), (6, props[-1]+1)):
            yield profile, invalid, pack("<4I", 32778, 1, 48, adjacent) + scalar
        for field, prop in enumerate(props, 1):
            header = pack("<4I", 32778, 1, 48, prop)
            frame = header + (string if field == 3 else scalar)
            for n in range(len(frame)+1):
                yield profile, field, frame[:n]
            yield profile, field, frame + b"\0"
            for i in range(len(frame)*8):
                fault = bytearray(frame)
                fault[i//8] ^= 1 << (i % 8)
                yield profile, field, bytes(fault)
            for other in (0, 1, 2, 3, 4, 5, 6, 2**32-1):
                yield other, field, frame
                yield profile, other, frame
            for n in range(15, 23):
                for payload in (scalar, string):
                    yield profile, field, header[:12] + pack("<I", n) + payload
            if field == 3:
                for n in range(129):
                    value = header + b"A"*n + bytes(128-n)
                    yield profile, field, value
                    if n < 127:
                        yield profile, field, value[:-1] + b"B"
    rng = random.Random(8350)
    for _ in range(512):
        yield rng.randrange(1, 3), rng.randrange(1, 6), rng.randbytes(rng.choice([24, 144]))


def emit():
    for profile, field, data in samples():
        values = ",".join(map(str, data)) or "0"
        yield f"{{{profile}u,{field}u,{len(data)},{expected(profile, field, data)},{{{values}}}}},\n"


def inspect(data):
    mappings(data)
    mi = data["qti_battery_charger.c"]
    linux = data["qcom_battmgr.c"]
    for src, key, value in [(mi, "MAX_STR_LEN", 128), (linux, "BATTMGR_STRING_LEN", 128),
                            (mi, "BC_BATTERY_STATUS_GET", 48), (linux, "BATTMGR_BAT_PROPERTY_GET", 48)]:
        check(constant(src, key) == value, key)
    enum = [x.strip() for x in declaration(mi, "battery_property_id").split(",") if x.strip()]
    check(len(set(enum)) == len(enum) and all(re.fullmatch(r"BATT_\w+", x) for x in enum), "enum")
    v = " ".join(declaration(mi, "battery_prop_map").split())
    u = " ".join(declaration(linux, "sm8350_bat_prop_map").split())
    for i, (symbol, name) in enumerate([
        ("CHG_FULL_DESIGN", "CHARGE_FULL_DESIGN"), ("CHG_FULL", "CHARGE_FULL"),
        ("MODEL_NAME", "MODEL_NAME"), ("TTF_AVG", "TIME_TO_FULL_AVG"),
        ("TTE_AVG", "TIME_TO_EMPTY_AVG"),
    ]):
        prop = "BATT_" + symbol
        getter = "POWER_SUPPLY_PROP_" + name
        check(enum.index(prop) == IDS[1][i] and constant(linux, prop) == IDS[2][i], prop)
        check(v.count(f"[{prop}] = {getter},") == u.count(f"[{getter}] = {prop},") == 1, getter)
    for struct, fields in [
        ("battery_model_resp_msg", "char model[MAX_STR_LEN];"),
        ("battery_charger_resp_msg", "u32 value; u32 ret_code;"),
    ]:
        check(" ".join(declaration(mi, struct).split()) ==
              "struct pmic_glink_hdr hdr; u32 property_id; " + fields, struct)
    boot.sequence(" ".join(mi.split()), "case BC_BATTERY_STATUS_GET:",
                  "if (pst->model && len == sizeof(*model_resp_msg))",
                  "ack_set = true;", "break;", "validate_message(resp_msg, len)")
    boot.sequence(" ".join(linux.split()),
                  "struct qcom_battmgr_message { struct pmic_glink_hdr hdr; union {",
                  "struct { __le32 property; __le32 value; __le32 result; } intval;",
                  "struct { __le32 property; char model[BATTMGR_STRING_LEN]; } strval;",
                  "static void qcom_battmgr_sm8350_callback(",
                  "payload_len = len - sizeof(struct pmic_glink_hdr);",
                  "if (payload_len < sizeof(__le32)) {", "return; } switch (opcode) {",
                  "case BATTMGR_BAT_PROPERTY_GET:", "property = le32_to_cpu(resp->intval.property);",
                  "if (property == BATT_MODEL_NAME)",
                  "payload_len != sizeof(resp->strval)", "payload_len != sizeof(resp->intval)",
                  "case BATT_MODEL_NAME:", "case BATT_TTF_AVG:", "case BATT_TTE_AVG:")


def private(folder):
    sources = {k: boot.source(boot.read(folder, k), pin) for k, pin in SOURCES.items()}
    inspect(sources)
    for key, markers in [
        ("qti_battery_charger.c", ["BATT_CHG_FULL,", "[BATT_MODEL_NAME]", "MAX_STR_LEN",
                                   "len == sizeof(*model_resp_msg)", "u32"]),
        ("qcom_battmgr.c", ["BATT_TTF_AVG", "[POWER_SUPPLY_PROP_MODEL_NAME]",
                             "BATTMGR_STRING_LEN", "if (payload_len < sizeof(__le32))",
                             "sizeof(resp->strval)", "sizeof(resp->intval)"]),
    ]:
        for token in markers:
            reject(inspect, {**sources, key: sources[key].replace(token, "changed")})
    print("Four pinned text inputs, eleven altered-source rejections. Profile unresolved.")


PINS = {
    "matrix.c": "710fed689d91bf66f8a81d748654bf066a4038db2f485f5d5b93c5e60ee98bdf",
    "model.c": "cb688a748b2d77fe7607a8414426b9171027e712a673a315217b1b2e9936587a",
    "oracle": "81dc87ca1843cf4e61053bf2dc712957de8566c54dc2fb72f6f1c601f81396fe",
    "ELF": "1cdc2abcc030b3fcc99aea449042d3de561b582b51d63b580aa409b2bd25b454",
    "COFF": "120378d42d629938278f74699d071f04d6f5a0f6536a1313a16e2d32b0ca421f",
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
    for name in ("model.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/model", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("model.c", (work / "model.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 5688, "oracle count")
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
        run(host + flags + ["model.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "model.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("profile != 2", "profile != 3", 1),
        ("field < 1 || ", "", 1),
        (" || field > 5", "", 1),
        ("(profile != 1 && profile != 2) || ", "", 1),
        ("field < 1", "field < 2", 1),
        ("field > 5", "field > 4", 1),
        ("144u : 24u", "144u : 25u", 1),
        ("144u : 24u", "145u : 24u", 1),
        ("16u : 15u", "15u : 16u", 1),
        ("!= 32778", "< 32778", 1),
        ("p+4) != 1", "p+4) > 1", 1),
        ("p+8) != 48", "p+8) < 48", 1),
        ("!= property", "> property", 1),
        ("read_word(p+20)", "p[20]", 1),
        ("!p[16]", "!p[17]", 1),
        ("i < size", "i < size-1", 1),
        ("else if (ended)", "else if (ended > 1)", 1),
        ("return ended ?", "return !ended ?", 1),
    ]:
        with mutant(work / "model.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "model.c", "/Fomodel.obj"], work)
    obj = (work / "model.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "model.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "model.obj"], work)
    check(symbols.split() == ["venus_battery_shape"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
