"""Offline-only MiCode battery evidence and synthetic response matrix."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory

from . import boot, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import check

COFF = "ed12f811b952037a31294bf775c4345fde2a7911b82b0dbb91ea88b93e882438"
ROUTER = "/soc/qcom,pmic_glink"
CHARGER = ROUTER + "/qcom,battery_charger"
LOG = ROUTER + "_log"
CHANNEL = "qcom,pmic-glink-channel"


def endpoints(tree):
    router = tree[ROUTER]
    check({p for p, n in tree.items() if n.get("compatible") == b"qcom,pmic-glink\0"}
          == {ROUTER, LOG}, "channel inventory")
    check({p for p, n in tree.items() if n.get("compatible") == b"qcom,battery-charger\0"}
          == {CHARGER}, "battery client")
    check(all("status" not in tree[p] for p in (ROUTER, LOG, CHARGER)), "status drift")
    check(router[CHANNEL] == b"PMIC_RTR_ADSP_APPS\0" and
          tree[LOG][CHANNEL] == b"PMIC_LOGS_ADSP_APPS\0", "router versus log")
    check(router["qcom,subsys-name"] == b"adsp\0" and
          router["qcom,protection-domain"] == b"tms/servreg\0msm/adsp/charger_pd\0", "domain")


def dependencies(text):
    clean = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    for name, hid, deps, status in [
            ("PMBM", "QCOM1A2A", ["PMGK"], "0x0F"),
            ("PMGK", "QCOM1A8E", ["GLNK", "ABD"], "0x0B"),
            ("GLNK", "QCOM1A84", ["IPCC", "RPEN"], None),
            ("ABD", "QCOM0527", ["PEP0"], None)]:
        body, = re.findall(r"^        Device \(" + name + r"\)\s*\{(.*?)^        \}",
                           clean, re.M | re.S)
        body = " ".join(body.split())
        check(f'Name (_HID, "{hid}")' in body, "HID")
        count = "One" if len(deps) == 1 else "0x02"
        paths = ", ".join("\\_SB." + d for d in deps)
        check(f"Name (_DEP, Package ({count}) {{ {paths} }})" in body, "dependency")
        if status:
            check(f"Method (_STA, 0, NotSerialized) {{ Return ({status}) }}" in body, "status")
        if name == "PMBM":
            check("Name (RBUF, Buffer (0x02) { 0x79, 0x00 }) Return (RBUF)" in body, "end tag")


def private(samples, merged, work):
    def pinned(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])
    (work / "dsdt.aml").write_bytes(pinned("venus-dsdt.aml"))
    run(["iasl", "-d", "dsdt.aml"], work)
    text = boot.read(work, "dsdt.dsl").decode()
    dependencies(text)
    trees = [pinned("venus-android.dtb")]
    for i, pin in enumerate(boot.MERGED):
        trees.append(ufs.verify(boot.read(merged, f"m{i}.dtb"), pin))
    for data in trees:
        tree, = ufs.forest(data)
        endpoints(tree)
        for key, wrong in [(CHANNEL, tree[LOG][CHANNEL]), ("qcom,protection-domain", b""),
                           ("status", b"disabled\0")]:
            changed = {**tree, ROUTER: {**tree[ROUTER], key: wrong}}
            try:
                endpoints(changed)
            except ValueError:
                continue
            raise RuntimeError("missed DT drift " + key)
    for target in ("QCOM1A2A", "QCOM1A8E", r"\_SB.GLNK", r"\_SB.PMGK"):
        try:
            dependencies(text.replace(target, "UNKNOWN"))
        except ValueError:
            continue
        raise RuntimeError("missed DSDT drift " + target)
    print("four trees and DSDT matched, 16 injected faults rejected")


def expected(events, delay, frame):
    # Entire trace must describe one isolated, independently labelled observation.
    property_id = {(1, 2, 4): 4, (1, 3, 4): 13}.get(events)
    if property_id is None or delay not in range(1000):
        return -1
    prefix = bytes.fromhex("0a800000 01000000 30000000") + property_id.to_bytes(4, "little")
    if len(frame) != 24 or not frame.startswith(prefix) or not frame.endswith(bytes(4)):
        return -1
    return int.from_bytes(frame[16:20], "little")


def cases():
    for pending, prop in ((2, 4), (3, 13)):
        events = (1, pending, 4)
        frame = struct.pack("<6I", 32778, 1, 48, prop, 2500, 0)
        yield events, 1, frame
        for n in range(24):
            yield events, 1, frame[:n]
        yield events, 1, frame + b"\0"
        for bit in range(192):
            changed = bytearray(frame)
            changed[bit // 8] ^= 1 << (bit % 8)
            yield events, 1, bytes(changed)
        for value in (0, 1, 49, 50, 9999, 10000, 10001, 0x7fffffff, 0x80000000, 0xffffffff):
            yield events, 1, frame[:16] + struct.pack("<I", value) + frame[20:]
        for index in (0, 4, 12, 13, 14, 0xffffffff):
            yield events, 1, frame[:12] + struct.pack("<I", index) + frame[16:]
        for delay in (0, 999, 1000, 1001, 2**32, 2**64-1):
            yield events, delay, frame
        for path in product(range(9), repeat=3):
            yield path, 1, frame
        for path in [(), events[:1], events[:2], events + (4,), (1, pending, 7, 4),
                     (1, pending, pending, 4), (1, 255, 4), (1, pending, 255)]:
            yield path, 1, frame


def matrix(work):
    lines = []
    for events, delay, raw in cases():
        check(len(raw) <= 25 and len(events) <= 4 and 0 <= delay < 2**64, "fixture width")
        ids = ",".join(map(str, bytes(events))) or "0"
        data = ",".join(map(str, raw)) or "0"
        want = expected(events, delay, raw)
        lines.append(f"{{{{{ids}}},{{{data}}},{len(events)},{len(raw)},{delay}ULL,{want}LL}}")
    header = ("static const struct row {uint8_t events[4], frame[25]; size_t count, size; "
              "uint64_t delay; int64_t want;} rows[]={\n" + ",\n".join(lines) + "};\n")
    (work / "samples.inc").write_text(header, encoding="ascii")
    sources = ["tools/battery.c", "tests/battery_matrix.c"]
    for name in [*sources, "tools/battery.h", "tests/linux_start.S"]:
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
    for before, after, rc in [
            ("if (!events ||", "if (!events) return 0;\n    if (!events ||", 2),
            ("if (!events ||", "if (!frame) return 0;\n    if (!events ||", 2),
            ("count != 3", "count > 3", 5),
            ("size != 24", "size > 24", 6),
            ("count != 3", "count < 3", 3),
            ("size != 24", "size < 24", 3),
            ("delay_ms >= 1000", "delay_ms > 1000", 3),
            ("events[0] != VENUS_MICODE_ROUTER_UP", "events[0] == VENUS_LOG_CHANNEL", 3),
            ("events[2] != VENUS_INBOUND", "events[2] == VENUS_LINK_DOWN", 3),
            ("little_word(frame + 20) != 0", "little_word(frame + 20) == 1", 3),
            ("property = 13", "property = 12", 4),
            ("return little_word(frame + 16)", "return little_word(frame + 16) & 0x7fffffffu", 4)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fobattery.obj"], work)
    ufs.verify(boot.read(work, "battery.obj"), COFF)
    print("cases", len(lines), "ELF", restored, "COFF", COFF)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if args.private:
            private(*args.private, folder)
        matrix(folder)
