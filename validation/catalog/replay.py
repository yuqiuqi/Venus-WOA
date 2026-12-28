"""Offline audit of detached stock template metadata, with no device interface."""
import argparse
from collections import defaultdict
from io import BytesIO
import os
from pathlib import Path
import re
import stat
from struct import unpack_from
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import zlib

from tools import boot, ufs
from tools.reverse_review import ROOT, mutant, require, run
from validation.handoff.replay import build

DIR = ROOT/"validation/catalog"
PREFIX = "c88c82bdb3c53b4b52f024c3addb49222717bcc0abfcaa7e111c7ba61c364881"
TARGET = "venus_images_OS2.0.6.0.UKBCNXM_14.0/images/"


def read_prefix(root):
    path = root/"stock-prefix.tgz"
    size = 32 << 20
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_size == size, "prefix file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        current = os.fstat(f.fileno())
        require(stat.S_ISREG(current.st_mode) and os.path.samestat(info, current), "changed")
        return ufs.verify(f.read(size+1), PREFIX)


def fragments(root):
    # Only the exact pinned prefix reaches tarfile. Never unpack paths to disk.
    records = defaultdict(list)
    notes = 0
    with tarfile.open(fileobj=BytesIO(read_prefix(root)), mode="r|gz") as archive:
        for i, m in enumerate(archive):
            if i >= 35:
                break
            name = m.name.removeprefix(TARGET)
            match = re.fullmatch(r"gpt_(backup|main|both)([0-5])\.bin", name)
            if not match and name != "patch0.xml":
                continue
            require(m.name.startswith(TARGET) and m.isfile() and m.size <= 45056, "member")
            b = archive.extractfile(m).read()
            if not match:
                notes += b.count(b"Update last partition 34 'userdata' with actual size")
                continue
            kind, group = match.groups()
            require(len(b) == {"backup": 20480, "main": 24576, "both": 45056}[kind], "shape")
            if kind != "backup":
                records[group].append((b[4096:8192], b[8192:24576]))
            if kind != "main":
                records[group].append((b[-4096:], b[-20480:-4096]))
    require(notes == 4 and sorted(records) == list("012345"), "inventory")
    data = bytearray()
    for group, count in zip("012345", [1, 1, 3, 2, 1, 4]):
        copies = records[group]
        require(len(copies) == count, "multiplicity")
        for h, a in copies:
            require(a == copies[0][1], "array disagreement")
            entries, width, crc = unpack_from("<III", h, 80)
            require(zlib.crc32(h[:16]+bytes(4)+h[20:92]) == unpack_from("<I", h, 16)[0]
                    and zlib.crc32(a[:entries*width]) == crc, "reference CRC")
            data.extend(h+a)
    return bytes(data)


def linux(work, case=None, message=None):
    pair = []
    for arch, cmd in (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"])):
        pair.append(build(work, "linux", arch))
        if case:
            log = run(cmd + ["-test.run=^"+case+"$"], work, rc=1)
            require("--- FAIL: "+case+" " in log and message in log and "panic:" not in log,
                    "wrong mutant failure "+log)
        else:
            log = run(cmd + ["-test.v", "-test.run=^Test(Profile|Bounds|CRC|Fields|Extent)$"], work)
            names = sorted(re.findall(r"^--- PASS: (\w+) ", log, re.M))
            require(log.strip().endswith("PASS") and
                    names == ["TestBounds", "TestCRC", "TestExtent", "TestFields", "TestProfile"],
                    "synthetic inventory")
    return pair


def private(work, root):
    data = fragments(root)
    for cmd in (["./linux-amd64"], ["qemu-aarch64", "linux-arm64"]):
        for sample, rc, marker in ((data, 0, b"--- PASS: TestReference "),
                                   (data[:-1], 1, b"reference length"),
                                   (data[:16]+bytes([data[16]^1])+data[17:], 1, b"reference shape")):
            result = subprocess.run(cmd+["-test.run=^TestReference$", "-test.v", "-reference"],
                                    cwd=work, input=sample, timeout=60, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            require(result.returncode == rc and marker in result.stdout and
                    b"panic:" not in result.stdout, "private comparison")
    print("Stock templates only. 12 records, 6 groups, 118 labels, 28 pairs. Unresolved userdata.")


def exercise(work, root):
    for name in ("catalog.go", "catalog_test.go", "go.mod"):
        (work/name).write_bytes(boot.read(DIR, name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "catalog.go", "catalog_test.go"], work), "format")
    run(["go", "vet", "."], work)
    result = run(["go", "test", "-count=1", "-cover", "."], work)
    require("coverage: 100.0% of statements" in result, "statement coverage")
    before = linux(work)
    fail = "accepted malformed input"
    for old, new, case, signal in [
        ("len(h) != 4096", "len(h) < 4096", "TestBounds", fail),
        ("len(a) != 16384", "len(a) < 16384", "TestBounds", fail),
        ("!empty(h[92:])", "!empty(h[93:])", "TestFields", fail),
        ("crc32.ChecksumIEEE(head[:]) != le.Uint32(h[16:]) ||", "", "TestCRC", fail),
        ("crc32.ChecksumIEEE(a[:n*128]) != le.Uint32(h[88:]) || ", "", "TestCRC", fail),
        ("!empty(a[n*128:])", "!empty(a[n*128+1:])", "TestFields", fail),
        ("i < n;", "i < n-1;", "TestProfile", "missing final record"),
        ("out.Residue++", "out.Residue += 2", "TestProfile", "profile mismatch"),
        ("found ||", "!found ||", "TestProfile", "missing final record"),
        ("len(name) > 35", "len(name) > 36", "TestFields", fail),
        ("first-last != 1", "first-last > 2", "TestExtent", fail),
        ("out.Descending++", "out.Descending += 2", "TestExtent", "missed descending extent"),
        (">= (1<<52)-1", "> (1<<52)-1", "TestExtent", fail),
        ("last - first + 1", "last - first", "TestProfile", "profile mismatch"),
    ]:
        with mutant(work/"catalog.go", old, new):
            linux(work, case, signal)
    require(linux(work) == before, "restoration")
    if root:
        private(work, root)
    else:
        print("Private template checks NOT_RUN")
    print("Linux amd64 and arm64", *before)
    print("Windows arm64 test PE, compile only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), args.private)
