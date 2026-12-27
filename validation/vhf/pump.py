"""Run only the synthetic input scheduler, without a WDK or a VHF device."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "validation/vhf/"


def exercise(work):
    deps = ["integration/"+n+ext for n in ("queue", "fifo", "delivery", "touch_packet", "contact_frame")
            for ext in (".c", ".h")] + ["tools/finger.c", "tools/finger.h", BASE+"model.h", "tests/linux_start.S"]
    manifest = ""
    for name in deps + [BASE+n for n in ("pump.h", "pump.c", "test_pump.c")]:
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        data = boot.read(ROOT/Path(name).parent, dest.name)
        if name in deps:
            manifest += sha256(data).hexdigest()+"  "+name+"\n"
        dest.write_bytes(data)
    verify(manifest.encode(), "83841f5147a4fcf542d2f11b8c77e6e44d0b5224b10e767c3985fceafd481113")
    print("six-step words", 6**6, "full drains", 1, "failure positions", 32)
    flags = ["-DVENUS_PUMP_MODEL", "-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = BASE+"pump.c"
    inputs = [p for p in deps if p.endswith(".c")] + [BASE+"test_pump.c"]

    def prepare(cc, tag):
        objects = []
        for path in inputs:
            obj = tag+Path(path).stem+".o"
            run(cc + flags + ["-c", path, "-o", obj], work)
            objects.append(obj)
        return objects

    native = prepare(host, "h")
    arm = prepare(guest, "a")

    def test(code):
        run(host + flags + native + [source, "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + arm + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                                   source, "tests/linux_start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("if (!p || venus_return", "if (p && status && !p->queue.d.candidate.tip) "
         "p->queue.d.accepted = p->queue.d.candidate;\n    if (!p || venus_return", 7),
        ("if (!p || venus_ready", "if (p && p->queue.cursor && p->queue.cursor < p->queue.count && "
         "p->queue.d.phase == VENUS_WAIT) return 0;\n    if (!p || venus_ready", 11),
        ("q->d.phase != VENUS_READY", "q->d.phase == VENUS_WAIT", 6),
        ("q->cursor == q->count", "q->cursor > q->count", 2),
        ("q->d.phase != VENUS_READY", "q->d.phase == VENUS_STOP", 2),
        ("return 1;", "return 0;", 2),
        ("reportBuffer = q->d.packet", "reportBuffer = NULL", 3),
        ("sizeof q->d.packet", "sizeof q->d.packet - 1", 3),
        ("reportId = q->d.packet[0]", "reportId = 2", 3),
        ("head, tail, cuts)", "head, tail, cuts & 1u)", 5),
        ("serial, status)", "serial, status & 0xffff0000u)", 2),
        ("serial, status)", "serial, status & 0xffffu)", 7),
        ("serial, status)", "serial | 1u, status)", 2),
        ("p ? venus_gap(&p->queue.d) : -1", "p ? -1 : -1", 2),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "guest restoration")
    print("Linux ARM64 ELF", baseline)
    name = "model.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/DVENUS_PUMP_MODEL", "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    verify(obj, "52c654491f8ba2a76bf4355d33b061e222c1d017c5aa92ddaaa998f764fd36e6")
    check(obj[:2] == b"\x64\xaa", "ARM64 machine")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    defined = run(nm+["--defined-only", name], work).split()
    required = run(nm+["--undefined-only", name], work).split()
    check(defined == ["venus_pump_gap", "venus_pump_load", "venus_pump_ready", "venus_pump_result"],
          "synthetic definitions")
    check(required == ["__security_check_cookie", "__security_cookie", "venus_enqueue", "venus_gap",
                       "venus_next", "venus_ready", "venus_return"], "synthetic dependencies")
    print(name, sha256(obj).hexdigest(), defined, required)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
