"""Compare synthetic packed Android camera capabilities to pinned DT projections."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from . import boot, ufs
from .platform_probe import architecture
from .reverse_review import ROOT, mutant, run
from .ufs import cells, check, verify

ABSENT = 0xffffffff
LINKS = (("actuator-src", "actuator"), ("eeprom-src", "eeprom"),
         ("ois-src", "ois"), ("led-flash-src", "camera-flash"))
PROFILE = [
    (0, 0, 0, 90, 180, 0, 0, 0, 0, 2),
    (1, 0, 0, 270, 0, ABSENT, 1, ABSENT, ABSENT, 5),
    (2, 0, 0, 90, 180, ABSENT, 2, ABSENT, 1, 3),
    (3, 0, 0, 90, 180, 1, 3, ABSENT, 2, 4),
]


def scalar(node, key):
    value, = cells(node.get(key, b""))
    return value


def project(tree):
    refs = ufs.index(tree)
    sensors = {k for k, node in tree.items() if node.get("compatible") == b"qcom,cam-sensor\0"}
    check(len(sensors) == 4, "sensor count")
    records = []
    for slot in range(4):
        bus = f"/soc/qcom,cci{slot//2}"
        path = f"{bus}/qcom,cam-sensor{slot}"
        check(path in sensors and tree[bus]["compatible"] == b"qcom,cci\0simple-bus\0" and
              tree[bus]["status"] == b"ok\0" and scalar(tree[bus], "cell-index") == slot//2,
              "CCI controller")
        node = tree[path]
        check(node["status"] == b"ok\0" and scalar(node, "cell-index") == slot and
              scalar(node, "cci-master") == 1-slot%2, "CCI slot")
        angles = [scalar(node, "sensor-position-" + k) for k in ("pitch", "roll", "yaw")]
        links = []
        for key, kind in LINKS:
            if key not in node:
                links.append(ABSENT)
                continue
            target = refs.get(scalar(node, key))
            check(target in tree, "dangling link")
            item = tree[target]
            index = scalar(item, "cell-index")
            expected = (f"/soc/qcom,camera-flash@{index}" if kind == "camera-flash"
                        else f"{bus}/qcom,{kind}{index}")
            check(target == expected and item["compatible"] == f"qcom,{kind}\0".encode() and
                  item["status"] == b"ok\0" and index != ABSENT, "subdevice identity")
            links.append(index)
        phy = scalar(node, "csiphy-sd-index")
        receiver = tree.get(f"/soc/qcom,csiphy{phy}", {})
        check(receiver.get("compatible") == b"qcom,csiphy-v1.2.3\0qcom,csiphy\0" and
              receiver.get("status") == b"ok\0" and scalar(receiver, "cell-index") == phy,
              "CSI PHY")
        records.append((slot, 0, *angles, *links, phy))
    check(records == PROFILE, "projected capability drift")
    return records


def private(root, merged):
    records = []
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(root, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        records.extend(project(tree))
    check(len(records) == 16, "tree coverage")
    return records


def table(path, extra):
    lines = ["static const struct { uint8_t data[40]; unsigned slot; } records[] = {"]
    for row in PROFILE + extra:
        lines.append("{{%s},%d}," % (",".join(map(str, pack("<10I", *row))), row[0]))
    lines.append("};\nstatic const int differences[4][4] = {")
    for row in PROFILE:
        masks = [sum(2**i for i in range(10) if row[i] != other[i]) for other in PROFILE]
        lines.append("{" + ",".join(map(str, masks)) + "},")
    path.write_bytes(("\n".join(lines) + "\n};\n").encode())
    print("private projections", len(extra), "oracle SHA256", sha256(path.read_bytes()).hexdigest())


def matrix(work, extra):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    table(work / "camera.inc", extra)
    for name in ("tools/camera.c", "tools/camera.h", "tests/camera_matrix.c", "tests/linux_start.S"):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_bytes((ROOT / name).read_bytes())
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", "-I."]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "tests/camera_matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["tools/camera.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "tools/camera.c", "guest.o", "tests/linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("bytes != 40", "bytes < 40", 3),
        ("slot >= 4", "slot >= 3", 2),
        ("UINT32_MAX, 1, UINT32_MAX", "0, 1, UINT32_MAX", 2),
        ("270, 0", "90, 0", 2),
        ("3, UINT32_MAX, 2, 4", "3, 2, UINT32_MAX, 4", 2),
        ("i < 10", "i < 9", 4),
        ("p[2] << 16", "p[2] << 31", 4),
        ("difference |=", "difference =", 5),
        ("1 << i", "1 << (9-i)", 4),
    ]:
        with mutant(work / "tools/camera.c", old, new):
            test(code)
    check(test(0) == before, "restored guest")
    print("ARM64 Linux ELF SHA256", before)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    extra = private(*args.private) if args.private else []
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve(), extra)
