"""A11. Check synthetic observations of one isolated volume-up interrupt."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, buttons, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify


def delay(ms, rate):
    if rate == 300:
        # Kernel timeconst fixed-point factors for 3/10.
        return (ms * 2576980378 + 7730941132) >> 33
    tick = 1000 // rate
    return (ms + tick - 1) // tick


def cases():
    for profile, rate, suspended, sample in product((1, 2), (100, 250, 300, 1000),
                                                    (0, 1), (0, 1, 2)):
        ticks = delay(15 if profile == 1 else 32, rate)
        for observed, early, late in product((ticks-1, ticks, ticks+1), (0, 1, 2), (0, 1, 2)):
            match = (observed, early, late) == (ticks, suspended, sample)
            yield (profile, rate, suspended, sample, observed, early, late), -1 if early == 2 else int(match)
        good = [profile, rate, suspended, sample, ticks, suspended, sample]
        for i in range(7):
            for v in [3, 2**32-1] + {0: [0], 1: [0, 999], 2: [2]}.get(i, []):
                if i == 4 and v == ticks:
                    continue
                row = good.copy()
                row[i] = v
                yield row, -1 if i in (0, 1, 2, 3, 5, 6) else 0


def emit():
    for row, result in cases():
        yield "{{" + ",".join(str(v)+"u" for v in row) + f"}},{result}}},\n"


def binding(tree, ms):
    buttons.check_tree(tree, ms)
    p = tree[buttons.UP]
    check(cells(p["linux,input-type"]) == (1,) and
          set(p) == {"gpios", "label", "linux,input-type", "linux,code", "gpio-key,wakeup",
                     "debounce-interval", "linux,can-disable"}, "volume-up profile")


def private(samples, merged):
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(raw, digest))
        ms = 32 if i else 15
        binding(tree, ms)
        reject(lambda t: binding(t, 47-ms), tree)
        for field in ("linux,input-type", "linux,code", "gpios", "debounce-interval",
                      "gpio-key,wakeup", "interrupts"):
            bad = {**tree[buttons.UP], field: bytes(4)}
            reject(lambda t: binding(t, ms), {**tree, buttons.UP: bad})
    print("Four trees, 28 negatives")


PINS = {
    "debounce.c": "36b36a6505722407b0298f72e35207d30bc9d9703467218c44d7a301dd638996",
    "matrix.c": "dc65f6311423629cb98df651ab12ddc49f582a1c0ed9284795f470e1aeb575ed",
    "oracle": "9a4b19900f73d1fee5d8b4887e5773e95fbacd96bec3d613ffd23561e56f24db",
    "ELF": "f3d5f3869ab8d5804b282321936da2beeed7a756a8fd0c1a3c1eb02b5ddb73b3",
    "COFF": "9e66bb9e76ad03595cd53d46ce3b943b992d6c5d2196b79cb2da78edd657f6aa",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("debounce.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/debounce", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("debounce.c", (work / "debounce.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 2160, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["debounce.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "debounce.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("n != 7", "n != 9", 2),
        ("p[0] < 1", "p[0] > 9", 3),
        ("p[0] > 2", "p[0] > 3", 4),
        ("p[1] != 100 ", "p[1] != 101 ", 4),
        ("p[1] != 250", "p[1] != 251", 2),
        ("p[1] != 300", "p[1] != 301", 4),
        ("p[1] != 1000", "p[1] != 1001", 4),
        ("p[2] > 1", "p[2] > 2", 4),
        ("p[3] > 2", "p[3] > 3", 4),
        ("p[5] > 1", "p[5] > 2", 4),
        ("p[6] > 2", "p[6] > 3", 4),
        ("15 : 32", "32 : 15", 2),
        ("15 : 32", "14 : 32", 4),
        ("+ 999", "+ 0", 4),
        ("/ 1000", "/ 999", 2),
        ("p[4] == ticks", "p[4] >= ticks", 3),
        ("p[5] == p[2]", "p[5] == 1", 4),
        ("p[6] == p[3]", "p[6] == 2", 4),
    ]:
        with mutant(work / "debounce.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "debounce.c", "/Fodebounce.obj"], work)
    obj = (work / "debounce.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "debounce.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "debounce.obj"], work)
    check(symbols.split() == ["venus_volume_trace"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
