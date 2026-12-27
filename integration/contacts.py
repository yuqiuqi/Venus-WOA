"""Logical frame oracle for synthetic, already delimited finger changes."""
from hashlib import sha256
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from tools import boot, finger
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def sample(kind, slot, x=0, y=0, tag=1):
    return bytes([kind*16+3, slot*16+tag]) + (x + y*4096).to_bytes(3, "little") + bytes(3)


def project(active, records):
    # Oracle works on logical changes before wire packing.
    updates = {}
    for kind, slot, x, y in records:
        if slot in updates or slot not in range(10):
            return None
        if kind == 3 and slot in active:
            updates[slot] = None
        elif ((kind == 1 and slot not in active) or (kind == 2 and slot in active)) and (
                x in range(1440) and y in range(3200)):
            updates[slot] = (x, y)
        else:
            return None
    return {**active, **updates}


def frame(points, old=None):
    old = old or {}
    tip = sum(2**i for i, point in points.items() if point is not None)
    reported = sum(2**i for i in points)
    words = [0]*10
    for i, point in points.items():
        x, y = point if point is not None else old[i]
        words[i] = x*65536 + y
    return tip, reported, words


def vectors():
    empty = frame({})
    full = {i: (i, i+1) for i in range(10)}
    for initial in ({}, full, {0: (0, 0), 9: (1439, 3199)}):
        for kind in range(16):
            for slot in range(16):
                for x, y in [(0, 0), (1439, 3199), (1440, 0), (0, 3200), (4095, 4095)]:
                    yield initial, [(kind, slot, x, y)]
    for kind in (1, 2, 3):
        for tag in sorted(set(range(16)) - {1}):
            yield frame({} if kind == 1 else full), sample(kind, 0, tag=tag), None
    yield empty, b"".join(sample(1, i) for i in range(11)), None
    yield empty, sample(1, 0)+sample(1, 1)+sample(1, 2, 1440), None
    yield empty, sample(1, 0)+sample(3, 11, tag=5), None
    yield frame(full), sample(3, 0)+sample(1, 0), None
    for n in range(81):
        if not n or n % 8:
            yield empty, b"".join(sample(1, i) for i in range(10))[:n], None
    for bit in range(10, 16):
        for tip, reported in [(0, 1 << bit), (1 << bit, 1 << bit)]:
            yield (tip, reported, [0]*10), sample(1, 0), None
    for tip, reported, word in [(1, 0, 0), (0, 0, 1), (1, 1, 1440 << 16), (0, 1, 3200)]:
        yield (tip, reported, [word]+[0]*9), sample(1, 1), None
    yield frame({0: None}, full), sample(1, 1), {1: (0, 0)}
    yield full, [(3, i, 4095, 4095) for i in reversed(range(10))]
    yield {}, [(1, i, 1, 1) for i in range(10)]
    yield full, [(2, 0, 1, 2), (2, 0, 2, 3)]
    yield {}, [(1, 0, 1, 2), (3, 0, 0, 0)]
    rng = random.Random(8350)
    for i in range(1024):
        active = {j: (rng.randrange(1440), rng.randrange(3200))
                  for j in range(10) if rng.randrange(2)}
        changes = [(rng.choice((2, 3)) if j in active else 1, j,
                    rng.randrange(1440), rng.randrange(3200))
                   for j in rng.sample(range(10), rng.randrange(1, 11))]
        if i % 2 and len(changes) < 10:
            changes.append(changes[0])
        yield active, changes


def serialize(state):
    tip, reported, words = state
    return "{%d,%d,{%s}}" % (tip, reported, ",".join(map(str, words)))


def matrix():
    for record in vectors():
        if len(record) == 2:
            active, changes = record
            before = frame(active)
            data = b"".join(sample(*change) for change in changes)
            expected = project(active, changes)
        else:
            before, data, expected = record
            active = {}
        count = -1 if expected is None else len(expected)
        after = frame(expected or {}, active)
        yield "{%s,{%s},%d,%d,%s},\n" % (serialize(before), ",".join(map(str, data)) or "0",
                                          len(data), count, serialize(after))

def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/contact_frames.c", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    rows = list(matrix())
    check(len(rows) == 5005, "case count")
    data = "".join(rows).encode("ascii")
    (work/"integration/frames.inc").write_bytes(data)
    print("cases", len(rows), "input", sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/contact_frame.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/contact_frames.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "tools/finger.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "tools/finger.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("!bytes || ", "", 4),
        ("bytes > 80", "bytes >= 80", 4),
        ("bytes % 8", "bytes % 2", 4),
        ("reported > 1023", "reported > 32767", 4),
        ("previous->tip & ~previous->reported", "0", 4),
        (">= 1440", "> 1440", 4),
        (">= 3200", "> 3200", 4),
        ("&& xy", "&& 0", 4),
        ("next.xy[i] = 0", "next.xy[i] = xy", 5),
        ("slot >= 10", "slot >= 9", 4),
        ("(event[1] & 15) != 1", "(event[1] & 15) > 1", 4),
        ("if (seen & bit)", "if (0)", 4),
        ("if (!(next.tip & bit))\n                return", "if (0)\n                return", 4),
        ("entering == !!", "entering != !!", 3),
        ("next.reported = next.tip", "next.reported = 0", 4),
        ("next.reported | seen", "next.tip", 3),
        ("*out = next", "*out = *previous", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    for src, name, pin, defined, needed in [
        ("tools/finger.c", "finger.obj", finger.COFF, "venus_finger", []),
        (source, "client.obj", "2c75507f096a6776fd36930c490fea629ed06ebff614201c15934040145ae53e",
         "venus_contact_frame", ["__security_check_cookie", "__security_cookie", "venus_finger"]),
    ]:
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
             "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
             "/c", src, "/Fo"+name], work)
        obj = verify(boot.read(work, name), pin)
        check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
        nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
        check(run(nm+["--defined-only", name], work).split() == [defined], "definition")
        check(sorted(run(nm+["--undefined-only", name], work).split()) == needed, "dependencies")
        print(name, pin, "needs", needed)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
