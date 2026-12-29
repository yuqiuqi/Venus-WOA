"""Synthetic cross-slot physical sector comparisons on two Linux targets."""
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
            require("--- FAIL: Test"+case+" " in log and "sharing got" in log and "panic:" not in log,
                    "unexpected failure "+log)
        else:
            log = run(cmd + ["-test.v"], work)
            names = sorted(re.findall(r"^--- PASS: Test(\w+) ", log, re.M))
            require(names == ["GroupLimits", "MapFaults", "MapLimits", "SetOracle", "Sharing"]
                    and log.strip().endswith("PASS"), "test inventory")
    return pair


def exercise(work):
    root = ROOT/"validation/replicas"
    for name in ["go.mod", "pair.go"]:
        (work/name).write_bytes(boot.read(root, name))
    work = work/"linear"
    work.mkdir()
    for name in ["sharing.go", "sharing_test.go"]:
        (work/name).write_bytes(boot.read(root/"linear", name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "."], work), "format")
    run(["go", "vet", "./..."], work)
    result = run(["go", "test", "-cover", "-count=1", "./..."], work)
    require("coverage: 100.0% of statements" in result, "coverage")
    before = linux(work)
    for old, new, case in [
        ("a.Index == b.Index", "false", "MapFaults"),
        ("&^5", "&^13", "MapFaults"),
        ("&^5", "&^7", "MapFaults"),
        ("replicas.Compare(ticket, a.Index, a.Records) != replicas.SameEnvelope", "false", "MapFaults"),
        ("replicas.Compare(ticket, b.Index, b.Records) != replicas.SameEnvelope", "false", "MapFaults"),
        ("!bytes.Equal(a.Records[0].Data, b.Records[0].Data)", "false", "MapLimits"),
        ("!bytes.Equal(x[len(x)-64:], y[len(y)-64:])", "false", "MapLimits"),
        ("capacity%4096 != 0", "false", "MapLimits"),
        ("capacity > 1<<63-1", "false", "MapLimits"),
        ("word(m[120:]) != 1", "false", "MapLimits"),
        ("n > 4096", "n > 4097", "MapLimits"),
        ("groups > 256", "groups > 257", "GroupLimits"),
        ("first*512 < reserved", "false", "MapFaults"),
        ("word(row[40:]) != next", "false", "Sharing"),
        ("limits[id] -= size * 512", "", "Sharing"),
        ("word(e[20:]) != 0", "false", "MapFaults"),
        ("start < first", "false", "MapFaults"),
        ("size > end-start", "size >= end-start", "Sharing"),
        ("start*512%alignment != 0", "false", "MapFaults"),
        ("next != n", "false", "MapLimits"),
        ("out[i].lo < out[i-1].hi", "false", "MapFaults"),
        ("total += hi - lo", "total = hi - lo", "SetOracle"),
        ("max(l.lo, r.lo)", "min(l.lo, r.lo)", "SetOracle"),
        ("l.hi <= r.hi", "l.lo <= r.lo", "SetOracle"),
    ]:
        with mutant(work/"sharing.go", old, new):
            linux(work, case)
    require(linux(work) == before, "restore")
    print("Linux amd64 and arm64", *before)
    print("Windows ARM64 test PE, cross-build only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
