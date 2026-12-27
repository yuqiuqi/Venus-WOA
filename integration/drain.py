"""Compare two discharge hypotheses with synthetic time-to-empty observations."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack, unpack
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def cases():
    # Input rates are mathematical magnitudes here, before encoding.
    for profile, prop in [(1, 21), (2, 20)]:
        for energy, current, request in [
            (1000, 500, 1000), (0, 1, 0), (1, 3601, 3602),
            (1, 7, 0), (1, 1, 1), (0xfffffffe, 7200, 14400),
            (0xfffffffe, 1, 7200), (0xfffffffe, 7200, 1),
            (0xfffffffe, 2147483647, 2147483647), (0xffffffff, 7200, 0),
            (286331153, 240, 7200), (286331153, 7200, 240),
            (119304647, 100, 0), (119304648, 100, 0),
        ]:
            for seconds in [0, 1, 7, 514, 515, 3600, 7200, 2147483647, 2147483648, 0xffffffff]:
                yield profile, prop, energy, current, request, seconds

        rng = Random(8350)
        for i in range(1024):
            energy = rng.randrange(1 << 32)
            current = rng.randrange(1, 1 << 31)
            request = rng.choice([0, rng.randrange(1, 1 << 31)])
            rate = current if i % 2 or not request else request
            yield profile, prop, energy, current, request, int(Fraction(energy*3600, rate)) % 2**32


def vectors():
    for profile, prop, energy, current, request, seconds in cases():
        words = [13, 13, 2, 0, energy, -current % 2**32, -request % 2**32]
        frame = pack("<6I", 32778, 1, 48, prop, seconds, 0)
        yield profile, words, frame
    base = [13, 13, 2, 0, 1000, 2**32-500, 2**32-1000]
    frame = pack("<6I", 32778, 1, 48, 21, 3600, 0)
    for profile in (1, 2):
        yield profile, base, pack("<6I", 32778, 1, 48, 20, 3600, 0)
    for offset in range(24):
        yield 1, base, frame[:offset]+bytes([frame[offset] ^ 1])+frame[offset+1:]
    for profile in [0, 2, 3, 0xffffffff]:
        yield profile, base, frame
    yield 1, [0, 0]+base[2:], frame
    for i in range(7):
        for value in [0, 1, 2, 3, 4, 8, 10, 0x7fffffff, 0x80000000, 0x80000001, 0xffffffff]:
            yield 1, base[:i]+[value]+base[i+1:], frame


def expected(profile, words, frame):
    tag, now, flags, relative, energy, _, _ = words
    rate, at = unpack("<ii", pack("<II", *words[-2:]))
    if (not tag or tag != now or flags != 2 or relative or energy == 0xffffffff
            or not -2147483647 <= rate < 0 or not -2147483647 <= at <= 0):
        return -1
    owner, kind, op, prop, seconds, status = unpack("<6I", frame)
    if ((profile, prop) not in {(1, 21), (2, 20)} or (owner, kind, op, status) != (32778, 1, 48, 0)
            or seconds >= 2**31):
        return -1
    a, b = [int(Fraction(energy * 3600, -r)) for r in (rate, at or rate)]
    if max(a, b) >= 0xffffffff:
        return -1
    return int(seconds == a) + 2 * int(seconds == b)


def matrix():
    for profile, words, frame in vectors():
        yield "{%du,{%s},{%s},%d},\n" % (
            profile, ",".join(str(x)+"u" for x in words),
            ",".join(map(str, frame)), expected(profile, words, frame))


def exercise(work):
    for name in ("integration/drain.c", "integration/drain.h", "integration/test_drain.c",
                 "integration/requirements.h", "integration/venus_offline.h",
                 "platform_checks/model/model.c", "tests/linux_start.S",
                 *(f"tools/{s}.h" for s in "battery buttons camera finger gamut gpi h4 haptic layout nfc panel pci_intx rtc storage swr tm7 ufs_clock usb_irq".split())):
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.relative_to(work), dest.name))
    rows = list(matrix())
    data = "".join(rows).encode("ascii")
    verify(data, "26b119ff2476fbab675eb437dd342c981fb214323a638b88f030db1c463c3887")
    (work/"integration/drain.inc").write_bytes(data)
    print(len(rows), "cases", sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/drain.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_drain.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "platform_checks/model/model.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "platform_checks/model/model.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count != 7", "count < 7", 1),
        ("count != 7", "count > 7", 2),
        ("profile, 5,", "profile, 4,", 3),
        ("!v[0] || ", "", 3),
        ("v[0] != v[1] || ", "", 3),
        ("v[2] != 2", "!(v[2] & 2)", 3),
        ("v[3] != 0", "v[3] > 1", 3),
        (" || v[4] == UINT32_MAX", "", 3),
        ("v[5] <=", "v[5] <", 3),
        ("v[6] <=", "v[6] <", 3),
        ("reply[16]", "reply[17]", 3),
        ("seconds > INT32_MAX", "seconds >= INT32_MAX", 3),
        ("0u - v[6]", "0u - v[5]", 3),
        ("3600u", "3601u", 3),
        ("(uint64_t)v[4]", "v[4]", 3),
        ("a >= UINT32_MAX", "a > UINT32_MAX", 3),
        ("b >= UINT32_MAX", "b > UINT32_MAX", 3),
        ("(b == seconds) << 1", "(b == seconds)", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "drain.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "59e236f2be88f5922133a137481d2d69918905c2ff55bf1824a3f30d44956850")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(run(nm+["--defined-only", name], work).split() == ["venus_drain"], "definition")
    check(run(nm+["--undefined-only", name], work).split() == ["venus_battery_shape"], "dependency")
    print(name, sha256(obj).hexdigest(), "venus_drain requires venus_battery_shape")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
