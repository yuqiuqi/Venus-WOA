"""Offline primary DSI resource comparison, no hardware or firmware execution."""
import argparse
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import platform
import random
from tempfile import TemporaryDirectory

from contracts.video.replay import GIC, declarations, reject
from platform_checks import selection as sel
from tools import boot, panel, profile, touch, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify


ACPI = (0xae00000, 0x200000)
SDE = (0xae00000, 0x84000)
BANK = (0xae94000, 0x400, 0xaf08000, 4, 0xae36000, 0x300,
        0xae94400, 0x800, 0xae94900, 0x27c, 0xaf03000, 8, 0xae94200, 0x100)


def expected(row):
    # Inclusive endpoints and unordered pairs, independent of the C loop.
    spans = [(a, a+n-1) for a, n in zip(row[::2], row[1::2], strict=True)]
    if any(b < a or b >= 2**32 for a, b in spans):
        return -1
    (start, end), *regions = spans
    flags = [start <= a and b <= end for a, b in regions]
    flags.extend(max(a, c) <= min(b, d) for (a, b), (c, d) in combinations(regions, 2))
    return sum(2**i for i, value in enumerate(flags) if value)


def emit():
    rows = [ACPI+BANK, SDE+BANK, (2**32-1, 1)*8, (0, 1)*8]
    for row in rows.copy():
        for i in range(16):
            for bit in range(32):
                rows.append(row[:i]+(row[i] ^ (1 << bit),)+row[i+1:])
    rng = random.Random(8350)
    for _ in range(2048):
        row = tuple(rng.randrange(64) for _ in range(16))
        rows.append(row)
    for row in rows:
        yield "{{" + ",".join(map(str, row)) + "}," + str(expected(row)) + "},\n"


def route(tree):
    refs = ufs.index(tree)
    host, mdp, soc = tree[sel.HOST], tree[sel.MDP], tree["/soc"]
    check(host["label"] == b"primary\0" and touch.target(refs, host["qcom,mdp"]) == sel.MDP,
          "primary MDP")
    check(cells(tree["/"]["#address-cells"]) == (2,) and
          cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,) and
          cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "bus")
    check(cells(mdp["reg"])[:2] == SDE and mdp["interrupt-controller"] == b"" and
          cells(mdp["#interrupt-cells"]) == (1,) and cells(mdp["interrupts"]) == (0, 83, 4)
          and "interrupt-parent" not in soc and "interrupt-parent" not in mdp
          and "interrupts-extended" not in mdp and "interrupt-map" not in mdp
          and touch.target(refs, tree["/"]["interrupt-parent"]) == GIC
          and cells(tree[GIC]["#interrupt-cells"]) == (3,)
          and tree[GIC]["compatible"] == b"arm,gic-v3\0", "IRQ domain")
    result = []
    for kind, compat, names, bases in [
        ("ctrl", "qcom,dsi-ctrl-hw-v2.5", ("dsi_ctrl", "disp_cc_base", "mdp_intf_base"),
         ("ae94000", "ae96000")),
        ("phy", "qcom,dsi-phy-v4.2", ("dsi_phy", "pll_base", "gdsc_base", "dyn_refresh_base"),
         ("ae94900", "ae96900")),
    ]:
        key = "qcom,dsi-"+kind
        handles = cells(host[key])
        paths = [f"/soc/qcom,mdss_dsi_{kind}{i}@{base}" for i, base in enumerate(bases)]
        check([refs.get(h) for h in handles] == paths, "host array")
        for node in (panel.PANEL, sel.SIM):
            index, = cells(tree[node][key+"-num"])
            check(index == 0, "panel selector")
        obj = tree[refs[handles[0]]]
        check("status" not in obj and ufs.string(obj["compatible"]) == compat
              and cells(obj["cell-index"]) == (0,), "endpoint")
        check(obj["reg-names"] == ("\0".join(names)+"\0").encode(), "range names")
        regs = cells(obj["reg"])
        check(len(regs) == 2*len(names), "range count")
        result.extend(regs)
        if kind == "ctrl":
            check(touch.target(refs, obj["interrupt-parent"]) == sel.MDP
                  and "interrupts-extended" not in obj
                  and cells(obj["interrupts"]) == (4, 0), "local interrupt")
    check(tuple(result) == BANK, "resource drift")
    return tuple(result)


def private(samples, merged):
    name = "venus-dsdt.aml"
    data = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    declarations(text)
    regions = profile.asl(text)
    check(regions[1] == ACPI, "GPU0 display window")
    inputs = [(samples, "venus-android.dtb", ufs.PINS["venus-android.dtb"])]
    inputs.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
    for folder, name, pin in inputs:
        blob = verify(boot.read(folder, name), pin)
        profile.compare(blob, regions)
        tree, = ufs.forest(blob)
        sel.compare(tree)
        bank = route(tree)
        ctrl = "/soc/qcom,mdss_dsi_ctrl0@ae94000"
        phy = "/soc/qcom,mdss_dsi_phy0@ae94900"
        faults = [(node, "qcom,dsi-"+kind+"-num", panel.word(1))
                  for node in (sel.SIM, panel.PANEL) for kind in ("ctrl", "phy")]
        for key in ("qcom,dsi-ctrl", "qcom,dsi-phy"):
            pair = tree[sel.HOST][key]
            faults.extend([(sel.HOST, key, pair[4:]+pair[:4]), (sel.HOST, key, pair[:4])])
        faults.extend([(sel.MDP, "#interrupt-cells", panel.word(2)),
                       (ctrl, "interrupts", panel.word(4)), (ctrl, "interrupts-extended", b""),
                       (ctrl, "interrupt-parent", tree["/"]["interrupt-parent"]),
                       (phy, "cell-index", panel.word(1)), (phy, "reg-names", b"dsi_phy\0"),
                       (phy, "reg", panel.word(0xae94900)+tree[phy]["reg"][4:]),
                       (ctrl, "reg", tree[ctrl]["reg"][:-4])])
        for path, key, value in faults:
            reject(route, {**tree, path: {**tree[path], key: value}})
        print(name, "ACPI", hex(expected(ACPI+bank)), "SDE", hex(expected(SDE+bank)),
              "rejected", len(faults))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("dsi.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/dsi", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    vectors = "".join(emit()).encode("ascii")
    check(len(vectors.splitlines()) == 4100, "case count")
    print("Oracle", sha256(vectors).hexdigest())
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["dsi.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "dsi.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count != 16", "count < 16", 2),
        ("count != 16", "count > 16", 2),
        ("!v[i+1] || ", "", 1),
        (" > (UINT64_C", " >= (UINT64_C", 1),
        ("i = 0; i < 16", "i = 2; i < 16", 1),
        ("(uint64_t)v[0]", "v[0]", 1),
        ("end = (uint64_t)v[i]", "end = v[i]", 1),
        ("other = (uint64_t)v[j]", "other = v[j]", 1),
        ("v[i] >= v[0]", "v[i] > v[0]", 1),
        ("end <= limit", "end < limit", 1),
        ("v[j] < end", "v[j] <= end", 1),
        ("v[i] < other", "v[i] <= other", 1),
        ("bit = 7", "bit = 6", 1),
        ("i/2 - 1", "i/2", 1),
        ("j = i+2", "j = i+4", 1),
    ]:
        with mutant(work / "dsi.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "dsi.c", "/Fodsi.obj"], work)
    obj = (work / "dsi.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "dsi.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "dsi.obj"], work)
    check(symbols.split() == ["venus_dsi_ranges"], "exports")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
