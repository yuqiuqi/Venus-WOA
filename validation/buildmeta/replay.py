"""Replay partition-name and property inventory on detached metadata only."""
import argparse
from io import BytesIO
from pathlib import Path
import re
from struct import unpack_from
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.reverse_review import ROOT, mutant, require, run
from validation.catalog.replay import TARGET, read_prefix
from validation.handoff.replay import build

DIR = ROOT/"validation/buildmeta"


def descriptors(root):
    pins = {
        12: ("vbmeta.img", 8192, 3648, "bc68dc1d522fc4070f0e51307a8bb6dbb3b513b9a0d24147ad8988bb5d9e7520"),
        24: ("vbmeta_system.img", 4096, 1896, "bc259474f73cf8f8b83559ef0e86348b33f3ce28770f238fe6606d2e7aab78d3"),
    }
    blocks = []
    with tarfile.open(fileobj=BytesIO(read_prefix(root)), mode="r|gz") as archive:
        for i, m in enumerate(archive):
            if i not in pins:
                continue
            name, size, count, pin = pins[i]
            require(m.isfile() and m.name == TARGET+name and m.size == size, "member")
            data = ufs.verify(archive.extractfile(m).read(), pin)
            auth, aux = unpack_from(">QQ", data, 12)
            offset, length = unpack_from(">QQ", data, 96)
            require(data[:4] == b"AVB0" and auth % 64 == aux % 64 == 0
                    and 256+auth+aux <= size and offset+length <= aux and length == count,
                    "envelope")
            start = 256+auth+offset
            blocks.append(data[start:start+length])
            if i == 24:
                break
    require(len(blocks) == 2, "missing member")
    return b"".join(blocks)


def linux(work, case=None, message=None):
    pair = []
    for arch, cmd in (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"])):
        pair.append(build(work, "linux", arch))
        if case:
            log = run(cmd + ["-test.run=^"+case+"$"], work, rc=1)
            require("--- FAIL: "+case+" " in log and message in log and "panic:" not in log,
                    "wrong mutant failure "+log)
        else:
            log = run(cmd + ["-test.v", "-test.run=^Test(Profile|Faults)$"], work)
            names = sorted(re.findall(r"^--- PASS: (\w+) ", log, re.M))
            require(log.strip().endswith("PASS") and
                    names == ["TestFaults", "TestProfile"],
                    "synthetic inventory")
    return pair


def private(work, root):
    data = descriptors(root)
    for cmd in (["./linux-amd64"], ["qemu-aarch64", "linux-arm64"]):
        for sample, rc, marker in ((data, 0, b"--- PASS: TestStock "),
                                   (data[:-1], 1, b"length"),
                                   (bytes([255])+data[1:], 1, b"stock inventory")):
            result = subprocess.run(cmd+["-test.run=^TestStock$", "-test.v", "-stock"],
                                    cwd=work, input=sample, timeout=60, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            require(result.returncode == rc and marker in result.stdout and
                    (result.stdout.strip().endswith(b"PASS") if not rc else
                     b"--- FAIL: TestStock " in result.stdout) and b"panic:" not in result.stdout, "private comparison")
    print("Stock metadata: boot vendor odm 13, mi_ext system system_ext product 14.")


def exercise(work, root):
    for name in ("inventory.go", "inventory_test.go", "go.mod"):
        (work/name).write_bytes(boot.read(DIR, name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "inventory.go", "inventory_test.go"], work), "format")
    run(["go", "vet", "."], work)
    result = run(["go", "test", "-count=1", "-cover", "."], work)
    require("coverage: 100.0% of statements" in result, "statement coverage")
    before = linux(work)
    for old, new in [
        ("len(data) > 4096", "len(data) > 4160"),
        ("n >= 8", "n > 8"),
        ("word(flags) != 0", "false && word(flags) != 0"),
        ("if _, found := out.Images[string(name)]; found", "if false"),
        ("n > 64", "n > 65"),
        ("k > 64", "k > 65"),
        ("v > 128", "v > 129"),
        ("b[32+k] != 0 || ", ""),
        (" || b[33+k+v] != 0", ""),
        ("if old != string(val)", "if false && old != string(val)"),
        ("n%8 != 0 || ", ""),
        ("if x != 0", "if x == 1"),
    ]:
        with mutant(work/"inventory.go", old, new):
            linux(work, "TestFaults", "accepted invalid input")
    require(linux(work) == before, "restoration")
    if root:
        private(work, root)
    else:
        print("Private metadata checks NOT_RUN")
    print("Linux amd64 and arm64", *before)
    print("Windows arm64 test PE, compile only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), args.private)
