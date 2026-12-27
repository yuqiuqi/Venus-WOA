"""A09. Compare labeled reservations only. Never open physical memory."""
import argparse
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from audits.ddr import replay as ddr
from contracts.video.replay import reject
from tools import boot, reservation, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

NAMES = ("adsp", "slpi", "cdsp")
LOW, HIGH = 0x85200000, 0x9b800000
BOARD = ((0x86100000, 57 << 20), (0x89a00000, 47 << 20), (0x8c900000, 30 << 20))
GENERIC = ((0x86100000, 33 << 20), (0x88200000, 21 << 20), (0x89700000, 30 << 20))


def sweep(rows):
    # Partition at every endpoint. Count bytes by row, with a fourth column
    # for everything outside the three named board spans.
    boundaries = sorted({point for a, n in rows + BOARD for point in (a, a+n)})
    totals = [[0]*4 for _ in rows]
    for left, right in zip(boundaries, boundaries[1:]):
        hits = [i for i, (a, n) in enumerate(rows) if left in range(a, a+n)]
        if len(hits) > 1:
            return None
        if hits:
            column = next((j for j, (b, m) in enumerate(BOARD) if left in range(b, b+m)), 3)
            totals[hits[0]][column] += right - left
    return totals


def oracle(rows):
    if any(n == 0 or a < LOW or a+n > HIGH for a, n in rows):
        return -1
    totals = sweep(rows)
    if totals is None:
        return -1
    result = 0
    for i, counts in enumerate(totals):
        for j in range(3):
            if counts[j]:
                result |= 1 << (3*i+j)
        if counts[i] == rows[i][1] == BOARD[i][1]:
            result |= 1 << (9+i)
        if counts[3]:
            result |= 1 << (12+i)
    return result


def generate(work):
    check(oracle(BOARD) == 0xf11 and oracle(GENERIC) == 0xc9, "reference masks")
    check(sweep(GENERIC) == [[n << 20 for n in row] for row in
          ((33, 0, 0, 0), (21, 0, 0, 0), (3, 27, 0, 0))], "shared bytes")
    samples = set(permutations(BOARD)) | set(permutations(GENERIC))
    points = {LOW, HIGH, *(x for a, n in BOARD + GENERIC for x in (a, a+n))}
    for i in range(3):
        for point, delta, size in product(sorted(points), (-1, 0, 1), (0, 1, 2, 1 << 20)):
            a = point + delta
            for rest in (BOARD, ((LOW+8, 1), (LOW+16, 1), (LOW+24, 1))):
                samples.add(rest[:i] + ((a, size),) + rest[i+1:])
                samples.add(rest[:i] + ((a-size, size),) + rest[i+1:])
        for a, n in ((LOW, HIGH-LOW), (LOW, (1 << 64)-1), ((1 << 64)-1, 2),
                     (BOARD[i][0] + (1 << 32), BOARD[i][1]),
                     (BOARD[i][0], BOARD[i][1] + (1 << 32))):
            samples.add(BOARD[:i] + ((a, n),) + BOARD[i+1:])
    for q in permutations(((LOW, 1), (LOW+1, HIGH-LOW-2), (HIGH-1, 1))):
        samples.add(q)
    # Every pair can collide even when a third entry lies elsewhere.
    for q in permutations(((LOW, 3), (LOW+2, 1), (LOW+8, 2))):
        samples.add(q)
    for q in permutations(((LOW, 1), (LOW+1, 1), (HIGH-1, 2))):
        samples.add(q)
    for q in permutations(((LOW, 1), (LOW+1, 1), (HIGH+1, 1))):
        samples.add(q)
    lines = []
    for row in sorted(samples):
        data = b"".join(pack(">QQ", *item) for item in row)
        lines.append("{{" + ",".join(map(str, data)) + "}," + str(oracle(row)) + "},")
    print(len(lines), "labeled comparisons")
    (work / "cases.inc").write_text(
        "static const struct { uint8_t data[48]; int result; } cases[] = {\n"
        + "\n".join(lines) + "\n};\n")


LOADERS = ("/soc/qcom,lpass@17300000", "/soc/qcom,ssc@5c00000", "/soc/qcom,turing@0x98900000")


def owner(tree, stock):
    regions = ddr.fixed(tree, stock)
    refs = ufs.index(tree)
    for i, name in enumerate(NAMES):
        paths = [p for p, props in tree.items()
                 if props.get("compatible") == b"qcom,pil-tz-generic\0" and
                 props.get("qcom,firmware-name") == name.encode() + b"\0"]
        check(paths == [LOADERS[i]], "loader identity")
        device = tree[paths[0]]
        check(device.get("status") == (b"ok\0" if name == "slpi" else None), "loader status")
        phandle, = cells(device["memory-region"])
        base, length = BOARD[i]
        label = f"pil_{name}_region@{base:x}"
        check(refs.get(phandle) == "/reserved-memory/" + label and
              regions[label] == ((base, base+length), True), "reservation assignment")


def generic(text):
    for name, (base, length) in zip(NAMES, GENERIC, strict=True):
        node = f"pil_{name}_mem: memory@{base:x} " + "{"
        device = name + ": remoteproc@"
        check(text.count(node) == text.count(device) == 1, "reference labels")
        region = text.partition(node)[2].partition("};")[0]
        proc = text.partition(device)[2].partition("};")[0]
        check("no-map;" in region and
              re.findall(r"reg\s*=\s*<([^>]+)>;", region) == [f"0x0 0x{base:x} 0x0 0x{length:x}"] and
              f'compatible = "qcom,sm8350-{name}-pas";' in proc and 'status = "disabled";' in proc and
              f"memory-region = <&pil_{name}_mem>;" in proc, "reference assignment")


def envelope(text):
    for serial in (False, True):
        rows = [r[1:] for r in ddr.firmware(text, serial) if r[0] == "PIL Reserved"]
        check(rows == [((LOW, HIGH), "AddMem", "MEM_RES", "Reserv")], "outer reservation")


def private(samples, merged, firmware, linux):
    reservation.firmware(firmware)
    file = "PlatformMemoryMapLib.c"
    text = boot.source(boot.read(firmware, file), reservation.BLOBS[file])
    envelope(text)
    reject(envelope, text.replace("0x16600000", "0x16600001"))
    ref = boot.source(boot.read(linux, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    generic(ref)
    for token in ("&pil_slpi_mem", "0x2100000", "qcom,sm8350-cdsp-pas", "no-map;"):
        reject(generic, ref.replace(token, "unknown"))
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        owner(tree, bool(i))
        for j, name in enumerate(NAMES):
            path = LOADERS[j]
            base, length = BOARD[j]
            region = f"/reserved-memory/pil_{name}_region@{base:x}"
            other = tree[LOADERS[(j+1) % 3]]["memory-region"]
            for p, k, v in [
                (path, "memory-region", other), (path, "memory-region", bytes(4)),
                (path, "memory-region", tree[path]["memory-region"] + other),
                (path, "qcom,firmware-name", b"unknown\0"), (path, "status", b"disabled\0"),
                (region, "no-map", b"\x01"), (region, "reg", pack(">QQ", base, length-1)),
                (region, "reg", pack(">QQ", base + (1 << 32), length))
            ]:
                reject(lambda t: owner(t, bool(i)), {**tree, p: {**tree[p], k: v}})
    print("Four trees, three owners, Linux reference, two firmware branches, 101 negatives")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("dsp.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/dsp", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["dsp.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "dsp.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("uint64_t a =", "uint32_t a =", 2),
        ("uint64_t length =", "uint32_t length =", 2),
        ("a >= high", "a == high", 2),
        ("j = 0", "j = i ? i - 1 : 0", 2),
        ("1 << (9 + i)", "1 << (8 + i)", 2),
        ("1 << (12 + i)", "1 << (11 + i)", 2),
        ("size != 48", "size < 48", 1),
        ("!length", "length == 0xffffffffu", 2),
        ("a < low", "a <= low", 2),
        ("length > high - a", "length >= high - a", 2),
        ("length > high - a", "length > high - a + 1", 2),
        ("a < y", "a <= y", 2),
        ("x < end", "x <= end", 2),
        ("j < i", "j + 1 < i", 2),
        ("a < stops[k]", "a <= stops[k]", 2),
        ("starts[k] < end", "starts[k] <= end", 2),
        ("3*i + k", "3*k + i", 2),
        ("a == starts[i] &&", "a == starts[i] ||", 2),
        ("end > stops[2]", "end >= stops[2]", 2),
        ("a < starts[0]", "a <= starts[0]", 2),
    ]:
        with mutant(work / "dsp.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "4c33385eeb44dad37005e7de83a77e580dfd603711bda5bd0637fb0c5a6723c2")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "dsp.c", "/Fodsp.obj"], work)
    obj = (work / "dsp.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "dsp.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "dsp.obj"], work)
    check(symbols.split() == ["venus_dsp_map"], "exports")
    verify(obj, "8b46a1a2f1bbb4f5b3eaafcd875589ece8e52cd6af06f9bb896a987434ec96d6")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=4, metavar=("SAMPLES", "MERGED", "FIRMWARE", "LINUX"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
