"""C07 and V08. Detached two-session arithmetic with no media or device access."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import random
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def expected(first, second):
    remaining = [173056, 7833600]
    for w, h, rate in (first, second):
        if not (128 <= min(w, h) and max(w, h) <= 8192 and 1 <= rate <= 960):
            return -1
        area = (-(-w // 16)) * (-(-h // 16))
        if area > 138240 or rate > 7833600 // area:
            return -1
        remaining[0] -= area
        remaining[1] -= area * rate
    return int(remaining[0] < 0) + 2 * (remaining[1] < 0)


def emit():
    base = (3840, 2176, 120)
    edge = [(8192, 4320, 1), (4096, 2176, 1), (4096, 2177, 1),
            (7680, 4320, 30), (7680, 4320, 31), (7680, 4320, 60),
            (3840, 2160, 60), base, (3840, 2176, 121), (3839, 2175, 120),
            (4097, 2176, 1), (128, 128, 960), (8192, 4336, 1), (7680, 4320, 61)]
    for i in range(3):
        for value in (0, 1, 127, 128, 129, 960, 961, 8192, 8193, 2**32-1):
            trial = list(base)
            trial[i] = value
            edge.append(tuple(trial))
    pairs = {(x, y) for x in edge for y in edge}
    rng = random.Random(8350)
    for _ in range(2048):
        x = rng.choice(edge[:10])
        y = rng.randrange(128, 8193), rng.randrange(128, 4321), rng.randrange(1, 121)
        pairs.update(((x, y), (y, x)))
    counts = set()
    for x, y in sorted(pairs):
        result = expected(x, y)
        counts.add(result)
        yield "{" + "".join(f"{v}u," for v in x+y) + f"{result}}},\n"
    check(counts == {-1, 0, 1, 2, 3}, "class coverage")


PINS = {
    "codec.c": "c788ed2bc1eea36fbbfbdabd33f0d194f5efffef3a42d77a7095211b55d11fd7",
    "matrix.c": "394d81da8c6a0c1109bff0aab54fb4d40c70c8627ff1c861913245c665740452",
    "capture.c": "22b387c55ab02cf2b188b1db3c264456373ed9eb09da99c7c7a70b1d998c980a",
    "oracle": "9adad55e4894f16de337b3257ab8a94d1c84fd77616adf90105809cf96dd2525",
    "ELF": "83504da66a003bd15ab69a75e946e5cd68bff4987d936da727392ad3d6b66f9f",
    "COFF": "d212117396cd512d354b2a41ce3e32a257aff48399e6ff690d0274fab8d42210",
}

SOURCES = {
    "msm_vidc_platform.c": "d9ee7b2b515b376ea59c3537697c3e39fc2162385d92295916dc631b3dcc98a2",
    "msm_vidc_internal.h": "45e1379594d21daab7750a66453b1133539bc86f1f2b43204607ebca4ff24e18",
    "msm_vidc_common.c": "a890c3c0a8341b7527801a7ee947e74b378efe085a1533c31a7185414f06bf53",
    "msm_vidc_res_parse.c": "26d6bb7f7813149eb4dd8bfd391c257e497412214ef9e6d9e9f17cf9e15f4dc6",
}


def private(previous, extra):
    for name, pin in SOURCES.items():
        data = boot.read(extra if name == "msm_vidc_res_parse.c" else previous, name)
        check(sha256(data).hexdigest() == pin, "source drift")
        reject(lambda s: check(sha256(s).hexdigest() == pin, "source drift"), data[:-1])
        if name == "msm_vidc_platform.c":
            table = data.split(b" lahaina_common_data[] = {", 1)[1].split(b"\n};", 1)[0]
            for key, value in (("max-hw-load", 7833600), ("max-mbpf", 173056)):
                marker = f'.key = "qcom,{key}",'.encode()
                check(table.count(marker) == 1 and table.split(marker)[1].lstrip().startswith(
                    f".value = {value},".encode()), "shared limit")
    print("Four source hashes and two Lahaina constants matched")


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
    for name in ("capture.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/capture", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("capture.c", (work / "capture.c").read_bytes())
    codec = boot.read(ROOT / "contracts/codec", "codec.c")
    pinned("codec.c", codec)
    (work / "codec.c").write_bytes(codec)
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 6032, "oracle count")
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
        run(host + flags + ["capture.c", "codec.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "capture.c", "codec.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("1, 1, w,", "0, 1, w,", 1),
        ("1, 1, w2,", "0, 1, w2,", 1),
        ("fps) ||", "fps) &&", 1),
        ("w + 15u", "w + 14u", 1),
        ("h + 15u", "h + 14u", 1),
        ("w2 + 15u", "w2 + 14u", 1),
        ("h2 + 15u", "h2 + 14u", 1),
        ("a + b >", "a + b >=", 1),
        ("fps2 > 7833600u", "fps2 >= 7833600u", 1),
        ("a * fps +", "a * fps2 +", 1),
        ("b * fps2 >", "b * fps >", 1),
        ("mask |= 2", "mask = 2", 1),
    ]:
        with mutant(work / "capture.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "capture.c", "/Focapture.obj"], work)
    obj = (work / "capture.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(["llvm-nm", "--undefined-only", "--just-symbol-name", "capture.obj"],
              work).split() == ["venus_codec_screen"], "provider")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "capture.obj"], work)
    check(symbols.split() == ["venus_capture_pair"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
