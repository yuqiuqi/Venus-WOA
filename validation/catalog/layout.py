"""Offline GPT pair comparison. No storage interfaces or device requests."""
import argparse
from pathlib import Path
import re
from struct import pack, unpack_from
import subprocess
from tempfile import TemporaryDirectory

from tools import boot
from tools.reverse_review import mutant, require, run
from validation.catalog.replay import DIR, fragments, build

TARGETS = (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"]))


def linux(work, failure=None):
    hashes = []
    for arch, cmd in TARGETS:
        hashes.append(build(work, "linux", arch))
        log = run(cmd + ["-test.v", "-test.run=^TestPair"], work, rc=int(bool(failure)))
        if failure:
            case, message = failure
            require("--- FAIL: TestPair"+case+" " in log and message in log and
                    "panic:" not in log, "unexpected mutant failure "+log)
        else:
            require(sorted(re.findall(r"^--- PASS: (\w+) ", log, re.M)) ==
                    ["TestPair", "TestPairHeaders", "TestPairIdentity", "TestPairWindows"]
                    and log.strip().endswith("PASS"), "test inventory")
    return hashes


def private(work, root):
    data = fragments(root)
    disks, ids, pairs = set(), set(), []
    frame = bytearray()
    for group, last in enumerate([2785284, 2186, 2186, 1348, 671460, 6660]):
        copies = [data[i*20480:(i+1)*20480] for i, g in enumerate("012223345555")
                  if int(g) == group]
        h = copies[0]
        disk = h[56:72]
        require(any(disk) and disk not in disks and all(r[56:72] == disk for r in copies),
                "disk identity")
        disks.add(disk)
        n, = unpack_from("<I", h, 80)
        rows = [h[i:i+128] for i in range(4096, 4096+128*n, 128) if any(h[i:i+16])]
        for row in rows:
            key = row[16:32]
            require(any(key) and key not in ids, "partition identity")
            ids.add(key)
        roles = {}
        for record in copies:
            here, other = unpack_from("<QQ", record, 24)
            require({here, other} == {1, last} and roles.setdefault(here, record) == record,
                    "template roles")
        if len(roles) != 2:
            continue
        pairs.append(group)
        lo, hi = unpack_from("<QQ", h, 40)
        w = pack("<II16sQQI4x", 1, len(rows), disk, lo*4096, (hi+1-lo)*4096, n)
        for ordinal, row in enumerate(reversed(rows), 1):
            start, end = unpack_from("<QQ", row, 32)
            w += pack("<I4xQQI4x", 1, start*4096, (end+1-start)*4096, ordinal)
            w += row[:32]+row[48:]
        frame.extend(pack("<I", len(w))+roles[1]+roles[last]+w)
    require(len(ids) == 120 and pairs == [2, 3, 5], "template inventory")
    for _, cmd in TARGETS:
        for sample, rc, marker in ((frame, 0, b"--- PASS: TestLayoutProjection "),
                                   (frame[:-1], 1, b"span"), (frame+b"x", 1, b"trailing")):
            r = subprocess.run(cmd+["-test.v", "-test.run=^TestLayoutProjection$", "-projection"],
                               cwd=work, input=sample, timeout=60, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT)
            require(r.returncode == rc and marker in r.stdout and b"panic:" not in r.stdout,
                    "private comparison "+str(r.stdout[:260]))
    print("Six template groups, 120 distinct active IDs. Synthetic projections 2/3/5 all UnusedResidue.")


def exercise(work, root):
    files = ["catalog.go", "catalog_test.go", "match.go", "match_test.go"]
    for name in files+["go.mod"]:
        (work/name).write_bytes(boot.read(DIR, name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l"]+files, work), "format")
    run(["go", "vet", "."], work)
    result = run(["go", "test", "-count=1", "-cover", "."], work)
    require("coverage: 100.0% of statements" in result, "statement coverage")
    before = linux(work)
    if root:
        private(work, root)
    print("Linux amd64 and arm64", *before)
    for old, new, case in [
        ("s.Status != 0 || ", "", ""),
        ("s.Ticket != ticket", "uint32(s.Ticket) != uint32(ticket)", ""),
        ("last < 11", "last <= 11", ""),
        ("n == 0 || ", "", ""),
        ("last > 1<<51-2", "last > 1<<51-1", ""),
        ("info.Descending != 0", "info.Descending > 1", "Identity"),
        ("le.Uint64(b[72:]) != last-4", "false", "Headers"),
        ("!bytes.Equal(p[80:88], b[80:88])", "false", "Headers"),
        ("!bytes.Equal(a, b[4096:])", "false", "Headers"),
        ("empty(p[56:72])", "false", "Identity"),
        ("numbers[number] || ", "", "Windows"),
        ("row[28] != 0", "false", "Windows"),
        ("id == [16]byte{}", "false", "Identity"),
        ("start < 6", "start < 5", "Identity"),
        ("end > last-5", "end > last-4", "Identity"),
        ("0x0000fffffffffff8", "0x0000fffffffffff0", "Identity"),
        ("start <= prev.end", "start < prev.end", "Identity"),
        ("!bytes.Equal(entry[48:], row[64:])", "false", "Windows"),
        ("le.Uint64(row[16:]) != (end-start+1)*4096", "false", "Windows"),
        ("le.Uint64(w[32:]) != (last-10)*4096", "false", "Windows"),
        ("info.Residue != 0", "info.Residue > 1", ""),
    ]:
        with mutant(work/"match.go", old, new):
            reason = {"info.Residue != 0": "lost residue", "last < 11": "lost minimum pair"}
            linux(work, (case, reason.get(old, "accepted unmatched pair")))
    require(linux(work) == before, "restoration")
    print("Windows ARM64 test PE, compile only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), args.private)
