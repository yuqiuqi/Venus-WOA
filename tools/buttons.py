"""A11 offline ACPI0011 button associations. Never evaluate firmware methods."""
import argparse
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import boot, interfaces, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check

COLLECTION = (0, 1, 0, 1, 13)
# (usage page, usage) -> (PM01 identifier, wake declaration)
REFERENCE = {(1, 129): (7, 1), (12, 233): (198, 0), (12, 234): (6, 0)}


def oracle(values):
    if len(values) != 26 or tuple(values[:5]) != COLLECTION:
        return -1
    rows = [tuple(values[i:i+5]) for i in range(5, 20, 5)]
    pins = list(zip(values[20::2], values[21::2], strict=True))
    if (any((row[0], row[2]) != (1, 1) for row in rows)
            or sorted(row[1] for row in rows) != [0, 1, 2]
            or set(row[3:] for row in rows) != REFERENCE.keys()
            or len({p for p, _ in pins}) != 3
            or any(not 0 <= p <= 65535 or w not in (0, 1) for p, w in pins)):
        return -1
    linked = {r[3:]: pins[r[1]] for r in rows}
    return sum(2**i for i, usage in enumerate(REFERENCE) if linked[usage] != REFERENCE[usage])


def cases():
    orders = list(permutations(range(3)))
    for order, indices, lines, wake in product(orders, orders, orders, range(8)):
        row = list(COLLECTION)
        for i in order:
            row.extend((1, indices[i], 1, *list(REFERENCE)[i]))
        for j, line in enumerate(lines):
            row.extend((list(REFERENCE.values())[line][0], (wake >> j) & 1))
        yield row


def generate(work):
    values = list(cases())
    base = values[1]
    check(oracle(base) == 0, "anchor")
    for i in range(26):
        for v in (0, 1, 2, 3, 65535, 65536, 2**64-1):
            values.append(base[:i] + [v] + base[i+1:])
        for bit in range(64):
            values.append(base[:i] + [base[i] ^ (1 << bit)] + base[i+1:])
    for i in (5, 10, 15):
        for j in (5, 10, 15):
            if i != j:
                values.append(base[:i+3] + base[j+3:j+5] + base[i+5:])
    for i, j in ((20, 22), (20, 24), (22, 24)):
        values.append(base[:i] + [base[j]] + base[i+1:])
    rows = ["{{" + ",".join(f"{x}ULL" for x in v) + "}," + str(oracle(v)) + "}" for v in values]
    data = ("static const struct { uint64_t values[26]; int expected; } rows[] = {\n"
            + ",\n".join(rows) + "};\n").encode("ascii")
    (work / "buttons.inc").write_bytes(data)
    ufs.verify(data, "4a530af3f43acef86297b8bbcbe72f3e7dde5b950f5fc057bbd2841a2378fcbf")
    print("cases", len(rows), "input", sha256(data).hexdigest())


def projection(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    provider = interfaces.block(clean, "Device", "PM01")
    boot.sequence(provider, '"QCOM1A2D"', 'Name (_UID, One)', 'Name (_DEP,', r'\_SB.PMIC')
    node = interfaces.block(clean, "Device", "BTNS")
    boot.sequence(node, '"ACPI0011"', 'Method (_CRS,', 'Return (RBUF)', 'Name (_DSD, Package (0x02)',
                  'ToUUID ("fa6bd625-9ce8-470d-a2c7-b3ca36c4282e")', 'Package (0x04)')
    crs = interfaces.block(node, "Method", "_CRS, 0, NotSerialized")
    matches = re.findall(
        r'GpioInt \(Edge, ActiveBoth, (Exclusive(?:AndWake)?), (PullUp|PullDown), '
        r'0x0000, "\\\\_SB.PM01", 0x00, ResourceConsumer, , \) \{ (0x[0-9A-F]{4}) \}', crs)
    check(len(matches) == crs.count("GpioInt") == 3 and
          [m[1] for m in matches] == ["PullDown", "PullUp", "PullDown"], "resource profile")
    values = []
    groups = re.findall(r"Package \(0x05\) \{ ([^{}]+?) \}", node.split("Name (_DSD,")[1])
    check(len(groups) == 4, "packages")
    for group in groups:
        parts = group.split(", ")
        check(len(parts) == 5 and all(re.fullmatch("Zero|One|0x[0-9A-F]{2}", p) for p in parts),
              "integer fields")
        values.extend(int(p, 16) if p.startswith("0x") else int(p == "One") for p in parts)
    for kind, _, number in matches:
        values.extend((int(number, 16), int(kind.endswith("Wake"))))
    check(values == [0, 1, 0, 1, 13, 1, 0, 1, 1, 129, 1, 1, 1, 12, 233, 1, 2, 1, 12, 234,
                     7, 1, 198, 0, 6, 0] and oracle(values) == 0, "reference association")


BUS = "/soc/qcom,spmi@c440000"
PON = BUS + "/qcom,pmk8350@0/pon_hlos@1300"
UP = "/soc/gpio_keys/vol_up"


def check_tree(tree, debounce):
    bus = tree[BUS]
    check(bus["compatible"] == b"qcom,spmi-pmic-arb\0" and
          cells(bus["#interrupt-cells"]) == (4,) and bus["interrupt-controller"] == b"",
          "SPMI controller")
    pon = tree[PON]
    check(pon["compatible"] == b"qcom,qpnp-power-on\0" and
          all("interrupt-parent" not in tree[p] for p in (PON, PON.rsplit("/", 1)[0])) and
          "interrupts-extended" not in pon, "PON")
    names = pon["interrupt-names"].split(b"\0")
    irq = cells(pon["interrupts"])
    check(names == [b"kpdpwr", b"resin", b"kpdpwr-bark", b"kpdpwr-resin-bark", b""]
          and len(irq) == 16 and irq[:8] == (0, 19, 7, 3, 0, 19, 6, 3), "interrupts")
    for k, code in ((1, 116), (2, 114)):
        v = tree[PON + f"/qcom,pon_{k}"]
        check(cells(v["qcom,pon-type"]) == (k-1,) and cells(v["linux,code"]) == (code,),
              "key assignment")
    v = tree[UP]
    ref, pin, flags = cells(v["gpios"])
    path = BUS + "/qcom,pm8350@1/pinctrl@8800"
    check(ufs.index(tree).get(ref) == path and tree[path]["compatible"] == b"qcom,pm8350-gpio\0"
          and cells(tree[path]["#gpio-cells"]) == (2,) and (pin, flags) == (6, 1)
          and tree["/soc/gpio_keys"]["compatible"] == b"gpio-keys\0"
          and cells(v["linux,code"]) == (115,) and v.get("gpio-key,wakeup") == b""
          and cells(v["debounce-interval"]) == (debounce,), "volume up")


def private(samples, merged, work):
    def pinned(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])

    (work / "table.aml").write_bytes(pinned("venus-dsdt.aml"))
    run(["iasl", "-d", "table.aml"], work)
    text = boot.read(work, "table.dsl").decode()
    projection(text)
    for old, new in (("fa6bd625", "fa6bd626"), ("ExclusiveAndWake", "Exclusive"),
                     ("0x00C6", "0x0006"), ("0xE9", "0xEA"), ("ActiveBoth", "ActiveLow")):
        try:
            projection(text.replace(old, new))
        except ValueError:
            continue
        raise ValueError("ASL mutation survived")
    inputs = [pinned("venus-android.dtb")]
    inputs.extend(ufs.verify(boot.read(merged, f"m{i}.dtb"), digest)
                  for i, digest in enumerate(boot.MERGED))
    for i, data in enumerate(inputs):
        tree, = ufs.forest(data)
        delay = 32 if i else 15
        check_tree(tree, delay)
        for path, key, bad in ((PON, "interrupts", bytes(64)), (PON, "interrupt-parent", b""),
                               (PON + "/qcom,pon_1", "linux,code", bytes(4)),
                               (UP, "gpios", bytes(12)), (UP, "gpio-key,wakeup", bytes(4)),
                               (UP, "debounce-interval", (47-delay).to_bytes(4, "big"))):
            try:
                check_tree({**tree, path: dict(tree[path], **{key: bad})}, delay)
            except ValueError:
                continue
            raise ValueError("DT mutation survived")
    print("A11 static: PM01 7/198/6. Volume-up reference 15 ms, stock-derived 32 ms. Binding blocked.")


def matrix(work):
    generate(work)
    sources = ["tools/buttons.c", "tests/buttons_matrix.c"]
    for name in [*sources, "tools/buttons.h", "tests/linux_start.S"]:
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
            ("count != 26", "count < 26", 3), ("count != 26", "count > 26", 3),
            ("v[4] != 13", "v[4] < 13", 4), ("r[1] >= 3", "r[1] >= 2", 5),
            ("r[2] != v[1]", "r[2] < v[1]", 4), ("used & bit", "used & 0u", 4),
            ("roles & role", "roles & 0u", 4), ("pins[2] == pins[4]", "0", 4),
            ("pin > 65535", "pin >= 65535", 5), ("wake > 1", "wake > 2", 4),
            ("expected = 198", "expected = 6", 5), ("role == 1", "role == 2", 5),
            ("diff |=", "diff =", 5)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fobuttons.obj"], work)
    check(restored == "243453581435e730163d1aee97f224249c00c10f417e94cdfaeb852c339c3eeb",
          "guest drift")
    ufs.verify(boot.read(work, "buttons.obj"),
               "3d35cde9b32e80c25e2642ff8ff154553f0c1bcdeacef495b783add38f22ffe8")
    check("Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)" in
          run(["llvm-readobj", "--file-headers", "buttons.obj"], work), "machine")
    check(run(["llvm-nm", "--extern-only", "buttons.obj"], work).strip() ==
          "00000000 T venus_button_diff", "symbols")
    print("COFF", sha256(boot.read(work, "buttons.obj")).hexdigest(), "ELF", restored)
    print("Windows NOT_RUN, physical NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.private:
            private(*args.private, Path(tmp))
        matrix(Path(tmp))
