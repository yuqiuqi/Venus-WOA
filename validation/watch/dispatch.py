"""Replay reviewed, pinned function bodies privately with recording services."""
import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.reverse_review import ROOT, require, run

PIN = "16de79d1c2482246e8a1e34464289431f362af2323396a55f4cce3cb5578a182"


def select(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("expected detached regular source file")
    with path.open("rb") as stream:
        raw = stream.read(8249)
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("unexpected Mu source")
    lines = raw.splitlines(keepends=True)
    return b"".join(lines[:7] + lines[54:77] + lines[147:162] + lines[180:195])


def matrix(work, code):
    flags = ["-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter"]
    run(["gcc", *flags, "-fsanitize=undefined", "-fno-sanitize-recover=all",
         "probe.c", "-o", "host"], work)
    run(["./host"], work, rc=code)
    run(["clang", "--target=aarch64-linux-gnu", *flags, "-ffreestanding",
         "-c", "probe.c", "-o", "probe.o"], work)
    run(["clang", "--target=aarch64-linux-gnu", "-c", ROOT / "tests/linux_start.S",
         "-o", "entry.o"], work)
    run(["ld.lld", "-static", "-e", "_start", "entry.o", "probe.o", "-o", "arm"], work)
    run(["qemu-aarch64", "arm"], work, rc=code)
    return tuple(sha256((work / name).read_bytes()).hexdigest() for name in ("host", "arm"))


def replay(path):
    original = select(path)
    with TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "probe.c").write_bytes(Path(__file__).with_suffix(".c").read_bytes())
        target = work / "selected.inc"
        target.write_bytes(original)
        baseline = matrix(work, 0)
        for code, before, after in (
            (3, b"== 0", b"!= 0"),
            (5, b"*TimerPeriod = mWatchdogTimerPeriod;", b"*TimerPeriod = 0;"),
            (6, b"EfiResetCold", b"Failure"),
            (7, b"NotifyFunction (mWatchdogTimerPeriod)", b"NotifyFunction (0)"),
        ):
            require(original.count(before) == 1, "ambiguous mutant")
            target.write_bytes(original.replace(before, after))
            matrix(work, code)
            print("killed on x64 and arm64", code)
        target.write_bytes(original)
        require(matrix(work, 0) == baseline and select(path) == original, "drift")
        print("restored x64 arm64", *baseline)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    replay(parser.parse_args().source)
