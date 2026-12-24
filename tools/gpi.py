"""Check selected Venus serial engine DT declarations without accessing a bus."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from . import boot, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import check

# Base, IRQ cell, DMA provider base, engine, selected protocol, endpoint.
PROFILES = [
    (0x984000, 602, 0x900000, 1, 1, "ir-spi@0", b"ir-spi\0", 0),
    (0x998000, 607, 0x900000, 6, 3, "aw8697_haptic@5A", b"awinic,aw8697_haptic\0", 90),
    (0xa8c000, 356, 0xa00000, 3, 1, "fts@0", b"st,spi\0", 0),
]


def expected(provider, engine, protocol):
    return b"".join(pack(">6I", provider, channel, engine, protocol, 64, 0)
                    for channel in (0, 1))


def oracle(data, provider, engine, protocol):
    return int(0 < provider < 0xffffffff and engine in {item[3] for item in PROFILES}
               and protocol in (1, 3) and data == expected(provider, engine, protocol))


def extract(tree):
    index = ufs.index(tree)
    rows = []
    for base, irq, dma, engine, selected, child, compatible, address in PROFILES:
        path = f"/soc/qcom,gpi-dma@{dma:x}"
        node = tree[path]
        provider, = ufs.cells(node["phandle"])
        check(index.get(provider) == path and node["compatible"] == b"qcom,gpi-dma\0"
              and node["status"] == b"ok\0" and ufs.cells(node["#dma-cells"]) == (5,)
              and ufs.cells(node["reg"])[0] == dma, "provider identity")
        for bus, protocol in (("spi", 1), ("i2c", 3)):
            controller = f"/soc/{bus}@{base:x}"
            host = tree[controller]
            active = protocol == selected
            check(host["status"] == (b"ok\0" if active else b"disabled\0")
                  and host["compatible"] == f"qcom,{bus}-geni\0".encode()
                  and ufs.cells(host["reg"]) == (base, 0x4000)
                  and ufs.cells(host["interrupts"]) == (0, irq, 4)
                  and host["dma-names"] == b"tx\0rx\0", "alias identity")
            if active:
                endpoint = tree[controller + "/" + child]
                check(endpoint["compatible"] == compatible and endpoint["status"] == b"ok\0"
                      and ufs.cells(endpoint["reg"]) == (address,), "endpoint")
            row = host["dmas"], provider, engine, protocol
            check(oracle(*row), "DMA pair")
            rows.append(row)
    return rows


def private(samples, merged):
    rows = []
    for n, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{n-1}.dtb") if n else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(ufs.verify(data, digest))
        rows.extend(extract(tree))
        for path, key, value in [
                ("/soc/i2c@984000", "status", b"ok\0"),
                ("/soc/spi@984000", "dma-names", b"rx\0tx\0"),
                ("/soc/spi@984000", "dmas", tree["/soc/i2c@984000"]["dmas"]),
                ("/soc/spi@984000/ir-spi@0", "reg", pack(">I", 1)),
                ("/soc/qcom,gpi-dma@900000", "#dma-cells", pack(">I", 4)),
                ("/soc/i2c@998000", "interrupts", pack(">3I", 0, 602, 4)),
                ("/soc/spi@a8c000", "dmas", tree["/soc/spi@984000"]["dmas"])]:
            bad = {**tree, path: {**tree[path], key: value}}
            try:
                extract(bad)
            except ValueError:
                continue
            raise ValueError("accepted altered tree")
    check(len(rows) == 24, "private profiles")
    return rows


def synthetic():
    for p, e, proto in product((1, 0, 0xffffffff, 0x80fedcba), (1, 3, 6, 0, 7, 2, 4, 5), (1, 3, 2)):
        data = expected(p, e, proto)
        yield data, p, e, proto
        if oracle(data, p, e, proto):
            yield data[24:] + data[:24], p, e, proto
            for bit in range(384):
                altered = bytearray(data)
                altered[bit // 8] ^= 1 << (bit % 8)
                yield altered, p, e, proto

    # Co-vary bytes and expectations. Isolated frame flips exercise only equality.
    values = sorted(set(range(256)) | {1 << b for b in range(8, 32)} | {0xfffffffe, 0xffffffff})
    for value in values:
        for fields in ((value, 1, 1), (1, value, 1), (1, 1, value)):
            yield expected(*fields), *fields


def generate(work, pairs):
    lines = []
    for data, p, e, proto in [*synthetic(), *pairs]:
        values = ",".join(map(str, data))
        lines.append("{{0," + values + ",0}," + f"{p}u,{e},{proto},{oracle(data,p,e,proto)}" + "}")
    content = ("static const struct { uint8_t data[50]; uint32_t provider, engine, protocol;"
               " int expected; } rows[] = {\n" + ",\n".join(lines) + "\n};\n").encode()
    (work / "gpi.inc").write_bytes(content)
    print(len(lines), "cases", sha256(content).hexdigest())



def matrix(work, pairs):
    generate(work, pairs)
    sources = ["tools/gpi.c", "tests/gpi_matrix.c"]
    for name in [*sources, "tools/gpi.h", "tests/linux_start.S"]:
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
            ("bytes != 48", "bytes < 48", 3), ("bytes != 48", "bytes > 48", 3),
            ("provider == 0", "provider == 0xabcdefu", 4), ("provider == UINT32_MAX", "provider == 0xabcdefu", 4),
            ("engine != 1 && engine != 3 && engine != 6", "engine < 1 || engine > 6", 4),
            ("protocol != 1 && protocol != 3", "protocol == 2", 4),
            ("engine != 6", "engine != 7", 5), ("protocol != 3", "protocol != 2", 5),
            ("channel < 2", "channel < 1", 4), ("<< 24", "<< 23", 5),
            ("cell(r) != provider", "cell(r) < provider", 4),
            ("cell(r + 4) !=", "cell(r + 4) <", 4),
            ("cell(r + 8) !=", "cell(r + 8) <", 4),
            ("cell(r + 12) !=", "cell(r + 12) <", 4),
            ("cell(r + 16) !=", "cell(r + 16) <", 4),
            ("cell(r + 20) != 0", "cell(r + 20) > 1", 4)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fogpi.obj"], work)
    expected_hash = ("61f87272e04c7ffb08a0bae70a1d924c9a10e9b5942a6b174b810c00c2311719" if pairs else
                     "bfd0be01cc03832dab26967c437f87cad77e9b7048779fbc4863295ca22c9dc7")
    check(restored == expected_hash, "guest drift")
    ufs.verify(boot.read(work, "gpi.obj"),
               "02a49bb9e2c6a29795d524c6d14b52dafa5d3891c2eb0f9e26f5c6f5f5cdcb1e")
    check("Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)" in
          run(["llvm-readobj", "--file-headers", "gpi.obj"], work), "machine")
    check(run(["llvm-nm", "--extern-only", "gpi.obj"], work).strip() ==
          "00000000 T venus_gpi_pair", "symbols")
    print("COFF", sha256(boot.read(work, "gpi.obj")).hexdigest(), "ELF", restored)
    print("Helper object only. WDK NOT_ATTEMPTED. Windows NOT_RUN. Physical NOT_TESTED.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp), private(*args.private) if args.private else [])
