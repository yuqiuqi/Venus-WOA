"""Compare detached VHF observations with independent partial orders."""
from hashlib import sha256
from itertools import permutations
from math import factorial
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "validation/vhf/"


def vectors(work):
    # One start, two independent chains (input and feature), three closing events.
    ranks = []
    for middle in permutations(range(2, 8)):
        if not (middle.index(3) < middle.index(4) < middle.index(5)
                and middle.index(6) < middle.index(7)):
            continue
        order = (1, *middle, 8, 9, 10)
        ranks.append(sum(factorial(9-i)*sum(k < j for k in order[i+1:])
                         for i, j in enumerate(order)))
    check(len(set(ranks)) == 60 and ranks == sorted(ranks), "linear extensions")
    data = ",".join(map(str, ranks)).encode("ascii")
    (work/BASE/"ranks.inc").write_bytes(data)
    print("accepted ranks", len(ranks), sha256(data).hexdigest())

    cases = {}
    def put(seq, result):
        check(0 < len(seq) <= 16 and cases.setdefault(seq, result) == result, "fixture")
    for seq in [(8,9,10), (1,2,8,9,10), (1,3,260,3,261,2,516,517,8,9,10),
                (1,262,263,2,518,519,8,9,10), (1,2,3,8,9,10),
                (1,3,260,262,2,263,261,8,9,10)]:
        for i in range(1, len(seq)):
            put(seq[:i], 0)
        put(seq, 1)
        for byte in range(256):
            put(seq+(byte,), -1)
        for i, word in enumerate(seq):
            for bit in range(8, 16):
                put(seq[:i]+(word ^ (1 << bit),)+seq[i+1:], -1)
    for seq in [(0,), (11,), (255,), (2,), (3,), (262,), (1,1), (1,2,2), (1,8),
                (1,3,3), (1,260), (1,3,516), (1,3,260,3,516), (1,261), (1,5),
                (1,3,260,517), (1,3,260,261,3,260), (1,262,518), (1,262,519),
                (1,263), (1,7), (1,262,263,262), (1,2,262,8), (1,2,3,260,8),
                (8,1), (8,8), (8,3), (8,262), (9,), (8,10), (8,9,9), (8,9,3),
                (1,2,9), (1,2,10), (1,2,8,10), (1,2,8,9,262)]:
        put(seq, -1)
    data = "".join("{%d,%d,{%s}},\n" % (rc, len(seq), ",".join(map(str, seq)))
                   for seq, rc in sorted(cases.items())).encode("ascii")
    (work/BASE/"traces.inc").write_bytes(data)
    print("additional traces", len(cases), sha256(data).hexdigest())


def exercise(work):
    units = ["integration/"+n for n in ("queue", "contact_frame", "touch_packet", "fifo", "delivery")]
    units.append("tools/finger")
    related = [n+".c" for n in units] + [BASE+"synthetic.c"]
    for name in related + [n+".h" for n in units] + ["tests/linux_start.S"] + [
            BASE+n for n in ("model.h", "feature.inc", "life.h", "life.c", "test_life.c")]:
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(boot.read(ROOT/Path(name).parent, dest.name))
    vectors(work)
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = BASE+"life.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", BASE+"test_life.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, *related, "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, *related, "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count > 64", "count >= 64", 1),
        ("count > 64", "count > 65", 1),
        ("if (id &&", "if (0 &&", 2),
        ("phase != STARTING && phase != RUNNING", "phase != RUNNING", 1),
        ("kind >= LIFE_READY", "kind > LIFE_READY", 2),
        ("if (ready)", "if (ready > 1)", 2),
        ("!ready || ", "", 2),
        ("!ready || submitting || id", "!ready || id", 2),
        ("id != reports + 1", "id == 0", 2),
        ("!submitting || ", "", 2),
        ("id != submitting", "id == 0", 2),
        ("if (servicing || id", "if (id", 2),
        ("id != features + 1", "id == 0", 2),
        ("!servicing || ", "", 2),
        ("id != servicing", "id == 0", 2),
        ("phase != CREATED && phase != RUNNING", "phase != RUNNING", 2),
        ("|| submitting || servicing", "|| servicing", 2),
        ("|| submitting || servicing", "|| submitting", 2),
        ("phase != DELETING", "phase == CLEANED", 2),
        ("phase == CLEANED &&", "phase >= DELETING &&", 2),
        ("i + 1 == count", "i + 1 <= count", 2),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    name = "life.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    verify(obj, "9ca0f178c1c14f4446d32ca2dedd9da499292d3285fd9bb0d0742b6a6e597045")
    check(obj[:2] == b"\x64\xaa", "ARM64 machine")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    defined = run(nm+["--defined-only", name], work).split()
    required = run(nm+["--undefined-only", name], work).split()
    check(defined == ["venus_life"] and not required,
          "synthetic symbols")
    print(name, sha256(obj).hexdigest(), defined, required)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
