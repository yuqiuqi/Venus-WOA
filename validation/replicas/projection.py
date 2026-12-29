"""Detached Virtual A/B read projection checks on two Linux targets."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import boot
from tools.reverse_review import ROOT, mutant, require, run
from validation.handoff.replay import build


def linux(work, case=None):
    pair = []
    for arch, cmd in (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"])):
        pair.append(build(work, "linux", arch))
        if case:
            log = run(cmd + ["-test.run=^Test"+case+"$"], work, rc=1)
            require("--- FAIL: Test"+case+" " in log and "projection got" in log and "panic:" not in log,
                    "unexpected failure "+log)
        else:
            log = run(cmd + ["-test.v"], work)
            names = sorted(re.findall(r"^--- PASS: Test(\w+) ", log, re.M))
            require(names == ["Context", "Envelope", "Projection"]
                    and log.strip().endswith("PASS"), "test inventory")
    return pair


def exercise(work):
    root = ROOT/"validation/replicas"
    for name in ["go.mod", "pair.go"]:
        (work/name).write_bytes(boot.read(root, name))
    work = work/"misc"
    work.mkdir()
    for name in ["projection.go", "projection_test.go"]:
        (work/name).write_bytes(boot.read(root/"misc", name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "."], work), "format")
    run(["go", "vet", "./..."], work)
    result = run(["go", "test", "-cover", "-count=1", "./..."], work)
    require("coverage: 100.0% of statements" in result, "coverage")
    before = linux(work)
    for old, new, case in [
        ("!o.Coherent", "false", "Context"),
        ("o.Ticket != ticket", "false", "Context"),
        ("o.Ticket != ticket", "uint32(o.Ticket) != uint32(ticket)", "Context"),
        ('o.Current != "_b"', 'o.Current != "_b" && o.Current != ""', "Context"),
        ("index > 1", "index > 2", "Context"),
        ("replicas.Classify(ticket, index, s) == replicas.Unknown", "false", "Context"),
        ("len(b) != 64", "len(b) < 64", "Envelope"),
        ("b[0] != 2", "b[0] != 3", "Projection"),
        ("0x56740ab0", "0x56740ab1", "Projection"),
        ("b[6] > 1", "b[6] > 2", "Envelope"),
        ("b[7:]", "b[8:]", "Envelope"),
        ("case 0:", "case 0, 1:", "Projection"),
        ('stored == "SNAPSHOTTED"', 'stored != "NONE"', "Projection"),
        ("o.Current == [2]", "o.Current != [2]", "Projection"),
        ('projected = "NONE"', 'projected = "SNAPSHOTTED"', "Context"),
        ("case 3, 6:", "case 3:", "Projection"),
        ("projected == s.HAL", "stored == s.HAL", "Context"),
        ("stored == expected", "projected == expected", "Context"),
    ]:
        with mutant(work/"projection.go", old, new):
            linux(work, case)
    require(linux(work) == before, "restore")
    print("Linux amd64 and arm64", *before)
    print("Windows ARM64 test PE, cross-build only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
