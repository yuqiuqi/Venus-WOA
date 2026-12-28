"""Synthetic long-press field checks. No firmware, sensor or identity operations."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
import re
import struct
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from validation.palm import replay as palm


def private(samples, merged, sources):
    palm.private(samples, merged, sources)
    src = {n: boot.source(boot.read(sources, n), pin) for n, pin in palm.PINS.items()}
    for key in ("FTS_FOD_AREA_REPORT", "GESTURE_MODE"):
        check(re.search(r"^#define\s+" + key + r"\s*$", src["fts.h"], re.M), key)
    check(re.search(r"^#define\s+GEST_ID_LONG_PRESS\s+0x18\b", src["ftsSoftware.h"], re.M),
          "gesture identifier")
    code = " ".join(src["fts.c"].split())
    boot.sequence(code, "static void fts_gesture_event_handler(",
                  "int x = (event[4] << 8) | (event[3]);",
                  "int y = (event[6] << 8) | (event[5]);",
                  "event[0] == EVT_ID_USER_REPORT && event[1] == EVT_TYPE_USER_GESTURE",
                  "event[2] == GEST_ID_LONG_PRESS", "if (!fts_fingerprint_is_enable())",
                  "touch_area = (event[9] << 8) | (event[8]);",
                  "fod_overlap = (event[11] << 8) | (event[10]);",
                  "ABS_MT_WIDTH_MAJOR, touch_area", "ABS_MT_WIDTH_MINOR, fod_overlap",
                  "case EVT_TYPE_USER_GESTURE:", "fts_gesture_event_handler(info, event);",
                  "install_handler(info, USER_REPORT, user_report);")
    print("Gesture source markers verified")


def oracle(state, path, data):
    reject = (-1, 123, 456, 789, 1011)
    if not data or len(data) % 8 or len(data)//8 != data[7] % 32 + 1 or state & (4, 8)[path]:
        return reject
    records = [data[i:i+8] for i in range(0, len(data), 8)]
    def symbol(r):
        if not r[0]:
            return "S"
        return {b"\x43\x0a\0": "P", b"\x43\x0a\1": "P", b"\x53\x02\x18": "M"}.get(r[:3], "?")
    match = re.fullmatch(r"P*(M.)P*(?:S.*)?", "".join(map(symbol, records)))
    if not match:
        return reject
    pair = data[8*match.start(1):8*match.end(1)]
    return (0, *struct.unpack("<3xHHxHH4x", pair))


def cases():
    rng = Random(155)
    def pack(seq):
        raw = bytearray(b"".join(palm.KINDS[k] + rng.randbytes(5) for k in seq))
        raw[7] = (raw[7] & 224) + len(seq) - 1
        return bytes(raw)
    for size in range(1, 7):
        for seq in product(range(4), repeat=size):
            yield 0, 0, pack(seq)
    for state, path in product(range(16), range(2)):
        yield state, path, pack([1, 2, 2, 0])
    for i, v in product(range(16), range(256)):
        raw = bytearray(pack([2, 0]))
        raw[i] = v
        yield 0, 1, bytes(raw)
    for size in range(2, 33):
        for position in range(size - 1):
            raw = pack([0]*position + [2, 3] + [1]*(size-position-2))
            yield 0, 0, raw
            yield 0, 0, raw[:-1]
            yield 0, 0, raw+b"\0" if size < 32 else b""
    for _ in range(512):
        yield rng.randrange(16), rng.randrange(2), pack(rng.choices(range(4), k=rng.randint(1, 32)))


def windows(work):
    for src, obj, pin in [
        ("../palm/palm.c", "palm.obj", "75d85b477b8c60fc78cf74e29c6c358e5dfad40b807fac495245d534fc63f171"),
        ("press.c", "press.obj", "9046930b9629e8c252e3b6b4ad4fa2647eef9617f763d321437f5b85870e2859"),
    ]:
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
             "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
             "/c", src, "/Fo"+obj], work)
        verify(boot.read(work, obj), pin)
        print(obj, pin)
    run(["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
         "/timestamp:0", "/wx", "/noimplib", "/export:venus_palm_batch", "/export:venus_press_decode",
         "/out:check.dll", "palm.obj", "press.obj"], work)
    image = verify(boot.read(work, "check.dll"),
                   "a2ec98f14b7863fbf554963cf548eb097abd27d4d1a50f930a9614e9ebd68160")
    from validation.links.replay import exports
    exports(run(["llvm-readobj", "--file-headers", "--coff-exports", "--coff-imports",
                 "check.dll"], work), ["venus_press_decode", "venus_palm_batch"])
    print("ARM64 no-entry PE", sha256(image).hexdigest())


def exercise(tmp):
    work = tmp/"validation/press"
    work.mkdir(parents=True)
    (tmp/"validation/palm").mkdir()
    for path in ("validation/press/press.h", "validation/press/press.c", "validation/palm/palm.c",
                 "validation/palm/palm.h", "validation/press/test_press.c"):
        (tmp/path).write_bytes(boot.read(ROOT/Path(path).parent, Path(path).name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    rows = []
    rejected = 0
    for state, path, data in cases():
        result = oracle(state, path, data)
        rejected += result[0] < 0
        rows.append("{%d,%d,%d,%d,%d,%d,%d,%d,{%s}},\n" % (state, path, len(data), *result,
                                              ",".join(map(str, data)) or "0"))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    verify(data, "a47e8dc0e28e83fa1280b40447a546f98f2ce7e2da857821cbb3fdf19d57e2a2")
    print("cases", len(rows), rejected, sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_press.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "press.c", "../palm/palm.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "press.c", "../palm/palm.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new in [
        ("4u << path", "4u << (1u-path)"),
        ("if (!data[at])", "if (0)"),
        ("pair || bytes", "bytes"),
        ("bytes - at < 16", "bytes - at <= 16"),
        ("at += 8;\n        }", "at += 0;\n        }"),
        ("p[1] << 8", "p[1] << 7"),
        ("pair + 3", "pair + 4"),
        ("pair + 5", "pair + 3"),
        ("pair + 8", "pair + 9"),
        ("pair + 10", "pair + 8"),
        ("== 0x53", "== 0x43"),
    ]:
        with mutant(work/"press.c", old, new):
            test(2)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    windows(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
