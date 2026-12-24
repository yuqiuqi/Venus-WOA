"""Passive DSC command timing comparison for pinned Venus inputs."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from . import boot, touch, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import check

COFF = "ba595e66ebef4273dbcf8fa4fde4ca11641621b06155e23f9a6bedfd1b03a8a8"
PANEL = "/soc/qcom,mdss_mdp@ae00000/qcom,mdss_dsi_k2_38_08_0a_dsc_cmd"
ROOT_TIMING = PANEL + "/qcom,mdss-dsi-display-timings/"
DSI = "qcom,mdss-dsi-"
DSC = "qcom,mdss-dsc-"
MODES = {"timing@0": (1440, 3200, 720, 50, 2, 8, 4, 120, 1360000000),
         "timing@1": (1440, 3200, 720, 50, 2, 8, 4, 60, 1360000000)}


def expected(row):
    width, height, sw, sh, group, bits, lanes, hz, clock = row
    if (min(row) <= 0 or max(width, height) >= 2**16 or hz >= 241 or
            bits != 8 or lanes not in (1, 2, 4) or group not in (1, 2) or
            width % (sw * group) or height % sh):
        return -1
    packets = width // (group * sw)
    frame_bytes = packets * group * (sw + 7) * height
    demand = frame_bytes * hz * 8
    capacity = lanes * clock
    if demand > capacity:
        return -1
    return divmod(1000000, hz)[0] * demand // capacity or -1


def word(n):
    return n.to_bytes(4, "big")


def profile(tree):
    base = tree[PANEL]
    flags = {DSI + f"lane-{n}-state" for n in range(4)}
    check({k for k in base if k.startswith(DSI + "lane-") and k.endswith("-state")} == flags
          and all(base[k] == b"" for k in flags) and "qcom,panel-cphy-mode" not in base
          and base[DSI + "lane-map"] == b"lane_map_0123\0"
          and base[DSI + "panel-type"] == b"dsi_cmd_mode\0"
          and base[DSI + "bpp"] == word(30), "panel host")
    children = [p[len(ROOT_TIMING):] for p in tree
                if p.startswith(ROOT_TIMING) and "/" not in p[len(ROOT_TIMING):]]
    check(set(children) == set(MODES), "mode names")
    for name in children:
        props = tree[ROOT_TIMING + name]
        check(props["qcom,compression-mode"] == b"dsc\0" and props[DSI + "cmd-mode"] == b""
              and props[DSC + "bit-per-component"] == word(10)
              and props["qcom,display-topology"] == word(2) * 2 + word(1)
              and props["qcom,default-topology-index"] == word(0), "DSC metadata")
        keys = [DSI + "panel-width", DSI + "panel-height", DSC + "slice-width",
                DSC + "slice-height", DSC + "slice-per-pkt", DSC + "bit-per-pixel",
                DSI + "panel-framerate", DSI + "panel-clockrate"]
        check([props[k] for k in keys] == [word(n) for i, n in enumerate(MODES[name]) if i != 6]
              and len(flags) == MODES[name][6], "mode fields")
    return children


def private(samples, merged):
    inputs = [(samples, "venus-android.dtb", ufs.PINS["venus-android.dtb"])]
    inputs.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
    mode = ROOT_TIMING + "timing@0"
    for index, (folder, name, pin) in enumerate(inputs):
        data = ufs.verify(boot.read(folder, name), pin)
        check(touch.compare(data)["panel"] == PANEL, "linked panel")
        tree, = ufs.forest(data)
        order = profile(tree)
        check(order == (list(reversed(MODES)) if index else list(MODES)), "source order")
        faults = [{**tree, ROOT_TIMING + "extra": {}}, {k: v for k, v in tree.items() if k != mode}]
        for node, key, value in [
                (PANEL, "qcom,panel-cphy-mode", b""), (PANEL, DSI + "lane-3-state", word(0)),
                (PANEL, DSI + "lane-4-state", b""), (PANEL, DSI + "bpp", word(8)),
                (mode, DSC + "bit-per-pixel", word(30)), (mode, DSC + "slice-width", word(721)),
                (mode, DSI + "panel-framerate", word(60)), (mode, DSI + "panel-clockrate", b""),
                (mode, "qcom,display-topology", word(1)), (mode, "qcom,compression-mode", b"")]:
            faults.append({**tree, node: {**tree[node], key: value}})
        for fault in faults:
            try:
                profile(fault)
            except ValueError:
                continue
            raise AssertionError("accepted profile drift")
        print(name, order, "rejected", len(faults))


def matrix(work):
    rows = list(MODES.values())
    for row in MODES.values():
        check(expected(row) == 6842, "anchor")
        for i in range(9):
            for value in [0, 1, 2, 3, 4, 65535, 65536, 0xffffffff,
                          *(row[i] ^ (1 << bit) for bit in range(32))]:
                rows.append(row[:i] + (value,) + row[i+1:])
    for lanes, hz, offset in product((1, 2, 4), (1, 59, 60, 120, 240, 241), (-1, 0, 1)):
        rows.append((1440, 100, 720, 50, 2, 8, lanes, hz, 11632 * 100 * hz // lanes + offset))
    for d in (65535, 65536):
        rows.extend([(d, 1, 1, 1, 1, 8, 1, 1, 100000000),
                     (1, d, 1, 1, 1, 8, 1, 1, 100000000)])
    rows.extend([(3, 1, 1, 1, 3, 8, 1, 60, 20000),
                 (65535, 65535, 1, 1, 1, 8, 1, 240, 0xffffffff),
                 (1, 1, 1, 1, 1, 8, 4, 1, 0xffffffff),
                 (3, 1, 1, 1, 2, 8, 1, 60, 20000)])
    lines = ["{{" + ",".join(map(str, row)) + "}," + str(expected(row)) + "}" for row in rows]
    header = ("static const struct row {uint32_t fields[10]; int64_t want;} rows[]={\n"
              + ",\n".join(lines) + "};\n")
    print("input", sha256(header.encode("ascii")).hexdigest())
    (work / "samples.inc").write_bytes(header.encode("ascii"))
    sources = ["tools/panel.c", "tests/panel_matrix.c"]
    for name in [*sources, "tools/panel.h", "tests/linux_start.S"]:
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
            ("words != 9", "words > 9", 5), ("words != 9", "words < 9", 5),
            ("width > 65535 || ", "", 3), ("height > 65535 ||", "", 3),
            ("group != 2", "group != 2 && group != 3", 3),
            ("height % sh", "height % 1", 3), ("(width / sw) % group", "0", 3),
            ("hz > 240", "hz > 241", 3), ("bpp != 8", "bpp == 0", 3),
            ("+ 56", "+ 40", 4), ("minimum > clock", "minimum >= clock", 4),
            ("minimum > clock", "minimum == 0", 3), ("1000000 / hz", "999999 / hz", 4),
            ("us ? (int64_t)us : -1", "(int64_t)us", 3)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fopanel.obj"], work)
    ufs.verify(boot.read(work, "panel.obj"), COFF)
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
