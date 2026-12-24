"""Static Venus clock dependencies. No boot, device or firmware operations."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from . import boot, ufs
from .storage import HOST, PHY, SHARED, ROOT
from .reverse_review import mutant, run
from .ufs import cells, check

GCC = "/soc/qcom,gcc@100000"
RSC = "/soc/rsc@18200000/"
RPMH = RSC + "qcom,rpmhclk"
COFF = "1f6ac3e31cd220b89d9cca06ef91a28d6e3ba17cdccd6de25e881004d3f18065"
# Names and order from the board, provider indices from the Lahaina bindings.
CLOCKS = {
    HOST: [("core_clk", GCC, 160), ("bus_aggr_clk", GCC, 16), ("iface_clk", GCC, 159),
           ("core_clk_unipro", GCC, 175), ("core_clk_ice", GCC, 163), ("ref_clk", RPMH, 0),
           ("tx_lane0_sync_clk", GCC, 173), ("rx_lane0_sync_clk", GCC, 169),
           ("rx_lane1_sync_clk", GCC, 171)],
    PHY: [("ref_clk_src", RPMH, 0), ("ref_aux_clk", GCC, 166)],
    SHARED: [("km_clk_src", RPMH, 24)],
}
COMPAT = {GCC: b"qcom,lahaina-gcc\0syscon\0", RPMH: b"qcom,lahaina-rpmh-clk\0",
          HOST: b"qcom,ufshc\0", PHY: b"qcom,ufs-phy-qmp-v4-lahaina\0", SHARED: b"qcom,hwkm\0"}


def rail(label):
    return RSC + "rpmh-regulator-" + ("ldob" if label[0] == "l" else "smpb") + label[1:] + "/regulator-pm8350-" + label


SUPPLIES = {
    HOST: {"vdd-hba-supply": "/soc/qcom,gdsc@177004", "vcc-supply": rail("l7"),
           "vccq-supply": rail("l9"), "qcom,vddp-ref-clk-supply": rail("l9"),
           "qcom,vccq-parent-supply": rail("s12")},
    PHY: {"vdda-phy-supply": rail("l5"), "vdda-pll-supply": rail("l6")},
    SHARED: {},
}


def expected_rates(name):
    if name in ("core_clk", "core_clk_unipro", "core_clk_ice"):
        return 75000000, 300000000
    return 0, 0


def profile(tree):
    refs = ufs.index(tree)
    for path, compatible in COMPAT.items():
        check(tree[path]["compatible"] == compatible, "provider or consumer")
    for path in (HOST, PHY):
        check(tree[path]["status"] == b"ok\0", "consumer status")
    check(tree[HOST]["reset-names"] == b"rst\0", "reset name")
    for path, reset in [(HOST, (GCC, (25,))), (PHY, (HOST, (0,)))]:
        check(ufs.resolve(tree, refs, "resets", tree[path]["resets"]) == [reset], "reset path")
    result = bytearray()
    for path, clock_list in CLOCKS.items():
        node = tree[path]
        supplies = {}
        for key, value in node.items():
            if key.endswith("-supply"):
                handle, = cells(value)
                supplies[key] = refs.get(handle)
        check(supplies == SUPPLIES[path], "supply path")
        check(node["clock-names"] == b"".join(name.encode() + b"\0" for name, _, _ in clock_list),
              "clock names")
        clocks = ufs.resolve(tree, refs, "clocks", node["clocks"])
        check(len(clocks) == len(clock_list), "clock count")
        if path == HOST:
            rates = cells(node["freq-table-hz"])
            check(len(rates) == 2 * len(clocks), "frequency pair count")
        for i, (name, provider, index) in enumerate(clock_list):
            check(clocks[i] == (provider, (index,)), "clock provider or index")
            if path == HOST:
                pair = rates[2*i:2*i+2]
                check(pair == expected_rates(name), "frequency pair")
                result.extend(struct.pack(">4I", {GCC: 1, RPMH: 2}[provider], index, *pair))
    return bytes(result)


def fixture():
    tree = {p: {"compatible": c} for p, c in COMPAT.items()}
    for supplies in SUPPLIES.values():
        for path in supplies.values():
            tree.setdefault(path, {})
    for i, props in enumerate(tree.values(), 1):
        props["phandle"] = struct.pack(">I", i)

    def handle(p, index):
        return tree[p]["phandle"] + struct.pack(">I", index)

    for path in (GCC, RPMH):
        tree[path]["#clock-cells"] = struct.pack(">I", 1)
    for path in (GCC, HOST):
        tree[path]["#reset-cells"] = struct.pack(">I", 1)
    tree[HOST].update(status=b"ok\0", resets=handle(GCC, 25))
    tree[HOST]["reset-names"] = b"rst\0"
    tree[PHY].update(status=b"ok\0", resets=handle(HOST, 0))
    tree[HOST]["freq-table-hz"] = b"".join(struct.pack(">II", *expected_rates(name))
                                           for name, _, _ in CLOCKS[HOST])
    for path, rows in CLOCKS.items():
        tree[path]["clock-names"] = b"".join(name.encode() + b"\0" for name, _, _ in rows)
        tree[path]["clocks"] = b"".join(handle(provider, index) for _, provider, index in rows)
        tree[path].update({key: tree[target]["phandle"] for key, target in SUPPLIES[path].items()})
    return tree


def challenge():
    node = fixture()[HOST]
    for path, key, value in [
            (HOST, "clock-names", node["clock-names"][:-1]),
            (HOST, "clocks", node["clocks"][8:16] + node["clocks"][:8] + node["clocks"][16:]),
            (HOST, "clocks", node["clocks"][:-4]),
            (HOST, "freq-table-hz", node["freq-table-hz"][:-8]),
            (HOST, "freq-table-hz", bytes(72)),
            (HOST, "qcom,vddp-ref-clk-supply", node["vcc-supply"]),
            (PHY, "resets", node["resets"]),
            (SHARED, "clocks", node["clocks"][:8]),
            (GCC, "#clock-cells", bytes(4)),
            (RPMH, "compatible", b"unknown\0")]:
        tree = fixture()
        tree[path][key] = value
        try:
            profile(tree)
        except ValueError:
            continue
        raise RuntimeError("missed fault " + key)


def execute(work, profiles):
    for name in ("tools/ufs_clock.c", "tools/ufs_clock.h", "tests/ufs_clock_matrix.c", "tests/linux_start.S"):
        target = work / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    check(all(len(row) == 144 for row in profiles), "record length")
    data = ",".join("{" + ",".join(map(str, row)) + "}" for row in profiles)
    (work / "profiles.inc").write_text("static const uint8_t profiles[][144]={" + data + "};\n", encoding="ascii")
    sources = ["tools/ufs_clock.c", "tests/ufs_clock_matrix.c"]
    flags = ["-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]

    def test(rc):
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", *sources, "-o", "host"], work)
        run(["./host"], work, rc=rc)
        for i, name in enumerate(sources + ["tests/linux_start.S"]):
            opts = flags + ["-ffreestanding"] if i < 2 else []
            run(["clang", "--target=aarch64-linux-gnu", *opts, "-c", name, "-o", f"{i}.o"], work)
        run(["ld.lld", "-static", "-e", "_start", "0.o", "1.o", "2.o", "-o", "guest"], work)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256((work / "guest").read_bytes()).hexdigest()

    original = test(0)
    for before, after, code in [("size != 144", "size < 144", 3),
                                ("word(p + 4) != ids[i]", "(word(p + 4) & 255u) != ids[i]", 4),
                                ("300000000u", "300000001u", 2)]:
        with mutant(work / sources[0], before, after):
            test(code)
    check(test(0) == original, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Foclock.obj"], work)
    ufs.verify(boot.read(work, "clock.obj"), COFF)
    print("clock profiles", len(profiles), "guest", original, "COFF", COFF)


def audit(inputs=None):
    rows = [profile(fixture())]
    challenge()
    if inputs:
        samples, merged = inputs
        files = [(samples, "venus-android.dtb", ufs.PINS["venus-android.dtb"])]
        files.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
        for folder, name, pin in files:
            tree, = ufs.forest(ufs.verify(boot.read(folder, name), pin))
            rows.append(profile(tree))
    with TemporaryDirectory() as folder:
        execute(Path(folder), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    audit(parser.parse_args().private)
