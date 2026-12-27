"""Run only the synthetic feature adapter, without a WDK or a VHF device."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "validation/vhf/"


def exercise(work):
    for name in ("integration/contact_frame.c", "integration/contact_frame.h", "tools/finger.c",
                 "tools/finger.h", "integration/touch_packet.c", "integration/touch_packet.h",
                 "tests/linux_start.S", BASE+"test_feature.c", BASE+"model.h",
                 BASE+"synthetic.c", BASE+"feature.inc"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(boot.read(ROOT/Path(name).parent, dest.name))
    print("outer cases", 256*7*3*5*6, "nested pairs", 256)
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = BASE+"synthetic.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", BASE+"test_feature.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "integration/touch_packet.c", "integration/contact_frame.c", "tools/finger.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "integration/touch_packet.c", "integration/contact_frame.c", "tools/finger.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("if (!op)", "if (!op && packet)", 3),
        ("if (!op)", "if (!op && !packet)", 3),
        ("return VENUS_FINISH(op, status);",
         "if (packet) { packet->reportBufferLen = 0; } return VENUS_FINISH(op, status);", 4),
        ("return VENUS_FINISH(op, status);",
         "if (packet) { packet->reportBuffer = NULL; } return VENUS_FINISH(op, status);", 4),
        ("return VENUS_FINISH(op, status);",
         "if (packet) { packet->reportId = 0; } return VENUS_FINISH(op, status);", 4),
        ("reportBufferLen == 2", "reportBufferLen >= 2", 4),
        ("reportBufferLen == 2", "reportBufferLen <= 2", 4),
        ("packet->reportBufferLen == 2", "(uint8_t)packet->reportBufferLen == 2", 4),
        ("reportId != 2", "reportId != 1", 4),
        ("STATUS_NOT_SUPPORTED", "STATUS_INVALID_PARAMETER", 4),
        ("status = STATUS_INVALID_PARAMETER", "status = STATUS_SUCCESS", 4),
        ("reportBuffer, 2", "reportBuffer, 1", 4),
        ("status = STATUS_SUCCESS", "status = STATUS_NOT_SUPPORTED", 4),
        ("return VENUS_FINISH(op, status);", "VENUS_FINISH(op, status); return status;", 4),
        ("return VENUS_FINISH(op, status);", "VENUS_FINISH(op, status); return VENUS_FINISH(op, status);", 4),
        ("return VENUS_FINISH(op, status);", "return status;", 4),
        ("return VENUS_FINISH(op, status);",
         "uint8_t *b = packet ? packet->reportBuffer : NULL; "
         "NTSTATUS rc = VENUS_FINISH(op, status); if (b && !status) b[0] = 2; return rc;", 4),
    ]:
        with mutant(work/BASE/"feature.inc", old, new):
            test(code)
    check(test(0) == baseline, "guest restoration")
    print("Linux ARM64 ELF", baseline)
    name = "model.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    verify(obj, "a26ab2cd1e4e618a85cd4ea304fce475ba84d448008c1bdc8a844dace79b041c")
    check(obj[:2] == b"\x64\xaa", "ARM64 machine")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    defined = run(nm+["--defined-only", name], work).split()
    required = run(nm+["--undefined-only", name], work).split()
    check(defined == ["venus_get_feature"] and required == ["mock_finish", "venus_touch_max"],
          "synthetic symbols")
    print(name, sha256(obj).hexdigest(), defined, required)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
