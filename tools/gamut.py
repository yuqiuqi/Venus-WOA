"""Passive WRGB geometry and duplicate panel profile comparison."""
import argparse
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import platform
from struct import iter_unpack, pack
from tempfile import TemporaryDirectory

from . import boot, touch, ufs
from .platform_probe import architecture
from .reverse_review import ROOT, mutant, run
from .ufs import check, verify

PANEL = "/soc/qcom,mdss_mdp@ae00000/qcom,mdss_dsi_k2_38_08_0a_dsc_cmd"
WRGB = (14500, 15500, 32000, 17000, 15500, 30000, 8000, 3000)
KEYS = tuple("qcom,mdss-dsi-panel-" + name for name in
             ("hdr-enabled", "hdr-color-primaries", "peak-brightness", "blackness-level"))


def area(a, b, c):
    """Absolute doubled area, with arbitrary-precision integer arithmetic."""
    return abs(a[0]*(b[1]-c[1]) + b[0]*(c[1]-a[1]) + c[0]*(a[1]-b[1]))


def inside(data):
    white, r, g, b = iter_unpack(">II", data)
    parts = (area(white, g, b), area(r, white, b), area(r, g, white))
    return min(parts) > 0 and sum(parts) == area(r, g, b)


def profile(tree, path):
    check(path == PANEL, "linked panel")
    fields = tuple(tree[path].get(key) for key in KEYS)
    check(fields == (b"", pack(">8I", *WRGB), pack(">I", 4200000), pack(">I", 3230)),
          "HDR fields")
    matches = {k.rpartition("/")[2] for k, v in tree.items()
               if k.rpartition("/")[0] == path.rpartition("/")[0] and
               tuple(v.get(key) for key in KEYS) == fields}
    check(len(matches) == 24 and {k for k in matches if "_sim_" in k} ==
          {"qcom,mdss_dsi_" + s for s in ("sim_cmd", "sim_video", "prim_sim_video", "sec_sim_video")},
          "alias inventory")
    return fields[1], matches


def private(root, merged):
    aliases = []
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(root, "venus-android.dtb")
        raw = verify(blob, digest)
        tree, = ufs.forest(raw)
        coords, names = profile(tree, touch.compare(raw)["panel"])
        check(inside(coords), "white outside")
        aliases.append(names)
    check(len(aliases) == 4 and aliases == [aliases[0]]*4, "tree disagreement")
    print("four trees, 24 matching nodes each, installed panel UNKNOWN")


def cases():
    yield pack(">8I", *WRGB)
    for coords in product((0, 1, 2), repeat=8):
        yield pack(">8I", *coords)
    top = 2**32-1
    for triangle in [((0, 0), (0, top), (top, 0)),
                     ((0, 0), (top, top-1), (top-1, top-2)),
                     ((0, 0), (top, top-1), (top-1, top)),
                     ((top, top), (0, top), (top, 0))]:
        for vertices in permutations(triangle):
            for w in [(0, 0), (1, 1), (top, top), (top-2, top-2), (top-1, 1), (top-1, 2)]:
                yield b"".join(pack(">II", *xy) for xy in (w, *vertices))
    for i in range(2048):
        yield sha256(b"WRGB" + pack(">I", i)).digest()


def table(path):
    lines = ["static const struct { uint8_t data[32]; int expected; } rows[] = {"]
    for data in cases():
        lines.append("{{%s},%d}," % (",".join(map(str, data)), inside(data)))
    path.write_bytes(("\n".join(lines) + "\n};\n").encode())
    print("rows", len(lines)-1, "oracle SHA256", sha256(path.read_bytes()).hexdigest())


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    table(work / "gamut.inc")
    for name in ("tools/gamut.c", "tools/gamut.h", "tests/gamut_matrix.c", "tests/linux_start.S"):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_bytes((ROOT / name).read_bytes())
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", "-I."]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "tests/gamut_matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["tools/gamut.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "tools/gamut.c", "guest.o", "tests/linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("bytes != 32", "bytes < 32", 2),
        ("point_at(data + 8)", "point_at(data + 16)", 3),
        ("p[0] << 24", "p[0] << 16", 3),
        ("left != 0 && ", "", 3),
        ("right != 0 && ", "", 3),
        ("magnitude(dx) * magnitude(y)", "magnitude(dx) * magnitude(x)", 3),
        ("neg_left ? -order", "neg_left ? order", 3),
        ("first != 0 &&", "", 3),
        ("side(blue, red, white)", "side(red, blue, white)", 3),
        ("uint64_t left", "uint32_t left", 3),
    ]:
        with mutant(work / "tools/gamut.c", old, new):
            test(code)
    check(test(0) == before, "restored guest")
    print("ARM64 Linux ELF SHA256", before)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
