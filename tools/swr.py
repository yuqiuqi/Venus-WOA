"""Static WCD938x SoundWire map comparison and isolated TX join tests."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from . import boot, interfaces, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check

COFF = "fa12624e068d4700e1244cef0f3c20c115237a2ad00222644741c255ab0aa761"
MASTER = "qcom,swr-port-mapping"


def shape(side):
    # Groups are indexed by codec port. The third TX group shares one bit.
    if side == "tx":
        groups = ((18, 19), (20, 21), (22, 23, 24, 25), (26, 27, 28, 29))
        lanes = (range(34, 38), range(38, 42), range(42, 46))
    else:
        check(side == "rx", "direction")
        groups = ((9, 10), (13,), (11, 12), (14,), (15, 16))
        lanes = (*groups, (33,))
    master = {key: (p, key, 2**i) for p, group in enumerate(lanes, 1)
              for i, key in enumerate(group)}
    selectors = {}
    codec = {}
    for p, group in enumerate(groups):
        for i, key in enumerate(group):
            selectors[key] = len(selectors)
            target = list(master)[selectors[key]] if side == "tx" else key
            codec[key] = (p, key, 2**i, 0, target)
    if side == "tx":
        selectors[17] = selectors[24]
        port, _, mask, rate, target = codec[24]
        codec[17] = (port, 17, mask, rate, target)
    return codec, master, selectors


def table(raw, width, wanted):
    check(len(raw) == 4 * width * len(wanted), "table size")
    rows = list(struct.iter_unpack(">" + "I"*width, raw))
    check(rows == sorted(rows, key=lambda r: r[0]), "port order")
    check(len({r[1] for r in rows}) == len(rows), "duplicate type")
    actual = {r[1]: r for r in rows}
    check(actual == wanted, "profile")
    return actual


def inspect(tree, side, slave, codec_path):
    parent = tree[slave.rsplit("/", 1)[0]]
    tx = side == "tx"
    check(parent["compatible"] == b"qcom,swr-mstr\0"
          and cells(parent["#address-cells"]) == (2,) and cells(parent["#size-cells"]) == (0,)
          and cells(parent["qcom,swr_master_id"]) == ((3,) if tx else (2,))
          and cells(parent["qcom,swr-num-ports"]) == ((3,) if tx else (6,))
          and cells(tree[slave]["reg"]) == (13, 0x1170223 if tx else 0x1170224)
          and all(n.get("status", b"okay\0") in (b"okay\0", b"ok\0")
                  for n in (tree[codec_path], parent, tree[slave])), "endpoint")
    codec, master, _ = shape(side)
    left = table(tree[codec_path][f"qcom,{side}_swr_ch_map"], 5, codec)
    right = table(parent[MASTER], 3, master)
    joins = {k: row + right[row[-1]] for k, row in left.items()}
    unused = set(right) - {row[-1] for row in left.values()}
    check(unused == (set() if tx else {33}), "unreferenced master type")
    return joins


def private(samples, merged):
    name = "venus-android.dtb"
    inputs = [(samples, name, ufs.PINS[name])]
    inputs.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
    for root, name, pin in inputs:
        tree, = ufs.forest(ufs.verify(boot.read(root, name), pin))
        audio = interfaces.audio(tree, ufs.index(tree))
        codec = audio["codec_links"]["wcd938x_codec"]
        for side, slave in zip(("tx", "rx"), audio["swr"], strict=True):
            joins = inspect(tree, side, slave, codec)
            parent = slave.rsplit("/", 1)[0]
            key = f"qcom,{side}_swr_ch_map"
            a, b = tree[codec][key], tree[parent][MASTER]
            faults = [(slave, "reg", bytes(8)), (slave, "status", b"disabled\0"),
                      (parent, "qcom,swr_master_id", bytes(4)),
                      (parent, MASTER, b[:-1]), (parent, MASTER, b + b[:12]),
                      (parent, MASTER, b[:12] + b[:12] + b[24:]),
                      (parent, MASTER, b[-12:] + b[:-12]),
                      (codec, key, a[1:]), (codec, key, a + bytes(4)),
                      (codec, key, a[:20] + a[:20] + a[40:]),
                      (codec, key, a[-20:] + a[:-20]),
                      (codec, key, a[:-1] + bytes([a[-1] ^ 1]))]
            for path, field, value in faults:
                try:
                    inspect({**tree, path: {**tree[path], field: value}}, side, slave, codec)
                except ValueError:
                    continue
                raise AssertionError(f"accepted {field}")
            print(name, side, "joins", len(joins), "rejected", len(faults))


def matrix(work):
    codec, master, selectors = shape("tx")
    lookup = {struct.pack(">8I", *row, *master[row[-1]]): selectors[k]
              for k, row in codec.items()}
    check(len(lookup) == 13 and selectors[17] == selectors[24] == 6, "shared selector")
    samples = list(lookup)
    for data in lookup:
        for bit in range(256):
            samples.append((int.from_bytes(data, "big") ^ (1 << bit)).to_bytes(32, "big"))
        for right in master.values():
            samples.append(data[:20] + struct.pack(">3I", *right))
    samples.extend([bytes(32), bytes([255])*32])
    samples.append(struct.pack(">8I", 4, 30, 1, 0, 46, 4, 46, 1))
    lines = ["{{" + ",".join(map(str, row)) + "}," + str(lookup.get(row, -1)) + "}" for row in samples]
    header = ("static const struct row {uint8_t data[33]; int want;} rows[]={\n"
              + ",\n".join(lines) + "};\n")
    print("input", sha256(header.encode("ascii")).hexdigest())
    (work / "samples.inc").write_bytes(header.encode("ascii"))
    sources = ["tools/swr.c", "tests/swr_matrix.c"]
    for name in [*sources, "tools/swr.h", "tests/linux_start.S"]:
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
            ("size != 32", "size > 32", 5), ("size != 32", "size < 32", 5),
            ("type > 29", "type > 30", 3), ("i < 32", "i < 28", 3), ("data[i] || ", "", 3),
            ("type == 17 ? 6", "type == 17 ? 5", 4),
            ("data[15] != 0", "data[15] > 1", 3),
            ("data[3] != port", "(data[3] & 3u) != port", 3),
            ("data[11] !=", "(data[11] & 15u) !=", 3),
            ("data[19] != 34 + index", "data[19] != 35 + index", 4),
            ("data[23] !=", "(data[23] & 3u) !=", 3),
            ("data[27] != data[19]", "data[27] == 0", 3),
            ("data[31] !=", "(data[31] & 15u) !=", 3),
            ("return (int)index", "return (int)index + 1", 4)]:
        check(before != after, "no-op mutant")
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Foswr.obj"], work)
    ufs.verify(boot.read(work, "swr.obj"), COFF)
    print("cases", len(lines), "ELF", restored, "COFF", COFF)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if args.private:
            private(*args.private)
        matrix(folder)
