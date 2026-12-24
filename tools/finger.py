"""Offline SPI resource conflicts and isolated finger-event projection."""
import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from . import boot, touch, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check

COFF = "10d34b13109202b815c0e751affa0b71be57906109a334ddeedab403d7a1187b"
BUS = "/soc/spi@a8c000"
ALT = "/soc/i2c@a8c000"
NODE = BUS + "/fts@0"


def resources(tree):
    refs = ufs.index(tree)
    bus, alt, node = (tree[p] for p in (BUS, ALT, NODE))
    check(bus["compatible"] == b"qcom,spi-geni\0" and bus["status"] == b"ok\0"
          and alt["compatible"] == b"qcom,i2c-geni\0" and alt["status"] == b"disabled\0"
          and all(bus[k] == alt[k] for k in ("reg", "interrupts", "clocks"))
          and cells(bus["reg"]) == (0xa8c000, 0x4000), "shared engine")
    check(all("interrupt-parent" not in tree[p] and "interrupts-extended" not in tree[p]
              for p in (BUS, ALT, "/soc"))
          and touch.target(refs, tree["/"]["interrupt-parent"]) == "/soc/interrupt-controller@17a00000"
          and cells(bus["interrupts"]) == (0, 356, 4), "engine interrupt")
    check(ufs.resolve(tree, refs, "clocks", bus["clocks"]) ==
          [("/soc/qcom,gcc@100000", (n,)) for n in (106, 128, 129)], "engine clocks")
    state = touch.target(refs, bus["pinctrl-0"])
    mux = tree[state + "/mux"]
    check(state == "/soc/pinctrl@f000000/qupv3_se11_spi_pins/qupv3_se11_spi_active"
          and mux["function"] == b"qup11\0"
          and mux["pins"] == b"gpio48\0gpio49\0gpio50\0gpio51\0", "active mux")
    check(cells(bus["spi-max-frequency"]) == (50000000,)
          and cells(node["spi-max-frequency"]) == (7000000,)
          and cells(node["fts,irq-flags"]) == (0x2008,)
          and not {"fts,swap-x", "fts,swap-y"}.intersection(node), "child profile")


def private(samples, merged, work):
    def pinned(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])

    (work / "dsdt.aml").write_bytes(pinned("venus-dsdt.aml"))
    run(["iasl", "-d", "dsdt.aml"], work)
    touch.asl(boot.read(work, "dsdt.dsl").decode())
    inputs = [pinned("venus-android.dtb")]
    inputs.extend(ufs.verify(boot.read(merged, f"m{i}.dtb"), pin)
                  for i, pin in enumerate(boot.MERGED))
    for i, data in enumerate(inputs):
        touch.compare(data)
        tree, = ufs.forest(data)
        resources(tree)
        state = touch.target(ufs.index(tree), tree[BUS]["pinctrl-0"])
        faults = [(ALT, "status", b"ok\0"), (ALT, "reg", bytes(8)),
                  (ALT, "clocks", b""), (ALT, "interrupts", bytes(12)),
                  (BUS, "interrupts-extended", b""), (BUS, "interrupt-parent", b""),
                  (state + "/mux", "function", b"qup10\0"),
                  (state + "/mux", "pins", b"gpio48\0"),
                  (BUS, "spi-max-frequency", (7000000).to_bytes(4, "big")),
                  (NODE, "spi-max-frequency", (12000000).to_bytes(4, "big")),
                  (NODE, "fts,irq-flags", bytes(4)),
                  (NODE, "fts,swap-x", b""), (NODE, "fts,swap-y", b"")]
        for path, key, value in faults:
            try:
                resources({**tree, path: {**tree[path], key: value}})
            except ValueError:
                continue
            raise AssertionError(f"accepted {path} {key}")
        print("tree", i, "rejected", len(faults), "ACPI bus agreement false")


def expected(data):
    kind = {**dict.fromkeys(range(16, 32), 1), **dict.fromkeys(range(32, 48), 2)}.get(data[0])
    ids = list(range(1, 161, 16))
    y, x = divmod(int.from_bytes(data[2:5], "little"), 4096)
    if not kind or data[1] not in ids or x >= 1440 or y >= 3200:
        return -1
    return int.from_bytes(b"".join(n.to_bytes(2, "big")
                                   for n in (kind, ids.index(data[1]), x, y)), "big")


def samples():
    for tag, slot, x, y in [(19, 0, 0, 0), (35, 9, 1439, 3199), (19, 5, 0x345, 0x678)]:
        seed = bytes([tag, 16 * slot + 1]) + (4096 * y + x).to_bytes(3, "little") + bytes(3)
        yield seed
        for i in range(8):
            for v in range(256):
                yield seed[:i] + bytes([v]) + seed[i+1:]
    for x, y in [(1440, 0), (0, 3200), (4095, 4095)]:
        yield bytes([19, 1]) + (4096 * y + x).to_bytes(3, "little") + bytes(3)


def matrix(work):
    check(expected(bytes.fromhex("13 51 45 83 67 00 00 00")) == 0x0001000503450678, "anchor")
    lines = ["{{" + ",".join(map(str, row)) + "}," + str(expected(row)) + "LL}" for row in samples()]
    header = ("static const struct row {uint8_t data[9]; int64_t want;} rows[]={\n"
              + ",\n".join(lines) + "};\n")
    print("input", sha256(header.encode("ascii")).hexdigest())
    (work / "samples.inc").write_bytes(header.encode("ascii"))
    sources = ["tools/finger.c", "tests/finger_matrix.c"]
    for name in [*sources, "tools/finger.h", "tests/linux_start.S"]:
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
            ("size != 8", "size > 8", 5), ("size != 8", "size < 8", 5),
            ("kind != 2", "kind != 2 && kind != 3", 3),
            ("kind != 1", "kind != 0", 4), ("slot >= 10", "slot > 10", 3),
            ("slot >= 10", "slot >= 9", 4), ("& 15) != 1", "& 7) != 1", 3),
            ("x >= 1440", "x >= 1439", 4), ("x >= 1440", "x > 1440", 3),
            ("y >= 3200", "y >= 3199", 4), ("y >= 3200", "y > 3200", 3),
            ("data[3] & 15", "data[3] & 3", 4), ("data[3] >> 4", "data[3] >> 5", 4),
            ("slot << 32", "slot << 31", 4)]:
        check(before != after, "no-op mutant")
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fofinger.obj"], work)
    ufs.verify(boot.read(work, "finger.obj"), COFF)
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
