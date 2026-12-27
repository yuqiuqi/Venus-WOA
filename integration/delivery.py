"""Explore bounded synthetic VHF custom-buffer traces, without Windows calls."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def histories():
    # Logical oracle uses a credit and an outstanding call independently.
    # Position zero means no live contact. An up retains the old X in the packet.
    def walk(path, credit=False, pending=False, seq=0, live=0, staged=0, x=0):
        for action in "RDMUSFPTGXNILB":
            valid = False
            c, p, n, a, b, pos = credit, pending, seq, live, staged, x
            if action == "R" and not credit:
                c = valid = True
            if action in "DMU" and credit and not pending and (action == "D") == (live == 0):
                c, p, n = False, True, seq + 1
                b = {"D": 5, "M": 9, "U": 0}[action]
                pos = b or live
                valid = True
            if action == "S" and pending:
                a, p, valid = staged, False, True
            phase = (int(c) + 2*int(p)) if valid else 4
            trace = path + action
            yield '{"%s",%d,%d,%d,%d,%d},\n' % (trace, phase, n, a, b, pos)
            if valid and len(trace) < 10:
                yield from walk(trace, c, p, n, a, b, pos)
    yield from walk("")

def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/test_delivery.c", "integration/delivery.h",
                 "integration/delivery.c", "integration/touch_packet.c",
                 "integration/touch_packet.h", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    rows = list(histories())
    data = "".join(rows).encode("ascii")
    verify(data, "decec7140b16965e9f32dca31b0b76f5bb0351a754b5e897b664da9bb53b0cda")
    (work/"integration/histories.inc").write_bytes(data)
    print(len(rows), "traces", sum(row.split(",")[1] == "4" for row in rows), "terminal")
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/delivery.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_delivery.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "integration/touch_packet.c",
                             "integration/contact_frame.c", "tools/finger.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "integration/touch_packet.c",
                             "integration/contact_frame.c", "tools/finger.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("d->phase = VENUS_STOP", "d->phase = VENUS_WAIT", 3),
        ("d->phase = VENUS_STOP;", "{ d->phase = VENUS_STOP; d->packet[0] = 0; }", 5),
        ("d->phase == VENUS_WAIT", "d->phase != VENUS_WAIT", 2),
        ("d->phase = VENUS_CALL_READY", "d->phase = VENUS_READY", 3),
        ("d->phase != VENUS_READY", "d->phase == VENUS_STOP", 2),
        (" || d->serial == UINT32_MAX", "", 7),
        ("sizeof d->packet", "61", 2),
        ("d->candidate = next;", "d->candidate = next; d->accepted = next;", 4),
        ("++d->serial", "d->serial += 2", 3),
        ("d->phase = VENUS_CALL;", "d->phase = VENUS_READY;", 3),
        ("d->phase != VENUS_CALL && ", "", 2),
        (" && d->phase != VENUS_CALL_READY", "", 2),
        ("d->serial != serial", "d->serial > serial", 2),
        ("status != 0", "status > 1", 2),
        ("d->serial == UINT32_MAX", "d->serial >= UINT32_MAX-1u", 12),
        ("d->serial != serial", "d->serial < serial", 2),
        ("status != 0", "status > 0xffff", 2),
        ("status != 0", "status == 0x103", 2),
        ("d->accepted = d->candidate;", "", 4),
        ("? VENUS_READY : VENUS_WAIT", "? VENUS_WAIT : VENUS_READY", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "delivery.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "5fadc07b805a0c079e4e9c5a7ce8b0f7b571102e784f3ce2c8f0dfbe6ccb8deb")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    defined = ["venus_gap", "venus_ready", "venus_return", "venus_stage"]
    needs = ["__security_check_cookie", "__security_cookie", "venus_touch_packet"]
    check(sorted(run(nm+["--defined-only", name], work).split()) == defined, "definitions")
    check(sorted(run(nm+["--undefined-only", name], work).split()) == needs, "dependencies")
    print(name, sha256(obj).hexdigest(), defined, needs)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
