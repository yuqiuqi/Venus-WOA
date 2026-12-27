"""Passive clone cooling observations. No device commands or hardware inputs."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot, gamut, touch, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BLOBS = {
    "mi_disp/mi_dsi_panel.h": "fd0317f4d45a72ef392716c1249df56f7fdb1ae9",
    "dsi/dsi_panel.c": "068bdddf0eed2a446cf18717db695a37f1a9159f",
    "mi_disp/mi_disp_parser.c": "9ba23b8ecb53081ce201c2a35dad04e25b4d2d01",
    "sde/sde_connector.c": "670939553aad48e93c17e76c86bc04d5c20c815c",
    "mi_disp/mi_cooling_device.c": "0e2e18ebce5fbc4f4537961cd3042606c6845367",
    "mi_disp/mi_dsi_display.c": "b8dbd0bcaa607222d3ded0746f235ae45266bb41",
    "mi_disp/mi_dsi_panel.c": "13579cf1d9e723f570ae36529731ee3bc745d081",
}
MAX = 8191


def private(samples, merged, sources):
    for name, blob in BLOBS.items():
        source = boot.source(boot.read(sources, Path(name).name), blob)
        check("SPDX-License-Identifier: GPL-2.0-only" in source.splitlines()[0], "license")
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        raw = verify(data, digest)
        tree, = ufs.forest(raw)
        path = touch.compare(raw)["panel"]
        check(path == gamut.PANEL, "panel identity")
        node = tree[path]
        check(tree[path.rpartition("/")[0]].get("#cooling-cells") == pack(">I", 2), "parent")
        check(node.get("qcom,mdss-dsi-bl-pmic-control-type") == b"bl_ctrl_dcs\0", "type")
        for key, value in {
            "qcom,mdss-dsi-bl-min-level": 4, "qcom,mdss-dsi-bl-max-level": 2047,
            "qcom,mdss-brightness-max-level": 2047, "mi,hbm-bl-min-level": 1,
            "mi,hbm-bl-max-level": 2047, "mi,max-brightness-clone": MAX,
        }.items():
            check(node.get(key) == pack(">I", value), key)
    print("seven source blobs and four tree profiles matched")


def observation(cached, cap, state, raw):
    # Forward oracle in stored-level space. The C predicate observes getter states.
    candidate = MAX - state
    prefix = (MAX - cached, cap, state, raw)
    if cached == candidate:
        return prefix + (cap, 0, 0)
    return prefix + (candidate, 1, min(candidate, raw))


def cases():
    for state in range(MAX + 1):
        yield observation(0, MAX, state, 0xffffffff), 1
        yield observation(state, state, MAX - state, state), 1
    for cached, cap in [(0, MAX), (0, 0), (1, 1), (2047, 2047), (MAX, MAX)]:
        for state in (0, 1, 2047, 6144, MAX-1, MAX):
            for raw in (0, 1, 2046, 2047, 2048, MAX, MAX+1, 0xffffffff):
                row = observation(cached, cap, state, raw)
                yield row, 1
                for field in (4, 5, 6):
                    for mask in (1, 0x80000000):
                        yield row[:field] + (row[field] ^ mask,) + row[field+1:], 0
    for index in (0, 1, 2):
        for bad in (MAX+1, 0xffffffff):
            row = list(observation(1, 1, 0, 0))
            row[index] = bad
            yield tuple(row), 0
    yield (0xffffffff, MAX+1, 0, 0, MAX, 1, 0), 0
    yield (MAX+1, 0xffffffff, 0, 0, MAX, 1, 0), 0
    yield (MAX, 1, 0, 0, MAX, 1, 0), 0
    yield (1, MAX, 0, 0, MAX, 1, 0), 0
    yield (0, MAX, MAX+1, 0, 0xffffffff, 1, 0), 0
    yield (MAX, MAX, MAX, 0, 0, 0, 0), 0


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    lines = ["static const struct { uint32_t v[7]; int expected; } rows[] = {"]
    for row, expected in cases():
        lines.append("{{%s},%d}," % (",".join(map(str, row)), expected))
    table = ("\n".join(lines) + "\n};\n").encode()
    verify(table, "518d80f6a0c75d228461572ec4a550d28212e72e9a3062a9baf48bd829b4facc")
    print("rows", len(lines)-1, "oracle SHA256", sha256(table).hexdigest())
    (work / "clone.inc").write_bytes(table)
    for name in ("clone.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/clone", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["clone.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "clone.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count != 7", "count < 7", 2),
        ("prior > max || cap > max || ", "", 3),
        (" || state > max", "", 3),
        ("prior + cap != max", "prior + cap == max", 3),
        ("prior == max && cap == max", "prior == max || cap == max", 3),
        ("state == prior", "state == cap", 3),
        ("after == cap", "after == max - state", 3),
        ("events == 0 && ", "", 3),
        ("payload == 0", "payload < 2", 3),
        ("after == max - state", "after == state", 3),
        ("events == 1", "events != 0", 3),
        ("raw < after", "raw > after", 3),
    ]:
        with mutant(work / "clone.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "b939d85559355a41550c465ca0bfb28e0701f66193f0870ec908f7ccae07cf68")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "clone.c", "/Foclone.obj"], work)
    obj = (work / "clone.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "clone.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "clone.obj"], work)
    check(symbols.split() == ["venus_clone_observation"], "exports")
    verify(obj, "b02971042344389c6fe8cbb476647c0ffc4b8b6c8fa5d7741bb3b215cd13dae2")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
