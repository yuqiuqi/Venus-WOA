"""Compare a fictional HID fixture with a parallel touch packet encoder."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from integration.contacts import frame, project, sample, serialize, vectors
from integration.packets import array
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def decode(data):
    """Only the unsigned short items used in our test descriptor."""
    check(len(data) <= 651, "fault corpus bound")
    pos = 0
    usage = None
    state, saved, path, records = {}, [], [], []
    while pos < len(data):
        prefix = data[pos]
        pos += 1
        width = prefix & 3
        check(pos+width <= len(data), "truncated")
        value = int.from_bytes(data[pos:pos+width], "little")
        pos += width
        if prefix in (0x05, 0x15, 0x25, 0x26, 0x35, 0x45, 0x55, 0x65, 0x75, 0x85, 0x95):
            state[prefix >> 4] = value
        elif prefix == 0xa4:
            check(not saved, "nested push")
            saved.append(state.copy())
        elif prefix == 0xb4:
            check(saved, "unpaired pop")
            state = saved.pop()
        elif prefix == 0x09:
            check(usage is None, "duplicate usage")
            usage = (state.get(0), value)
        elif prefix == 0xa1:
            check(usage is not None and len(path) < 3, "collection")
            path.append((usage, value))
            records.append(("begin", usage, value))
            usage = None
        elif prefix == 0xc0:
            check(path and usage is None, "unpaired end")
            path.pop()
            check(path or pos == len(data), "trailing item")
            records.append(("end",))
        elif prefix in (0x81, 0xb1):
            check(path and state.get(9) == 1 and state.get(1) == 0, "count or minimum")
            scale = tuple(state.get(i) for i in (3, 4, 5, 6))
            records.append((prefix, state.get(8), usage, value, state.get(7), state.get(2), scale))
            usage = None
        else:
            raise ValueError("unexpected item")
    check(not path and not saved and usage is None, "unfinished")
    plain = (None,)*4
    finger = [
        ("begin", (13, 34), 2),
        (129, 1, (13, 66), 2, 1, 1, plain),
        (129, 1, None, 3, 7, 1, plain),
        (129, 1, (13, 81), 2, 8, 9, plain),
        ("begin", (1, 1), 0),
        (129, 1, (1, 48), 2, 16, 1439, (0, 10, 0, 17)),
        (129, 1, (1, 49), 2, 16, 3199, (0, 20, 0, 17)),
        ("end",), ("end",),
    ]
    check(records == [("begin", (13, 4), 1)] + finger*10 + [
        (129, 1, (13, 84), 2, 8, 10, plain),
        (177, 2, (13, 85), 2, 8, 10, plain),
        ("end",),
    ], "report layout")
    return [(row[4], row[5]) for row in records if row[0] == 129]


def reject(data):
    try:
        decode(data)
    except ValueError:
        return
    raise AssertionError("accepted modified fixture")


def pack_report(fields, active, expected):
    values = []
    for slot, point in sorted(expected.items()):
        x, y = active[slot] if point is None else point
        values.extend([int(point is not None), 0, slot, x, y])
    values.extend([0]*(len(fields)-1-len(values)))
    values.append(len(expected))
    result, shift = 1, 8
    for (width, limit), value in zip(fields, values, strict=True):
        check(0 <= value <= limit < 1 << width, "field range")
        result |= value << shift
        shift += width
    check(shift == 496, "input length")
    return result.to_bytes(62, "little")


def matrix(fields):
    for record in vectors():
        if len(record) == 2:
            active, changes = record
            before = frame(active)
            data = b"".join(sample(*change) for change in changes)
            expected = project(active, changes)
        else:
            before, data, expected = record
            active = {}
        packet = b"" if expected is None else pack_report(fields, active, expected)
        yield "{%s,%s,%d,%d,%s,%s},\n" % (
            serialize(before), array(data), len(data), len(packet) or -1,
            serialize(frame(expected or {}, active)), array(packet))


def fixture(work):
    source = "integration/test_synthetic_hid.c"

    def compile_one(target):
        run(["clang", "-target", target, "-ffreestanding", "-std=c11", "-Wall", "-Werror",
             "-c", source, "-o", "fixture.o"], work)
        section = ".rdata" if "windows" in target else ".rodata"
        run(["llvm-objcopy", "--dump-section", section+"=raw", "fixture.o", "copy.o"], work)
        return boot.read(work, "raw")

    for target in ("x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-pc-windows-msvc"):
        raw = compile_one(target)
        fields = decode(raw)
        verify(raw, "e69e85b8eb05d255527b88875dea781e8735a1a968b5443d50eb999a90176c9e")
    for i in range(len(raw)):
        reject(raw[:i])
        for bit in range(8):
            reject(raw[:i]+bytes([raw[i] ^ (1 << bit)])+raw[i+1:])
    for extra in (b"\xc0", b"\xa4", b"\x09", b"\x09\x22", b"\x05\x0d"):
        reject(raw+extra)
    print("prefixes", len(raw), "bit flips", 8*len(raw), "suffixes", 5)
    for old, new in [
        ("0x09, 0x22", "0x09, 0x21"),
        ("0x09, 1, 0xa1, 0", "0x09, 1, 0xa1, 1"),
        ("0x75, 7", "0x75, 6"),
        ("0x9f, 0x05", "0x9e, 0x05"),
        ("0x65, 0x11", "0x65, 0x13"),
        ("0x45, 20", "0x45, 10"),
        ("0x85, 2", "0x85, 1"),
        ("0xb1, 2", "0x81, 2"),
    ]:
        with mutant(work/source, old, new):
            reject(compile_one("aarch64-pc-windows-msvc"))
    print("synthetic descriptor", len(raw), sha256(raw).hexdigest())
    return fields


def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/test_packets.c", "integration/touch_packet.c",
                 "integration/touch_packet.h", "tests/linux_start.S", "integration/test_synthetic_hid.c"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    rows = list(matrix(fixture(work)))
    check(len(rows) == 5005, "case count")
    data = "".join(rows).encode("ascii")
    verify(data, "4c3c22fe49b2b702eec151909c54e23135e8ace773ad1ef666f352e3f0726b71")
    (work/"integration/packets.inc").write_bytes(data)
    print("cases", len(rows), "input", sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/touch_packet.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_packets.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "integration/contact_frame.c", "tools/finger.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "integration/contact_frame.c", "tools/finger.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("out[1] = 10", "out[1] = 9", 4),
        ("out[0] = 2", "out[0] = 1", 4),
        ("out[0] = 1", "out[0] = 0", 7),
        ("next.reported", "next.tip", 7),
        ("(uint8_t)id", "(uint8_t)(id+1)", 7),
        ("xy >> 16", "xy >> 8", 7),
        ("xy >> 8", "xy >> 16", 7),
        ("(uint8_t)count", "(uint8_t)(count-1)", 7),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "packet.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "854707068753b3a83cbd131fd5be7f4751081cc446327c92b79adcd1107e85cc")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    defined = ["venus_touch_max", "venus_touch_packet"]
    needs = ["__security_check_cookie", "__security_cookie", "venus_contact_frame"]
    check(sorted(run(nm+["--defined-only", name], work).split()) == defined, "definitions")
    check(sorted(run(nm+["--undefined-only", name], work).split()) == needs, "dependencies")
    print(name, sha256(obj).hexdigest(), defined, needs)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
