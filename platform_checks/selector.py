"""Static evidence limited to the pinned Aloha and stock-derived DTBs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from platform_checks import variants
from platform_checks.variants import MP, TIMES
from tools import boot, panel, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check

MDP = {60: 14000, 90: 9500, 120: 6800}
CLOCK = 1360000000
FIELDS = (1440, 3200, 720, 50, 2, 8, 4)


def observe(tree):
    """Classify one exact unquoted parameter profile. Never return raw text."""
    nodes = [p for p in tree if p.split("@", 1)[0] == "/chosen" and p.count("/") == 1]
    check(nodes == ["/chosen"], "chosen node")
    raw = tree["/chosen"].get("bootargs")
    check(type(raw) is bytes and 1 < len(raw) <= 4096 and raw.endswith(b"\0"), "extent")
    check(all(32 <= c <= 126 and c not in (34, 39, 92) for c in raw[:-1]), "text")
    tokens = raw[:-1].split()
    check(tokens and b"--" not in tokens, "token scope")
    primary = b"msm_drm.dsi_display0"
    leaf = MP.rsplit("/", 1)[1]
    expected = leaf.encode("ascii") + b":"
    present = False
    for token in tokens:
        key, _, value = token.partition(b"=")
        if key.replace(b"-", b"_") == primary:
            check(not present and key == primary and value == expected, "unexpected selector")
            present = True
    if not present:
        return "ABSENT"
    matches = [p for p in tree if p.rsplit("/", 1)[1].split("@", 1)[0] == leaf]
    check(matches == [MP], "ambiguous or missing leaf")
    return "MP_REFERENCE"


def budget(hz, mdp):
    check(hz in MDP and mdp == MDP[hz], "MDP declaration")
    minimum = 2908 * 3200 * hz
    dsi = panel.expected(FIELDS + (hz, CLOCK))
    check(dsi == 6842 and minimum < CLOCK, "timing estimate")
    return minimum, dsi, mdp


def timings(tree):
    props = tree[MP]
    lanes = {panel.DSI+f"lane-{i}-state" for i in range(4)}
    check({k for k in props if k.startswith(panel.DSI+"lane-") and k.endswith("-state")} == lanes
          and all(props[k] == b"" for k in lanes) and "qcom,panel-cphy-mode" not in props
          and props[panel.DSI+"lane-map"] == b"lane_map_0123\0"
          and props[panel.DSI+"bpp"] == panel.word(30), "link fields")
    result = {}
    for i, hz in enumerate((120, 60, 90)):
        row = tree[MP+TIMES+f"/timing@{i}"]
        keys = [panel.DSI+"panel-width", panel.DSI+"panel-height", panel.DSC+"slice-width",
                panel.DSC+"slice-height", panel.DSC+"slice-per-pkt", panel.DSC+"bit-per-pixel",
                panel.DSI+"panel-framerate", panel.DSI+"panel-clockrate"]
        check([row[k] for k in keys] == [panel.word(v) for v in FIELDS[:6]+(hz, CLOCK)]
              and row["qcom,compression-mode"] == b"dsc\0" and row[panel.DSI+"cmd-mode"] == b""
              and row[panel.DSC+"bit-per-component"] == panel.word(10), "timing profile")
        mdp, = ufs.cells(row["qcom,mdss-mdp-transfer-time-us"])
        minimum, transfer, declared = budget(hz, mdp)
        result[hz] = dict(minimum_hz=minimum, dsi_us=transfer, mdp_us=declared)
    return result


def audit(samples, merged):
    rows = {}
    for name, item in variants.audit(samples, merged)["trees"].items():
        reference = name == "venus-android.dtb"
        data = boot.read(samples if reference else merged, name)
        tree, = ufs.forest(ufs.verify(data, item["sha256"]))
        found = observe(tree)
        check(found == ("MP_REFERENCE" if reference else "ABSENT"), "selector drift")
        rows[name] = dict(selector=found, sha256=item["sha256"], mp=timings(tree))
    return dict(trees=rows, installed="UNKNOWN", windows="NOT_RUN", physical="NOT_TESTED")


def exercise(work):
    rows = []
    for hz, mdp in MDP.items():
        minimum, estimate, _ = budget(hz, mdp)
        rows.append((CLOCK, hz, estimate))
        for delta in range(-16, 17):
            want = -1 if delta < 0 else (1000000 // hz) * minimum // (minimum + delta)
            rows.append((minimum + delta, hz, want))
    values = ["{{"+",".join(map(str, FIELDS+(hz, clock)))+"},"+str(want)+"}"
              for clock, hz, want in rows]
    header = ("static const struct row {uint32_t fields[10]; int64_t want;} rows[]={\n"
              + ",\n".join(values) + "};\n").encode("ascii")
    (work/"samples.inc").write_bytes(header)
    files = ["tools/panel.c", "tests/panel_matrix.c"]
    for name in files + ["tools/panel.h", "tests/linux_start.S"]:
        target = work/name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(boot.read(ROOT/target.parent.name, target.name))
    flags = ["-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]

    def test(code):
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", *files, "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(["clang", "--target=aarch64-linux-gnu", *flags, "-ffreestanding",
             "-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start", *files,
             "tests/linux_start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [("minimum > clock", "minimum >= clock", 4),
                           ("minimum > clock", "minimum > clock + 1", 3),
                           ("+ 56", "+ 40", 4), ("hz > 240", "hz == 90", 4)]:
        with mutant(work/files[0], old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("rows", len(rows), "input", sha256(header).hexdigest(), "ELF", baseline)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--private", nargs=2, type=Path)
    args = parser.parse_args()
    if args.private:
        print(json.dumps(audit(*args.private), indent=2, sort_keys=True))
    else:
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp))
