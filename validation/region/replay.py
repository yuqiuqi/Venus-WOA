"""Compare numeric coordinates only. No sensor interaction or region selection."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from platform_checks import selection
from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from validation.press import replay as press

RECTS = ((588, 2358, 264, 264), (342, 1742, 396, 329), (426, 1803, 228, 228))
FIELDS = ("lx", "ly", "x_size", "y_size")


def board(props):
    check("fts,swap-x" not in props and "fts,swap-y" not in props, "axis reversal")
    check(props.get("fts,support-fod") == b"", "feature declaration")
    for name, value in zip(("x_max", "y_max", *("fod_" + k for k in FIELDS)),
                           (1440, 3200, *RECTS[0]), strict=True):
        key = "fts," + name.replace("_", "-")
        check(props.get(key) == value.to_bytes(4, "big"), key)


def private(samples, merged, sources):
    press.private(samples, merged, sources)
    code = boot.source(boot.read(sources, "fts.c"), press.palm.PINS["fts.c"])
    body = code.split("static ssize_t fts_fod_area_store(")[1].split("return count;")[0]
    matches = re.findall(r"info->board->fod_(\w+) = (\d+);", body)
    check(matches == [(k, str(v)) for r in RECTS[1:] for k, v in zip(FIELDS, r)], "alternates")
    normalized = " ".join(code.split())
    boot.sequence(normalized, "static bool fts_is_in_fodarea(",
                  "x > fts_info->board->fod_lx && x < fts_info->board->fod_lx + fts_info->board->fod_x_size",
                  "y > fts_info->board->fod_ly && y < fts_info->board->fod_ly + fts_info->board->fod_y_size",
                  "x = info->board->x_max;", "y = info->board->y_max;",
                  "if (info->board->swap_x) x = info->board->x_max - x;",
                  "if (info->board->swap_y) y = info->board->y_max - y;",
                  "fts_is_in_fodarea(x, y)", "info->fod_x = x;", "info->fod_y = y;",
                  "fts_is_in_fodarea(info->fod_x, info->fod_y)",
                  "info->sensor_sleep && fts_is_in_fodarea(x, y)",
                  'of_property_read_bool(np, "fts,swap-x")', 'of_property_read_bool(np, "fts,swap-y")',
                  *['"fts,fod-' + k.replace("_", "-") + '"' for k in FIELDS])
    faults = 0
    for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, pin))
        selection.compare(tree)
        props = tree[selection.TOUCH]
        board(props)
        for key, value in (("swap-x", b""), ("swap-y", b""), ("fod-lx", b""),
                           ("x-max", (1080).to_bytes(4, "big")), ("support-fod", b"\0")):
            try:
                board({**props, "fts," + key: value})
            except ValueError:
                faults += 1
            else:
                raise AssertionError(key)
    print("Four tree comparisons, rejected changes", faults)


def axes():
    lines = []
    for i, size in enumerate((1440, 3200)):
        masks = bytearray(size)
        for bit, rect in enumerate(RECTS):
            start = rect[i]
            for p in range(start + 1, start + rect[i+2]):
                masks[p] |= 1 << bit
        lines.append("static const uint8_t axis_" + "xy"[i] + "[] = {" +
                     ",".join(map(str, masks)) + "};\n")
    return "".join(lines).encode("ascii")


def exercise(root):
    work = root/"validation/region"
    work.mkdir(parents=True)
    src = ["grid.c"]
    for name in ("tools/finger", "validation/press/press", "validation/palm/palm"):
        (root/name).parent.mkdir(exist_ok=True, parents=True)
        for ext in (".h", ".c"):
            path = Path(name + ext)
            (root/path).write_bytes(boot.read(ROOT/path.parent, path.name))
        src.append("../../" + name + ".c")
    (work/"grid.c").write_bytes(boot.read(ROOT/"validation/region", "grid.c"))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    data = axes()
    (work/"axes.inc").write_bytes(data)
    print("axes", sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", *src]

    def test(rc):
        run(["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all",
             *flags, "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(["clang", "--target=aarch64-linux-gnu", "-ffreestanding", "-nostdlib",
             "-static", "-fuse-ld=lld", "-Wl,-e,_start", *flags, "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    original = test(0)
    for path, before, after, rc in [
        (src[0], "x > 588", "x >= 588", 4),
        (src[0], "y < 2622", "y <= 2622", 4),
        (src[0], "x < 738", "x < 737", 4),
        (src[0], "y > 1803", "y > 1804", 4),
        (src[1], "x >= 1440", "x > 1440", 2),
        (src[1], "y >= 3200", "y > 3200", 2),
        (src[1], "256 *", "128 *", 3),
        (src[2], "pair + 5", "pair + 3", 1),
    ]:
        with mutant(work/path, before, after):
            test(rc)
    check(test(0) == original, "restoration")
    print("ARM64 ELF", original)
    print("Numeric pairs 16777216, in range 4608000, direct board/alternate intersection 0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as temp:
        exercise(Path(temp))
