"""Synthetic PMIC log records, with optional private stock topology replay."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require
from validation.xm.replay import silent

DIR = ROOT / "validation/pon"


def cases(work):
    ring = bytes((193*i + 149) % 256 for i in range(117))
    rows = []
    for end in range(len(ring)):
        history = (ring + ring)[:len(ring)+end][-116:]
        row = [int.from_bytes(history[i:i+4], "big") for i in range(0, 116, 4)]
        rows.append("{" + ",".join(str(v)+"U" for v in row) + "}")
    data = ("static const uint8_t ring[] = {" + ",".join(map(str, ring)) + "};\n"
            "static const uint32_t expected[][29] = {\n" + ",\n".join(rows) + "\n};\n").encode()
    (work / "cases.inc").write_bytes(data)
    print("Record positions", 29*len(rows), sha256(data).hexdigest())


def exercise(work):
    cases(work)
    for name in ("records.c", "test.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "records.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "records.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    changes = [
        ("bytes != 117", "bytes < 117", 41),
        ("slot >= 29", "slot > 29", 41),
        ("push > 191", "(uint8_t)push > 191", 41),
        ("push < 75", "push < 74", 43),
        ("raw > 255", "raw > 256", 41),
        ("raw >> 1", "raw >> 2", 42),
        ("75 + 1", "75 + 0", 44),
        ("cursor % 117", "cursor % 116", 44),
        ("0x07ffffff", "0xffffffff", 42),
        ("0x0083", "0x0084", 42),
        ("0x1000U", "0x10U", 42),
        ("0x8000U", "0x80U", 42),
        ("record << 8", "record << 7", 44),
        ("(int64_t)record", "(int32_t)record", 44),
    ]
    for old, new, rc in changes:
        with mutant(work/"records.c", old, new):
            test(rc)
    require(test(0) == baseline, "restoration")
    print("Killed", len(changes), "ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "records.c", "/Forecords.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "records.obj"], work)
    require("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_pon_record" in info and
            "Name: venus_pon_indicators" in info and
            "Name: venus_restart_field" in info and "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "records.obj")).hexdigest())


LOG = "/soc/pmic-pon-log"
REASON = "/soc/reboot_reason"
PMIC = "/soc/qcom,spmi@c440000/qcom,pmk8350@0/"
SDAM = PMIC + "sdam@7100"
CELL = SDAM + "/restart@48"
FIFO = PMIC + "sdam@7400"


def profile(tree):
    refs = ufs.index(tree)
    for path, address in ((SDAM, 0x7100), (FIFO, 0x7400)):
        require(ufs.cells(tree[path]["reg"]) == (address,) and
                ufs.string(tree[path]["compatible"]) == "qcom,spmi-sdam", "SDAM provider")
    for path, kind, key, name, target in [
        (LOG, "qcom,pmic-pon-log", "nvmem", "pon_log", FIFO),
        (REASON, "qcom,reboot-reason", "nvmem-cells", "restart_reason", CELL),
    ]:
        props = tree[path]
        names = "nvmem-names" if path == LOG else "nvmem-cell-names"
        handle, = ufs.cells(props[key])
        require(ufs.string(props["compatible"]) == kind and ufs.string(props[names]) == name
                and refs[handle] == target, "consumer reference")
    require(ufs.cells(tree[CELL]["reg"]) == (0x48, 1) and
            ufs.cells(tree[CELL]["bits"]) == (1, 7), "cell layout")


def stock(root, work):
    def image(name):
        return ufs.verify(boot.read(root, name), ufs.PINS["stock-selective/" + name])

    bases = list(ufs.split(image("dtb.img")))
    patch = ufs.overlay(image("dtbo.img"))
    require(len(bases) == 10 and len(boot.MERGED) == 3, "inventory")
    (work/"entry.dtbo").write_bytes(patch)
    for i, digest in enumerate(boot.MERGED):
        base = ufs.parse(bases[i])
        require(LOG not in base and REASON not in base, "unexpected base consumer")
        (work/"base.dtb").write_bytes(bases[i])
        name = f"m{i}.dtb"
        subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                       cwd=work, check=True, timeout=300)
        tree, = ufs.forest(ufs.verify(boot.read(work, name), digest))
        profile(tree)
        for path, key, value, reason in [
            (LOG, "nvmem", tree[REASON]["nvmem-cells"], "consumer reference"),
            (FIFO, "reg", tree[SDAM]["reg"], "SDAM provider"),
            (CELL, "bits", bytes(4) + (7).to_bytes(4, "big"), "cell layout"),
        ]:
            try:
                profile({**tree, path: {**tree[path], key: value}})
            except RuntimeError as exc:
                require(str(exc) == reason, "unexpected rejection")
            else:
                raise RuntimeError("accepted modified record source")
    print("Three stock pairs and three faults per pair verified. Installed consumers UNKNOWN.")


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
