"""Offline DXE logger expression checks. Never collects firmware."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from uuid import UUID

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check
from validation.map_windows.replay import silent
from validation.preboot.audit import inventory, trace

DIR = ROOT / "validation/logger"
GUID = UUID("434f695c-ef26-4a12-9eba-ddef0097497c")


def private(root):
    src = {k: boot.source(boot.read(root, k), blob) for k, blob in inventory().items()}
    trace(src)
    raw = src["defaults"].splitlines()[79]
    fields = [int(n, 16) for n in re.findall(r"0x[0-9a-fA-F]+", raw)]
    check("gAdvancedLoggerProtocolGuid =" in raw and
          fields == [*GUID.fields[:3], *GUID.bytes[8:]], "protocol")
    for k, n, token in [
        ("inf", 13, "06e49122-4ef4-45fe-9766-e2eaf2f9472f"),
        ("dsc", 146, "GptLib/GptLib.inf"), ("dsc", 517, "PartitionDxe.inf"),
        ("fdf", 81, "APRIORI.inc"), ("fdf", 82, "DXE.inc"),
        ("logger", 266, "WriteLogFiles ();"), ("access", 452, "File->Write"),
        ("access", 500, "DetermineLogFile"), ("access", 531, "GetNextFormattedLine"),
    ]:
        check(token in src[k].splitlines()[n-1], k)
    print("Pinned logger and partition declarations checked. Packaging unknown.")


def cases(work):
    # Construct syntax trees with two independent Boolean evaluations.
    push = b"\x02" + GUID.bytes_le
    atoms = [(push, False, True), (b"\x06", True, True), (b"\x07", False, False)]
    terms = atoms.copy()
    for _ in range(2):
        previous = terms.copy()
        for a, x, y in previous:
            terms.append((a+b"\x05", not x, not y))
            for b, u, v in previous:
                terms.append((a+b+b"\x03", x and u, y and v))
                terms.append((a+b+b"\x04", x or u, y or v))
    vectors = {a+b"\x08": 1 + int(x) + 2*int(y) for a, x, y in terms}
    good = b"\x06" + push + b"\x03\x08"
    check(vectors[good] == vectors[push+b"\x08"] == 3, "library")
    vectors[push[:-1]] = 0
    for i in range(len(good)):
        vectors[good[:i]] = 0
    for i in range(16):
        for bit in range(8):
            bad = bytearray(good)
            bad[2+i] ^= 1 << bit
            vectors[bytes(bad)] = 0
    for op in range(256):
        if op not in (6, 7):
            vectors[bytes([op, 8])] = 0
    for bad in (b"\x02"+GUID.bytes+b"\x08", good+b"\x08", b"\x09"+good,
                b"\x06\x06\x08", b"\x06\x03\x08", b"\x06\x04\x08",
                b"\x06"*17+b"\x03"*16+b"\x08", b"\x06"+b"\x05"*127+b"\x08"):
        vectors[bad] = 0
    vectors[b"\x06"*16+b"\x03"*15+b"\x08"] = 4
    vectors[b"\x06"+b"\x05"*126+b"\x08"] = 4
    rows = ["static const struct sample { unsigned n, result; unsigned char data[129]; } cases[] = {"]
    for a, result in vectors.items():
        rows.append("{%d,%d,{%s}}," % (len(a), result, ",".join(map(str, a)) or "0"))
    data = ("\n".join(rows)+"\n};\n").encode()
    (work/"cases.inc").write_bytes(data)
    print("Synthetic expressions", len(vectors), sha256(data).hexdigest())


def exercise(work):
    for status, reason in [(1, "reserved status"), (41, "unexpected test diagnostic")]:
        probe = "import sys; print('diagnostic', file=sys.stderr); sys.exit(%d)" % status
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("depex.c", "test_depex.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_depex.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "depex.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "depex.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("n > 128", "n >= 128", 1),
        ("n > 128", "n > 129", 2),
        ("i == n && ", "", 2),
        ("depth == 1 ?", "depth >= 1 ?", 2),
        ("^= 3", "^= 1", 1),
        ("&= right", "|= right", 1),
        ("|= right", "&= right", 1),
        ("depth == 16", "depth == 15", 1),
        ("n - i < 16", "n - i <= 17", 1),
        ("protocol[j]", "protocol[j == 15 ? 14 : j]", 1),
        ("stack[depth++] = 2", "stack[depth++] = 1", 1),
        ("op == 6 ?", "op == 7 ?", 1),
        ("op == 7)", "op == 9)", 1),
        ("!= protocol[j])", "!= protocol[j] && j != 15)", 2),
    ]:
        with mutant(work/"depex.c", old, new):
            test(40 + code)
    # Check logical slice bounds in a separate build. Padding can hide an
    # overread from both return-value tests and object-size instrumentation.
    path = work/"depex.c"
    original = path.read_bytes()
    check(original.count(b"data[i++]") == 2, "input read sites")
    try:
        path.write_bytes(original.replace(b"data[i++]",
                         b"(i < n ? data[i++] : (past_end = 1, 0))")
                         .replace(b"unsigned venus_logger_truth", b"extern int past_end;\nunsigned venus_logger_truth"))
        test(0)
        with mutant(path, "n - i < 16", "n - i < 15"):
            test(44)
    finally:
        path.write_bytes(original)
    check(path.read_bytes() == boot.read(DIR, "depex.c"), "original source")
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "depex.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    symbols = re.findall(r"^    Name: (\S+)\n    Value: [^\n]+\n    Section: IMAGE_SYM_UNDEFINED", info, re.M)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_logger_truth\n" in info and
          info.count("IMAGE_SYM_UNDEFINED") == 2 and
          sorted(symbols) == ["__security_check_cookie", "__security_cookie"], "COFF symbols")
    print("Unresolved", *sorted(symbols))
    print("ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        if args.private:
            private(args.private)
        cases(Path(tmp))
        exercise(Path(tmp))
