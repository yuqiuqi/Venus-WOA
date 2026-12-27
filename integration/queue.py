"""Exercise the complete synthetic FIFO to delivery path."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/test_queue.c", "integration/queue.c",
                 "integration/queue.h", "integration/fifo.h", "integration/fifo.c", "integration/delivery.h",
                 "integration/delivery.c", "integration/touch_packet.c",
                 "integration/touch_packet.h", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.name, dest.name))
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/queue.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_queue.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "integration/fifo.c", "integration/delivery.c",
                             "integration/touch_packet.c",
                             "integration/contact_frame.c", "tools/finger.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "integration/fifo.c", "integration/delivery.c",
                             "integration/touch_packet.c",
                             "integration/contact_frame.c", "tools/finger.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("q->count = count;", "q->count = count; d->packet[0] = 0;", 22),
        ("d->phase != VENUS_WAIT", "d->phase == VENUS_STOP", 16),
        ("q->cursor != q->count", "q->cursor > q->count", 14),
        ("length += 8", "length += 4", 2),
        ("!= (int)length", "== 0", 21),
        ("trial = d->accepted", "trial = {0}", 12),
        ("end - start, &trial) < 1", "end - start, &trial) < -1", 7),
        ("q->end[count++] = (uint16_t)end", "q->end[count++] = (uint8_t)end", 9),
        ("start = end;", "start = end - 8;", 2),
        ("count > UINT32_MAX", "count >= UINT32_MAX", 18),
        ("count > UINT32_MAX", "count - 1 > UINT32_MAX", 18),
        ("q->cursor = 0;", "q->cursor += 0;", 11),
        ("q->count = count;", "q->count = count; d->accepted = trial;", 2),
        ("i >= q->count", "i + 1 >= q->count", 3),
        ("q->end[i-1]", "q->end[i]", 3),
        ("++q->cursor;", "q->cursor += 2;", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "queue.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]

    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    verify(obj, "ba081f6882100827ae1104a4bcbf5c1ceedf299a9c16e89a829025c854605a8a")
    defined = ["venus_enqueue", "venus_next"]
    needs = ["__security_check_cookie", "__security_cookie", "venus_contact_frame",
             "venus_fifo", "venus_gap", "venus_stage"]
    check(sorted(run(nm+["--defined-only", name], work).split()) == defined, "definitions")
    check(sorted(run(nm+["--undefined-only", name], work).split()) == needs, "dependencies")
    print(name, sha256(obj).hexdigest(), defined, needs)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
