"""Exercise a detached parallel contact packet layout."""
from hashlib import sha256
from pathlib import Path
from struct import pack
from .contacts import frame, project, sample, serialize, vectors
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def array(data):
    return "{" + (",".join(map(str, data)) or "0") + "}"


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
        packet = b""
        if expected is not None:
            contacts = []
            for slot, point in sorted(expected.items()):
                x, y = active[slot] if point is None else point
                contacts.append(pack("<BBHH", point is not None, slot, x, y))
            packet = b"\x01" + b"".join(contacts).ljust(60, b"\0") + bytes([len(contacts)])
        yield "{%s,%s,%d,%d,%s,%s},\n" % (
            serialize(before), array(data), len(data), len(packet) or -1,
            serialize(frame(expected or {}, active)), array(packet))


def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/test_packets.c", "integration/touch_packet.c",
                 "integration/touch_packet.h", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    rows = list(matrix())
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
        ("length != 2", "length < 2", 2),
        ("length != 62", "length < 62", 2),
        ("out[1] = 10;", "out[1] = 10; out[2] = 0;", 4),
        ("out[1] = 10", "out[1] = 9", 4),
        ("out[0] = 2", "out[0] = 1", 4),
        ("count > 10", "count >= 10", 5),
        ("out[0] = 1", "out[0] = 0", 7),
        ("id < 10", "id < 9", 7),
        ("next.reported", "next.tip", 7),
        ("next.tip >> id", "next.reported >> id", 7),
        ("(uint8_t)id", "(uint8_t)(id+1)", 7),
        ("xy >> 16", "xy >> 8", 7),
        ("xy >> 24", "xy >> 16", 7),
        ("(uint8_t)xy;", "(uint8_t)(xy >> 8);", 7),
        ("xy >> 8", "xy >> 16", 7),
        ("at < 61", "at < 60", 7),
        ("(uint8_t)count", "(uint8_t)(count-1)", 7),
        ("*state = next;", "", 6),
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
