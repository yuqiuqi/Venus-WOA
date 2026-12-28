"""Offline V04 staging differential. Never loads Windows code."""
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import delivery, frames, signatures
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, require, run
from tools.ufs import verify
from validation.map_windows.replay import silent

SOURCE = "integration/checked_stage.c"
BASE = ["tools/finger.c", "integration/contact_frame.c", "integration/touch_packet.c",
        "integration/delivery.c"]
PINS = [
    "10d34b13109202b815c0e751affa0b71be57906109a334ddeedab403d7a1187b",
    "f067bdd6b5d77a12bbb19cf7120460f0bd9b6c5b66804cc795559590bede9ad3",
    "5482a0120b6c2c8741dfc1d31f809a21100d368a68d837a07d0af2bf67f216ef",
    "3db751f4def9fcb45bcb9cd643d1467339c339ae88ebd2fb6c821d7f03d454b7",
    "6fd4814f4ca653b7c75193bd8c34da5eacacb3bd526a8ca17d43d3310f33a306",
]


def prepare(work):
    manifest = ""
    files = [name[:-1]+ext for name in (BASE[3], BASE[1], BASE[2]) for ext in ("c", "h")]
    files += [BASE[0], "tools/finger.h",
             "integration/test_delivery.c", "integration/delivery.py", "tests/linux_start.S"]
    for name in files + [SOURCE, "integration/checked_stage.h", "integration/test_checked_stage.c"]:
        dest = work/name
        dest.parent.mkdir(exist_ok=True)
        data = boot.read(ROOT/Path(name).parent, dest.name)
        if name in files:
            manifest += sha256(data).hexdigest()+"  "+name+"\n"
        dest.write_bytes(data)
    verify(manifest.encode(), "8e5a2a40ae4cedf0baef145b39c9dd9b5ae3020a43e868ec2a9ddc6358c01843")
    data = "".join(delivery.histories()).encode("ascii")
    verify(data, "decec7140b16965e9f32dca31b0b76f5bb0351a754b5e897b664da9bb53b0cda")
    (work/"integration/histories.inc").write_bytes(data)
    (work/"combined.c").write_text("".join(f'#include "{p}"\n' for p in BASE+[SOURCE]))
    print("Delivery traces", len(data.splitlines()))


def linux(work):
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    native = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, tag in [(native, "host"), (arm, "guest")]:
        run(cc+flags+["-c", "integration/test_checked_stage.c", "-o", tag+"field.o"], work)
        # Redirect only the test caller. Both staging functions remain available.
        run(cc+flags+["-Dvenus_stage=venus_stage_checked", "-c", "integration/test_delivery.c",
                      "-o", tag+"trace.o"], work)

    def exercise(which, status):
        run(native+flags+["host"+which+".o", "combined.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, status)
        run(arm+flags+["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                       "guest"+which+".o", "combined.c", "tests/linux_start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, status)
        return sha256(elf).hexdigest()

    baseline = [exercise(k, 0) for k in ("field", "trace")]
    for old, new, code in [
        ("d->phase != VENUS_READY || ", "", 42),
        ("d->phase != VENUS_READY", "(d->phase != VENUS_READY && d->phase != VENUS_CALL)", 44),
        ("d->phase != VENUS_READY", "(d->phase != VENUS_READY && d->phase != VENUS_CALL_READY)", 44),
        (" || d->serial == UINT32_MAX", "", 42),
        ("d->candidate.tip != d->accepted.tip ||", "", 41),
        ("d->candidate.reported != d->accepted.reported", "0", 41),
        ("i < 10", "i < 9", 41),
        ("&d->candidate, events", "&d->accepted, events", 43),
        ("sizeof d->packet", "61", 43),
        ("++d->serial", "d->serial += 2", 43),
        ("d->phase = VENUS_CALL", "d->phase = VENUS_WAIT", 43),
        ("!= 62)", "== 0)", 45),
    ]:
        with mutant(work/SOURCE, old, new):
            exercise("field", code)
    require([exercise(k, 0) for k in ("field", "trace")] == baseline, "restore")
    print("Linux ARM64 tests", *baseline)


def inspect(work, source, pin):
    obj = "helper.obj"
    flags = signatures.CL + ["/GS", "/Oy-", "/clang:-funwind-tables", "/clang:-Wmissing-prototypes"]
    usage = work/(Path(source).stem+".su")
    require(not usage.exists(), "stale usage")
    for extra in ([], ["/clang:-fstack-usage"]):
        run(flags+extra+[source, "/Fo"+obj], work)
        verify(boot.read(work, obj), pin)
        if not extra:
            (work/obj).unlink()
    code = run(["llvm-objdump", "-d", "--no-show-raw-insn", obj], work)
    listing = run(["llvm-objdump", "-dr", "--no-show-raw-insn", obj], work)
    # For these pinned objects match every branch relocation to BL at
    # the same offset. A B relocation alone cannot establish nesting.
    cookie = "__security_check_cookie"
    expected = {
        "venus_contact_frame": [cookie] + ([] if source == "combined.c" else ["venus_finger"]),
        "venus_touch_packet": ["venus_contact_frame", cookie],
        "venus_stage": ["venus_touch_packet", cookie],
        "venus_stage_checked": ["venus_touch_packet"],
    }
    blocks = re.split(r"(?m)^[0-9a-f]{16} <(\w+)>:\n", listing)
    for name, body in zip(blocks[1::2], blocks[2::2], strict=True):
        require(not re.search(r":\s+(br|blr)\s", body), "indirect branch")
        calls = re.findall(r"^\s*([0-9a-f]+):\s+bl\s", body, re.M)
        targets = re.findall(r"^\s*([0-9a-f]+):\s+IMAGE_REL_ARM64_BRANCH26\s+(\w+)$", body, re.M)
        require([int(a, 16) for a in calls] == [int(a, 16) for a, _ in targets] and
                [s for _, s in targets] == expected.get(name, []), "call sites")
    info = run(["llvm-readobj", "--unwind", obj], work)
    _, spans = frames.inspect(code, info, True)
    parts = re.split(r"(?m)^[0-9a-f]{16} <(\w+)>:\n", code)
    functions = dict(zip(parts[1::2], parts[2::2], strict=True))
    require(blocks[1::2] == list(functions), "relocation listing")
    sizes = {}
    for line in usage.read_text().splitlines():
        hit = re.fullmatch(r"[^:]+:\d+:(\w+)\t(\d+)\tstatic", line)
        require(hit and hit[1] not in sizes, "usage format")
        sizes[hit[1]] = int(hit[2])
    require(sizes.keys() == functions.keys(), "function set")
    require({s[0] for s in spans} == {k for k in sizes if sizes[k]}, "stack set")
    for name, body in functions.items():
        changes = re.findall(r"\bsub\s+sp, sp, #0x([0-9a-f]+)", body)
        require([int(n, 16) for n in changes] == ([sizes[name]] if sizes[name] else []), name)
    decoded = [int(v) for v in re.findall(r"; sub sp, #(\d+)", info)]
    require(decoded == [sizes[s[0]] for s in spans], "unwind allocation")
    if source == "combined.c":
        require(signatures.undefined(work, obj) == ["__security_check_cookie", "__security_cookie"],
                "cookie dependencies")
    (work/obj).unlink()
    return sizes


def main(work):
    for tool in ("clang", "llvm-objdump", "llvm-readobj", "llvm-nm"):
        require("19.1.7" in run([tool, "--version"], work), tool)
    prepare(work)
    linux(work)
    normal = {}
    for source, pin in zip(BASE, PINS[:-1], strict=True):
        normal.update(inspect(work, source, pin))
    together = inspect(work, "combined.c", PINS[-1])
    for sizes, entry in ((normal, "venus_stage"), (together, "venus_stage"),
                         (together, "venus_stage_checked")):
        values = [sizes[k] for k in [entry, "venus_touch_packet", "venus_contact_frame", "venus_finger"]]
        print(entry, values, sum(values))
    print("Combined COFF", PINS[-1])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
