"""P01/P10. Compare synthetic battery tag histories. No status queries."""
from itertools import product
from hashlib import sha256
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


PINS = {
    "tag.c": "f93bce2645d2a394f5caf72c61348615f5626c10a6c9eb1cb9bee1ecc526f109",
    "matrix.c": "3d8c90a4d9ff38ceedc2d9d3b94fda9c4df2c8d89f12e6fb7fbc30ea4c58d235",
    "vectors": "20bb54c3f58c54167089e3ce338c603c82c4a642807e299a99484583bad9e4a7",
    "guest": "ba5e30b201500463ce54782e64e696edd24d944ce474449fae15876f3cdad932",
    "tag.obj": "b9c39a4654adda78379193dad6031352c16cebf2209169ad1d1c15922390b9e6",
}


def pinned(name, data):
    reject(lambda b: verify(b, PINS[name]), data[:-1])
    return verify(data, PINS[name])


def corpus():
    # Generate valid traces from the language of alternating edges.
    # Repeated observations do not consume a transition.
    trials = set()
    for seed in (1, 305419896, 2**32-2, 2**32-1):
        valid = {}
        for length in range(1, 5):
            for ops in product(range(4), repeat=length):
                edges = [op for op in ops if op in (1, 2)]
                if edges != [1, 2, 1, 2][:len(edges)] or 3 in ops[:-1]:
                    continue
                tags = []
                for i, op in enumerate(ops):
                    prefix = ops[:i+1]
                    value = seed + prefix.count(2)
                    if value >= 2**32:
                        break
                    present = prefix.count(1) == prefix.count(2) and op != 3
                    tags.append(value if present else 0)
                if len(tags) == length:
                    words = tuple(x for pair in zip(ops, tags) for x in pair)
                    valid[words] = 3 if ops[-1] == 3 else 0 if tags[-1] else 2
        for words, result in valid.items():
            for request in {0, seed, words[-1], 2**32-1}:
                status = result or int(request != words[-1])
                trials.add((seed, request, words, status))
            for i in range(len(words)):
                for x in (0, 1, 2, 3, seed, 2**32-1):
                    corrupted = words[:i] + (x,) + words[i+1:]
                    if corrupted not in valid:
                        trials.add((seed, seed, corrupted, -1))
    for seed, words in [(0, (0, 0)), (1, ()), (1, (0,)), (1, (1,)), (1, (2, 2)), (1, (0, 1)*5),
                        (2**32-1, (1, 0, 2, 0)), (2**32-1, (1, 0, 2, 1))]:
        trials.add((seed, seed, words, -1))
    for seed, request, words, result in sorted(trials):
        values = ",".join(f"{x}u" for x in words) or "0"
        yield f"{{{seed}u,{request}u,{len(words)},{result},{{{values}}}}},\n"


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("tag.c", "matrix.c"):
        (work / name).write_bytes(pinned(name, boot.read(ROOT / "platform_checks/tag", name)))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    rows = list(corpus())
    data = "".join(rows).encode("ascii")
    check(len(rows) == 4673, "vector count")
    pinned("vectors", data)
    print("Vectors", len(rows), sha256(data).hexdigest())
    (work / "tag.inc").write_bytes(data)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["tag.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "tag.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("guest", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("!initial ||", "0 ||", 1),
        ("!count ||", "0 ||", 1),
        ("count > 8", "count > 10", 1),
        ("count & 1u", "count & 0u", 1),
        ("if (!present)", "if (0)", 1),
        ("if (present ||", "if (0 ||", 1),
        ("last == UINT32_MAX", "last == 0", 1),
        ("++last", "last += 2", 1),
        ("i + 2 == count", "i + 2 <= count", 1),
        ("!tag &&", "1 &&", 1),
        ("op != 0", "op == 0", 1),
        ("present ? last : 0", "last", 1),
        ("return 2;", "return 3;", 1),
        ("last == request", "last != request", 1),
    ]:
        with mutant(work / "tag.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "tag.c", "/Fotag.obj"], work)
    obj = pinned("tag.obj", (work / "tag.obj").read_bytes())
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "tag.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "tag.obj"], work)
    check(symbols.split() == ["venus_tag_history"], "exports")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
