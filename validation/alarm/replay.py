"""Compare possible origins of synthetic, detached PMIC reports."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check

DIR = ROOT / "validation/alarm"
MAX = 2**31 - 1
MIN = -2**31


def vectors():
    # Independent transition table indexed by previous and current logical stage.
    directions = ("=+++", "-=++", "--=+", "---=")
    for old, new, sample, cached in product(range(4), range(4),
                                            (MIN, -1, 0, 37000, 39000, MAX),
                                            (MIN, 37000, MAX)):
        stage = directions[old][new]
        # Synthetic boundary for the stage being entered or exited.
        # On descent the ADC comparison still needs the current lower bound.
        floor = 0 if new == 0 else 37000
        upper = 39000 if new < 3 else 0
        possibilities = [(37000, 1), (sample, 2)]
        possibilities.append((max(sample, floor) if new else sample,
                              4 if new and sample < floor else 8))
        possibilities.append({"=": (cached, 16), "+": (39000, 32),
                              "-": (37000, 64)}[stage])
        for observed in sorted({MIN, -1, 0, 37000, 37001, 39000, MAX}):
            expected = sum(bit for value, bit in possibilities if value == observed)
            yield observed, sample, cached, floor, old, new, upper, expected
    # Vary both boundaries independently of the fixed collision cases.
    rng = Random(8350)
    for _ in range(256):
        old, new = rng.randrange(4), rng.randrange(4)
        low = rng.randrange(1, MAX-2000) if new else 0
        high = rng.randrange(low+1, MAX+1) if new < 3 else 0
        adc, held = rng.randrange(MIN, MAX+1), rng.randrange(MIN, MAX+1)
        replacement = new != 0 and low > adc
        choices = [(37000, 1), (adc, 2), (low, 4) if replacement else (adc, 8)]
        choices.append({"=": (held, 16), "+": (low+2000, 32),
                        "-": (high-2000, 64)}[directions[old][new]])
        for seen in sorted({v for v, _ in choices} | {rng.randrange(MIN, MAX+1)}):
            yield seen, adc, held, low, old, new, high, sum(b for v, b in choices if v == seen)
    for floor, old, new, upper in [
        (0, 4, 0, 1), (1, 0, 4, 2), (0, 2**32-1, 0, 1), (0, 0, 2**32-1, 1),
        (1, 0, 0, 2), (-1, 0, 1, 2), (0, 1, 1, 2), (1, 2, 3, 2),
        (1, 2, 2, 0), (1, 1, 1, 1), (2, 1, 1, 1), (0, 0, 0, 0),
        (MAX, 0, 3, 0), (MAX-1999, 0, 3, 0),
    ]:
        yield 37000, 37000, 37000, floor, old, new, upper, -1
    yield MAX, MIN, 0, MAX-2000, 0, 3, 0, 32
    yield -1999, 0, 0, 0, 1, 0, 1, 64
    yield MIN, MIN, MIN, MAX, 3, 3, 0, 18


def exercise(work):
    for name in ("alarm.c", "test_alarm.c"):
        (work / name).write_bytes((DIR / name).read_bytes())
    (work / "start.S").write_bytes((ROOT / "tests/linux_start.S").read_bytes())
    rows = ["{" + ",".join(map(str, row)) + "}" for row in vectors()]
    data = "static const int64_t rows[][8] = {\n" + ",\n".join(rows) + "\n};\n"
    (work / "cases.inc").write_bytes(data.encode())
    print("vectors", len(rows), sha256(data.encode()).hexdigest())
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_alarm.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "alarm.c", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                          "arm.o", "alarm.c", "start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    run(["gcc", "--coverage", "-O0", "-c", "alarm.c"], work)
    run(["gcc", "--coverage", "alarm.o", "test_alarm.c", "-o", "coverage"], work)
    run(["./coverage"], work)
    print(run(["gcov", "-b", "alarm.c"], work).strip())
    for before, after in [
        ("prior > 3", "prior > 4"), ("now > 3", "now > 4"),
        ("low <= 0", "low < 0"), ("low != 0", "low < 0"),
        ("high <= low", "high < low"), ("high != 0", "high < 0"),
        ("INT32_MAX - 2000", "INT32_MAX - 2001"),
        ("== 37000", "== 37001"), ("mask |= 2;", "mask |= 8;"),
        ("adc < low", "adc <= low"), ("low &&", "low >= 0 &&"),
        ("mask |= 4;", "mask |= 8;"), ("mask |= 8;", "mask |= 2;"),
        ("seen == held", "seen != held"), ("low + 2000", "low + 1999"),
        ("high - 2000", "high - 1999"),
    ]:
        with mutant(work / "alarm.c", before, after):
            test(73)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "alarm.c", "/Foalarm.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "alarm.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_alarm_origins" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256((work / "alarm.obj").read_bytes()).hexdigest())


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
