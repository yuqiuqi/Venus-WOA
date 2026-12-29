"""Observe two GPU thermal channels in offline data only."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require
from validation.xm.replay import silent

DIR = ROOT / "validation/gpu_temp"


def cases(work):
    values = (-2147483648, -1, 0, 1, 31000, 51000, 2147483647)
    rows = []
    for mask, a, b in product((0, 1, 2, 3, 4, 257, 4294967295), values, values):
        seen = [value for bit, value in enumerate((a, b)) if mask & (1 << bit)]
        for report in values:
            expected = mask if mask < 4 and report == max([0] + seen) else -1
            rows.append(f"{{{mask}U,{a}LL,{b}LL,{report}LL,{expected}}}")
    data = ("static const struct { unsigned mask; int32_t a,b,report; int expected; } rows[] = {\n"
            + ",\n".join(rows) + "\n};\n").encode()
    (work / "cases.inc").write_bytes(data)
    print("Cases", len(rows), sha256(data).hexdigest())


def exercise(work):
    cases(work)
    for name in ("coverage.c", "test.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "coverage.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "coverage.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    changes = [("mask > 3U", "(uint8_t)mask > 3U"), ("mask & 1U", "mask & 2U"),
               ("mask & 2U", "mask & 1U"), ("peak = 0", "peak = -1"),
               ("second > peak", "second != peak"), ("report == peak", "report != peak"),
               ("? (int)mask", "? 3")]
    for old, new in changes:
        with mutant(work/"coverage.c", old, new):
            test(41)
    require(test(0) == baseline, "restoration")
    print("Killed", len(changes), "ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "coverage.c", "/Focoverage.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "coverage.obj"], work)
    require("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_gpu_coverage" in info and
            "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "coverage.obj")).hexdigest())


GPU = "/soc/qcom,kgsl-3d0@3d00000"
SENSOR = "/soc/tsens@c223000"
ZONE = "/soc/thermal-zones/gpuss-"


def profile(tree, expected):
    refs = ufs.index(tree)
    require(tree[GPU]["qcom,tzone-names"] == b"gpuss-0-usr\0gpuss-1-usr\0", "read order")
    require(ufs.cells(tree[GPU]["#cooling-cells"]) == (2,) and
            ufs.cells(tree[SENSOR]["#thermal-sensor-cells"]) == (1,), "provider width")
    for i in range(2):
        step, user = (ZONE + str(i) + suffix for suffix in ("-step", "-usr"))
        for name, governor in ((step, "step_wise"), (user, "user_space")):
            provider, channel = ufs.cells(tree[name]["thermal-sensors"])
            require(refs[provider] == SENSOR and channel == i+1, "channel")
            require(ufs.string(tree[name]["thermal-governor"]) == governor, "governor")
        trip = step + "/trips/active-config0"
        for path, value in ((trip, expected), (user + "/trips/active-config0", 125000),
                            (user + "/trips/reset-mon-cfg", 115000)):
            require(ufs.cells(tree[path]["temperature"]) == (value,) and
                    ufs.string(tree[path]["type"]) == "passive", "trip value")
        link = tree[step + "/cooling-maps/gpu_cdev"]
        target, low, high = ufs.cells(link["cooling-device"])
        local, = ufs.cells(link["trip"])
        require(refs[local] == trip and refs[target] == GPU and
                low == high == 0xffffffff, "cooling map")


def faults(tree):
    first, second = ZONE + "0-step", ZONE + "1-step"
    link = "/cooling-maps/gpu_cdev"
    for path, key, value, reason in [
        (GPU, "qcom,tzone-names", b"gpuss-0-usr\0gpuss-0-usr\0", "read order"),
        (second, "thermal-sensors", tree[first]["thermal-sensors"], "channel"),
        (first, "thermal-governor", b"user_space\0", "governor"),
        (first + link, "trip", tree[second + link]["trip"], "cooling map"),
        (first + "/trips/active-config0", "temperature", (78000).to_bytes(4, "big"), "trip value"),
    ]:
        try:
            profile({**tree, path: {**tree[path], key: value}}, 73000)
        except RuntimeError as exc:
            require(str(exc) == reason, "unexpected rejection")
        else:
            raise RuntimeError("accepted altered zone")


def stock(root, work):
    def image(name):
        return ufs.verify(boot.read(root, name), ufs.PINS["stock-selective/" + name])

    bases = list(ufs.split(image("dtb.img")))
    patch = ufs.overlay(image("dtbo.img"))
    ov, = ufs.forest(patch)
    require(len(bases) == 10 and len(boot.MERGED) == 3, "inventory")
    require(b"/fragment@122:target:0" in ov["/__fixups__"]["thermal_zones"].split(b"\0"),
            "thermal target")
    for i in range(2):
        node = f"/fragment@122/__overlay__/gpuss-{i}-step/trips/active-config0"
        require(ufs.cells(ov[node]["temperature"]) == (73000,), "overlay trip")
    (work/"entry.dtbo").write_bytes(patch)
    for i, digest in enumerate(boot.MERGED):
        base = ufs.parse(bases[i])
        require(base["/__symbols__"]["thermal_zones"] == b"/soc/thermal-zones\0", "zone path")
        profile(base, 78000)
        (work/"base.dtb").write_bytes(bases[i])
        name = f"m{i}.dtb"
        subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                       cwd=work, check=True, timeout=300)
        merged, = ufs.forest(ufs.verify(boot.read(work, name), digest))
        profile(merged, 73000)
        faults(merged)
    print("Three stock pairs and five faults per pair verified. Installed policy UNKNOWN.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--stock", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.stock:
            stock(args.stock, Path(tmp))
        else:
            print("Private stock comparison NOT_RUN")
        exercise(Path(tmp))
