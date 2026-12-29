"""Compare detached synthetic Android LP envelope observations offline."""
from hashlib import sha256
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot
from tools.reverse_review import ROOT, mutant, require, run
from validation.handoff.replay import build


def vectors():
    # Independent packed rows for the three synthetic Go fixtures.
    geometry = pack("<II32xIII", 0x616c4467, 52, 512, 2, 4096)
    yield sha256(geometry).hexdigest()
    for start, flags in [(2048, 0), (2056, 0), (2048, 1)]:
        tables = [
            pack("<36sIIII", b"example", 1, 0, 1, 0),
            pack("<QIQI", 8, 0, start, 0),
            pack("<36sIQ", b"group", 0, 0),
            pack("<QIIQ36sI", 2048, 4096, 0, 16 << 20, b"super", 0),
        ]
        payload = b"".join(tables)
        header = pack("<IHHI32xI32s", 0x414C5030, 10, 2, 256,
                      len(payload), sha256(payload).digest())
        for i, table in enumerate(tables):
            header += pack("<III", len(b"".join(tables[:i])), 1, len(table))
        yield sha256(header + pack("<I124x", flags)).hexdigest()


def linux(work, case=None, message=None):
    pair = []
    for arch, cmd in (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"])):
        pair.append(build(work, "linux", arch))
        if case:
            log = run(cmd + ["-test.run=^Test"+case+"$"], work, rc=1)
            require("--- FAIL: Test"+case+" " in log and message in log and "panic:" not in log,
                    "unexpected failure " + log)
        else:
            log = run(cmd + ["-test.v"], work)
            names = sorted(re.findall(r"^--- PASS: Test(\w+) ", log, re.M))
            require(names == ["Binding", "Bounds", "Copies", "Envelopes", "Snapshot", "Vectors"]
                    and log.strip().endswith("PASS"), "test inventory")
            require(re.findall(r"oracle ([a-f0-9]{64})", log) == list(vectors()), "vector drift")
    return pair


def exercise(work):
    for name in ["go.mod", "pair.go", "pair_test.go"]:
        (work/name).write_bytes(boot.read(ROOT/"validation/replicas", name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "."], work), "format")
    run(["go", "vet", "./..."], work)
    result = run(["go", "test", "-cover", "-count=1", "./..."], work)
    require("coverage: 100.0% of statements" in result, "coverage")
    before = linux(work)
    bad = "pair got"
    for old, new, case, reason in [
        ("r.Ticket != ticket", "uint32(r.Ticket) != uint32(ticket)", "Binding", bad),
        (" || !r.Complete", "", "Binding", bad),
        ("word(m[128:]) > 1", "word(m[128:]) > 2", "Envelopes", bad),
        ("count < 2", "count < 1", "Binding", "unsupported slots"),
        ("count > 3", "count > 4", "Binding", "unsupported slots"),
        ("slot >= count", "slot > count", "Binding", "invalid slot"),
        ("r.Offset != pos", "uint32(r.Offset) != uint32(pos)", "Binding", bad),
        ("!bytes.Equal(g, records[1].Data)", "false", "Copies", bad),
        ("!digestOK(g, 8)", "false", "Bounds", bad),
        ("size > 1<<20", "size >= 1<<20", "Bounds", bad),
        ("size%512 != 0", "false", "Bounds", bad),
        ("len(m) > int(limit)", "len(m)-256 > int(limit)", "Envelopes", bad),
        (" || n == 0", "", "Envelopes", bad),
        ("uint64(n) * uint64(width)", "uint64(n * width)", "Bounds", bad),
        ("!digestOK(m[:256], 12)", "false", "Copies", bad),
        ("sha256.Sum256(m[256:]) !=", "false && sha256.Sum256(m[256:]) !=", "Copies", bad),
        ("records[2].Data, records[3].Data", "records[2].Data[256:], records[3].Data[256:]",
         "Copies", bad),
        ("!s.UpdateObserved || ", "", "Snapshot", "unbound state"),
        ("!s.HALObserved ||", "false ||", "Snapshot", "unbound state"),
        ("s.Slot != slot", "false", "Snapshot", "unbound state"),
        ("case 1, 4, 5:", "case 1, 4, 5: result = ReportedNone", "Snapshot", "state 1"),
        ('"MERGING", Failed', '"MERGING", Pending', "Snapshot", "state 6"),
        ("return Conflict", "return ReportedNone", "Snapshot", "state 0"),
    ]:
        with mutant(work/"pair.go", old, new):
            linux(work, case, reason)
    require(linux(work) == before, "restoration")
    print("Linux amd64 and arm64", *before)
    print("Windows ARM64 test PE, cross-build only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
