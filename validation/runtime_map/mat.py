"""Cross-check synthetic paired memory maps and MAT v2 against a small page-set oracle."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check

DIR = ROOT/"validation/runtime_map"


def cases(work):
    rt, ro, xp = 1 << 63, 1 << 17, 1 << 14
    rows = []

    def encode(d):
        t, start, pages, attr = d
        return pack("<I4sQQQQ8s", t, b"test", start*4096, 0, pages, attr, b"padding!")

    def add(parents, children, flag=0):
        def pages(d):
            t, start, n, _ = d
            return {(t, i) for i in range(start, start+n)}

        def ordered(entries):
            a, b = entries
            return all(d[2] and max(pages(d))[1] < 2**52 for d in entries) and (
                max(pages(a))[1] < min(pages(b))[1])

        outer = [pages(d) for d in parents if d[0] in (5, 6)]
        inner = [pages(d) for d in children]
        ok = ordered(parents) and ordered(children) and flag in (0, 1)
        ok &= all(d[3] & rt for d in parents if d[0] in (5, 6))
        ok &= all(d[3] in (rt|ro, rt|xp, rt|ro|xp) for d in children)
        ok &= set().union(*outer) == set().union(*inner) and all(
            any(group <= owner for owner in outer) for group in inner)
        rows.append(bytes([int(ok)]) + b"".join(map(encode, parents)) +
                    pack("<IIII", 2, 2, 48, flag) + b"".join(map(encode, children)))

    # Synthetic attributes on the two adjacent Venus declarations.
    pair = [(6, 0x9fff7, 8, rt|xp), (6, 0x9ffff, 1, rt|xp)]
    add(pair, pair)
    add(pair, [(6, 0x9fff7, 7, rt|xp), (6, 0x9fffe, 2, rt|xp)])
    add([(7, 0x9fff0, 7, 8), (6, 0x9fff7, 9, rt|8)], pair, 1)
    check([r[0] for r in rows] == [1, 0, 1], "partition examples")
    for k, v in ((1, 261), (9, 1), (17, 1), (97, 258), (101, 1), (101, 0xffffffff),
                 (105, 40), (109, 2), (113, 262), (121, 1), (129, 1), (137, 0)):
        r = bytearray(rows[0])
        r[0] = 0
        r[k:k+4] = pack("<I", v)
        rows.append(bytes(r))
    for start in (0, 2**52-5):
        for split, left, right, n in product(range(1, 5), range(6), range(5), range(1, 7)):
            add([(5, start, split, rt), (5, start+split, 5-split, rt)],
                [(5, start, left, rt|ro), (5, start+right, n, rt|xp)])
    for t, u, attr in product((5, 6, 7), (5, 6, 7), (rt|ro, rt|xp, rt|xp|ro, rt, xp, rt|ro|8)):
        add([(5, 1, 1, rt), (6, 8, 2, rt)], [(t, 1, 1, attr), (u, 8, 2, rt|xp)])
    add([(5, 1, 1, 8), (6, 8, 2, rt)], [(5, 1, 1, rt|ro), (6, 8, 2, rt|xp)])
    add(pair[::-1], pair)
    add(pair, pair[::-1])
    add([pair[0], (6, 0x9fffe, 2, rt)], pair)
    add([(7, 0x9fff0, 8, 8), (6, 0x9fff7, 9, rt)], pair)
    add([(7, 0x9fff0, 7, 8), (6, 0x9fff7, 8, rt)], pair)
    add([(7, 0x9fff0, 7, 8), (6, 0x9fff7, 9, rt)], [pair[0], (6, 0x9ffff, 2, rt|xp)])
    data = "static const uint8_t rows[][209] = {\n"
    data += "".join("{" + ",".join(map(str, row)) + "},\n" for row in rows)
    (work/"mat_cases.inc").write_text(data + "};\n", encoding="ascii")
    print("Pairs", len(rows), "matches", sum(r[0] for r in rows),
          "SHA256", sha256(b"".join(rows)).hexdigest())


def silent(cmd, work, rc):
    check(rc in (0, 41, 42, 43), "reserved status")
    check(run(cmd, work, rc=rc) == "", "unexpected test diagnostic")


def exercise(work):
    for status in (0, 1, 2, 41, 42, 43):
        reason = "reserved status" if status in (1, 2) else "unexpected test diagnostic"
        probe = f"import sys; print('diagnostic', file=sys.stderr); sys.exit({status})"
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("record.c", "mat.c", "test_mat.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_mat.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "record.c", "mat.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "record.c", "mat.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("version != 1", "(uint8_t)version != 1", 41),
        ("stride != 48", "stride > 48", 41),
        ("word(mat) != 2", "(uint8_t)word(mat) != 2", 42),
        ("word(mat+12) > 1", "word(mat+12) > 2", 42),
        ("flags < 0 || page < end", "flags < 0", 42),
        ("!(flags & 2)", "0", 42),
        ("word(q) != word(p)", "0", 42),
        ("(wide(q+8)>>12) != page", "0", 42),
        ("wide(q+24) > end-page", "0", 42),
        ("!(attr & permissions)", "0", 42),
        ("(attr & ~permissions) != runtime", "!(attr & runtime)", 42),
        ("count > 4096", "count > 2", 43),
        ("bytes > 4096*48", "bytes >= 4096*48", 43),
        ("!count ||", "count <= 1 ||", 43),
        ("return used == count", "return 1", 41),
    ]:
        with mutant(work/"mat.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "mat.c", "/Fomat.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "mat.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_mat_partition" in info and
          "Name: venus_runtime_record" in info and info.count("IMAGE_SYM_UNDEFINED") == 1, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "mat.obj")).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        cases(Path(tmp))
        exercise(Path(tmp))
