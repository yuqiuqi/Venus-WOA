"""Detached GPT and Windows boot-entry observations on two Linux targets."""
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
            require("--- FAIL: Test"+case+" " in log and "flags got" in log and "panic:" not in log,
                    "unexpected failure "+log)
        else:
            log = run(cmd + ["-test.v"], work)
            names = sorted(re.findall(r"^--- PASS: Test(\w+) ", log, re.M))
            require(names == ["Binding", "Flags", "Names", "Order", "Priority"]
                    and log.strip().endswith("PASS"), "test inventory")
    return pair


def exercise(work):
    root = ROOT/"validation/catalog"
    for name in ["go.mod", "catalog.go", "match.go"]:
        (work/name).write_bytes(boot.read(root, name))
    work = work/"flags"
    work.mkdir()
    for name in ["flags.go", "flags_test.go"]:
        (work/name).write_bytes(boot.read(root/"flags", name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "."], work), "format")
    run(["go", "vet", "./..."], work)
    result = run(["go", "test", "-cover", "-count=1", "./..."], work)
    require("coverage: 100.0% of statements" in result, "coverage")
    before = linux(work)
    for old, new, case in [
        ("!= catalog.Agreement", "== catalog.Unresolved", "Binding"),
        ("primary, backup, windows) !=", "backup, primary, windows) !=", "Flags"),
        ("len(rows) > 0", "len(rows) > 144", "Order"),
        ("i := 72", "i := 74", "Flags"),
        ("row[70]", "row[71]", "Flags"),
        ("row[70]", "row[69]", "Flags"),
        ("raw&4", "raw&8", "Flags"),
        ("raw&64", "raw&128", "Flags"),
        ("raw&128", "raw&64", "Flags"),
        ('"boot_abak", "boot_bbak"', '"boot_bbak"', "Names"),
        ('"boot_abak", "boot_bbak"', '"boot_abak"', "Names"),
        ("!a || !b", "!a && !b", "Names"),
        ("result.A.Active &&", "true &&", "Priority"),
        ("result.B.Active &&", "true &&", "Priority"),
        ("Raw&3 >", "Raw&3 >=", "Priority"),
        ("result.A.Raw&3", "result.A.Raw&1", "Priority"),
        ("result.B.Raw&3", "result.B.Raw&1", "Priority"),
    ]:
        with mutant(work/"flags.go", old, new):
            linux(work, case)
    require(linux(work) == before, "restore")
    print("Linux amd64 and arm64", *before)
    print("Windows ARM64 test PE, cross-build only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
