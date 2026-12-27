"""P06/P07. Compare two thermal status observations without choosing hardware."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def generate(work):
    probe = boot.read(ROOT / "platform_checks/zones", "pair.asl")
    verify(probe, "1d0eaf1e7756f2030c8560ad5b1df8677cef3d2661b3c4fa9a44dddd88486a8b")
    (work / "pair.asl").write_bytes(probe)
    run(["iasl", "pair.asl"], work)
    verify(boot.read(work, "pair.aml"),
           "9c79ce2055e445ce165219f6e406bab7adfe2bf5cc687137338db2a611ff9dfd")
    flags = (0, 15, 1, 7, 8, 14, 16, 255, 271, 0xffffffff)
    values = (0, 1, 2, 3, 4, 5, 258, 260, 0xffffffff)
    rows = []
    for name in ("MTP08350", "QRD08350", "QRD08351", "qrd08350"):
        cmd = ";".join(f'execute MASK "{name}" 0x{v:X}' for v in values)
        report = run(["acpiexec", "-b", cmd, "pair.aml"], work)
        observed = [int(v, 16) for v in re.findall(r"\[Integer\] = ([0-9A-Fa-f]+)", report)]
        expected = [2, 2, 3, 2, 1, 2, 2, 2, 2] if name == "QRD08350" else [2]*9
        check(observed == expected and "ACPI: No outstanding allocations" in report, "synthetic AML")
        for sub, mask in zip(values, observed, strict=True):
            # Default to rejection. Populate only the exact predicted status pair.
            matrix = [[-1]*len(flags) for _ in flags]
            if name in ("MTP08350", "QRD08350"):
                matrix[mask & 1][mask >> 1] = {1: 59, 2: 38, 3: -2}[mask]
            cells = ",".join("{" + ",".join(map(str, row)) + "}" for row in matrix)
            rows.append('{"%s",%du,{%s}},' % (name, sub, cells))
    check(len(rows) == 36 and flags[:2] == (0, 15), "matrix")
    (work / "cases.inc").write_text(
        "static const uint32_t flags[] = {" + ",".join(map(str, flags)) + "};\n"
        "static const struct { char name[9]; uint32_t subtype; int expected[10][10]; } rows[] = {\n"
        + "\n".join(rows) + "\n};\n")
    print("36 synthetic AML results, 3600 comparisons per Linux target plus 12 input guards")


def defaults(raw):
    check(raw[45:60] == b"\x08PSUB\x0dMTP08350\0" and
          raw[226:236] == b"\x08PLST\x0c" + b"\xff"*4, "reference defaults")


def updater(text):
    check(text.count("UINT32 PLST = PlatformInfo.subtype;") == 1 and
          text.count("UpdateNameAslCode(SIGNATURE_32('P', 'L', 'S', 'T'), &PLST, 4);") == 1
          and "'P', 'S', 'U', 'B'" not in text, "direct updater signature")


def declaration(zone, body):
    # Pin complete, normalized blocks, including condition grouping and branch order.
    digest, dependencies, targets, tests, returns = {
        "TZ59": ("ba71b67d636de48544ab20dc72756ccebc10553f2b71753d9ca4ae85af377ec0",
                 ["MBS2", "ADC1"], ["MBS2"], ["04", "02"], ["0x0F", "Zero"]),
        "TZ38": ("a933005c48493d44bc6bea54c0a027180f0d9eb3e8804b51851fc5ffd8e5a83f",
                 ["PEP0", "ADC1"], ["WLTM", "MSKN"], ["04"], ["Zero", "0x0F"])
    }[zone]
    check('Name (_HID, "QCOM1A64") Name (_UID, Zero)' in body, "identity")
    for field, expected in (("_DEP", dependencies), ("_TZD", targets)):
        package = body.partition(field)[2].partition("{ ")[2]
        if field == "_DEP":
            package = package.partition("{ ")[2]
        check(package.partition(" }")[0].split(", ") ==
              ["\\_SB." + name for name in expected], field)
    status = body.partition("Method (_STA, 0, NotSerialized)")[2]
    check(re.findall(r'\\_SB\.PLST == 0x(\w+)', status) == tests and
          re.findall(r'\\_SB\.PSUB == "(\w+)"', status) == ["QRD08350"]*len(tests) and
          re.findall(r"Return \((\w+)\)", status) == returns, "status")
    verify(body.encode(), digest)


def private(samples, sources):
    check(boot.trace(sources)["checked_blobs"] == 18, "boot trace")
    lib = boot.source(boot.read(sources, "lib"), "1c35cb5f33b599592a1e23e788e0735bdcc96192")
    updater(lib)
    reject(updater, lib.replace("&PLST, 4", "&PLST, 2"))
    reject(updater, lib + "\n'P', 'S', 'U', 'B'")
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    defaults(raw)
    for offset in (51, 232):
        changed = bytearray(raw)
        changed[offset] ^= 1
        reject(defaults, changed)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    check(clean.count('"QCOM1A64"') == 2, "identifier occurrences")
    for zone in ("TZ59", "TZ38"):
        body = interfaces.block(clean, "ThermalZone", zone)
        declaration(zone, body)
        for token in ("_UID, Zero", "ADC1", "_TZD", "QRD08350", "0x04", "0x0F", "&&"):
            reject(lambda b: declaration(zone, b), body.replace(token, "unknown"))
    print("Two pinned zone predicates, defaults and updater, 18 rejected changes")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("zones.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/zones", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["zones.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "zones.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("length != 8", "length < 8", 1),
        ("i < 8", "i < 7", 2),
        ("!mtp && !qrd", "!mtp && qrd", 2),
        ("subtype == 2", "(subtype & 255) == 2", 3),
        ("subtype == 4", "(subtype & 255) == 4", 3),
        ("exclusive = qrd &&", "exclusive = mtp &&", 3),
        ("sta59 !=", "(sta59 & 15) !=", 3),
        ("sta38 !=", "(sta38 & 15) !=", 3),
        ("return -2", "return 59", 3),
        ("? 59 : 38", "? 38 : 59", 3),
    ]:
        with mutant(work / "zones.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "bdd90a33587ffc8b64c19a2aa0b1159dbc25ec8cc60acb10d916d09fa0cf88e3")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "zones.c", "/Fozones.obj"], work)
    obj = (work / "zones.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "zones.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "zones.obj"], work)
    check(symbols.split() == ["venus_zone_pair"], "exports")
    verify(obj, "ba5a91f872cf66f581a1ffa1c1a023b5f0aaf689616dafd8b19c481873cc67d8")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
