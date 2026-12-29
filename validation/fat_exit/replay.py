"""Replay four pinned FAT functions in a temporary recording-only harness."""
import argparse
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot
from tools.reverse_review import ROOT, require, run

PINS = (
    ("DiskCache.c", "66cd84990aa2edb9fd15cc2c8b649c3b6c47b33bbac10ae3718b5f4af7cdaaee",
     ((1, 7), (296, 353), (594, 636))),
    ("Flush.c", "fbe54f15f98b7719bad7b3d269b6aba57f3389b1a681e985474e5023427403fc",
     ((1, 8), (377, 415))),
    ("Misc.c", "b385c6133fbe187145fade30ea7717ed1e698b16882876cf6d8e60988c912178",
     ((1, 8), (469, 520))),
)


def select(root):
    parts = []
    for name, pin, ranges in PINS:
        raw = boot.read(root, name)
        require(sha256(raw).hexdigest() == pin, "source drift: " + name)
        lines = raw.splitlines(keepends=True)
        for start, end in ranges:
            parts.extend(lines[start-1:end])
    return b"".join(parts)


def silent(command, work, status):
    require(status == 0 or 41 <= status <= 52, "reserved status")
    require(run(command, work, rc=status) == "", "unexpected diagnostic")


def matrix(work, status):
    flags = ["-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter"]
    run(["gcc", *flags, "-fsanitize=undefined", "-fno-sanitize-recover=all",
         "probe.c", "-o", "host"], work)
    silent(["./host"], work, status)
    run(["clang", "--target=aarch64-linux-gnu", *flags, "-ffreestanding",
         "-c", "probe.c", "-o", "probe.o"], work)
    run(["clang", "--target=aarch64-linux-gnu", "-c", ROOT / "tests/linux_start.S",
         "-o", "entry.o"], work)
    run(["ld.lld", "-static", "-e", "_start", "entry.o", "probe.o", "-o", "arm"], work)
    silent(["qemu-aarch64", "arm"], work, status)
    return tuple(sha256((work / name).read_bytes()).hexdigest() for name in ("host", "arm"))


def replay(root):
    original = select(root)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for code, reason in ((1, "reserved status"), (41, "unexpected diagnostic")):
            script = f"import sys; print('diagnostic', file=sys.stderr); sys.exit({code})"
            try:
                silent([sys.executable, "-c", script], work, code)
            except RuntimeError as exc:
                require(str(exc) == reason, "wrong rejection")
            else:
                raise RuntimeError("accepted ambiguous exit")
        probe = Path(__file__).with_name("probe.c").read_bytes()
        (work / "probe.c").write_bytes(probe)
        target = work / "selected.inc"
        for name, _, _ in PINS:
            (work / name).write_bytes(boot.read(root, name))
        for name, _, _ in PINS:
            raw = (work / name).read_bytes()
            (work / name).write_bytes(raw[:-1])
            try:
                select(work)
            except RuntimeError as exc:
                require(str(exc) == "source drift: " + name, "wrong failure")
            else:
                raise RuntimeError("accepted shortened input")
            (work / name).write_bytes(raw)
        target.write_bytes(original)
        clean = matrix(work, 0)
        for status, before, after in (
            (41, b"Volume->ReadOnly ||", b""),
            (42, b"Volume->CachingDisabled = TRUE", b"Volume->CachingDisabled = FALSE"),
            (43, b"WriteCount = Volume->NumFats", b"WriteCount = 1"),
            (43, b"EntryPos += Volume->FatSize", b"EntryPos += 0"),
            (44, b"Volume->FreeInfoValid &&", b""),
            (45, b"&& Volume->FreeInfoPos)", b")"),
            (50, b"return Status;\r\n    }\r\n\r\n    EntryPos",
             b"if (WriteCount > 1) return Status;\r\n    }\r\n\r\n    EntryPos"),
            (52, b"return FatVolumeFlushCache (Volume, Task);",
             b"FatVolumeFlushCache (Volume, Task); return EFI_SUCCESS;"),
        ):
            require(original.count(before) == 1, "mutation match")
            target.write_bytes(original.replace(before, after))
            matrix(work, status)
            print("killed x64 arm64", status, before.splitlines()[0].decode())
        target.write_bytes(original)
        require(matrix(work, 0) == clean and select(root) == original, "restore drift")
        print("probe", sha256(probe).hexdigest())
        print("restored x64 arm64", *clean)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    replay(parser.parse_args().source)
