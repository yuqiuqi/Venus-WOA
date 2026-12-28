"""Offline differential replay. Build only our synthetic Go tests and run Linux targets."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, require, run

DIR = ROOT/"validation/handoff"


def build(work, system, arch):
    out = system + "-" + arch
    run(["env", "GOOS=" + system, "GOARCH=" + arch, "go", "test", "-trimpath",
         "-buildvcs=false", "-c", "-o", out, "."], work)
    data = boot.read(work, out)
    if system == "windows":
        info = run(["llvm-readobj", "--file-headers", out], work)
        require("IMAGE_FILE_MACHINE_ARM64" in info, "PE machine")
    else:
        architecture(data, 62 if arch == "amd64" else 183)
    return sha256(data).hexdigest()


def linux(work, case=None, expected=None):
    pair = []
    for arch, cmd in (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"])):
        pair.append(build(work, "linux", arch))
        if case:
            result = run(cmd + ["-test.run=^" + case + "$"], work, rc=1)
            require(expected in result and "panic:" not in result, "wrong mutant failure " + result)
        else:
            result = run(cmd + ["-test.v"], work)
            require(result.strip().endswith("PASS"), "test exit")
            names = sorted(re.findall(r"^--- PASS: (\w+) ", result, re.M))
            require(names == ["TestAggregateLimit", "TestBitChanges", "TestBoundary", "TestDetached",
                              "TestDuplicateFADT", "TestGraph", "TestLengths",
                              "TestLimits", "TestList", "TestReject", "TestReplacement",
                              "TestSpanLimit", "TestTranscript"], "test inventory")
    return pair


def exercise(work, samples):
    for name in ("chain.go", "chain_test.go", "go.mod"):
        (work/name).write_bytes(boot.read(DIR, name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "chain.go", "chain_test.go"], work), "format")
    run(["go", "vet", "."], work)
    result = run(["go", "test", "-count=1", "-cover", "."], work)
    require("coverage: 100.0% of statements" in result, "statement coverage")
    before = linux(work)
    fail = "accepted invalid chain"
    for old, new, case, signal in [
        (" || len(spans) > 512", "", "TestSpanLimit", fail),
        ("n > remaining", "n >= remaining", "TestAggregateLimit", "exact aggregate"),
        ("n > remaining", "n > 16<<20", "TestAggregateLimit", fail),
        ("f != nil || ", "", "TestDuplicateFADT", fail),
        (' || (p == 36 && string(b[:4]) != "FACP")', "", "TestReject/FADT_second", fail),
        (' || string(body[:4]) != "DSDT"', "", "TestReject/DSDT_identity", fail),
        (" || r[15] != 2", "", "TestReject/revision", fail),
        (" || r[15] != 2 || le.Uint32(r[20:]) != 36", " || r[15] != 2", "TestReject/RSDP_length", fail),
        ("s.Generation != generation", "s.Generation == 0", "TestReject/generation", fail),
        ("!zero(r[:20]) || ", "", "TestReject/legacy_checksum", fail),
        ("!zero(r) || ", "", "TestReject/extended_checksum", fail),
        ("a-prev <", "a-prev ==", "TestReject/overlap", fail),
        ("uint64(n-1)", "uint64(n)", "TestBoundary", "final byte"),
        ("d < 1<<32", "d < 1<<33", "TestGraph", "valid chain"),
        ("ioTable != nil || ", "", "TestList", fail),
        ("h.Write(b)", "h.Write(b[:8])", "TestReplacement", "missed replacement"),
    ]:
        with mutant(work/"chain.go", old, new):
            linux(work, case, signal)
    require(linux(work) == before, "restoration")
    if samples:
        name = "venus-dsdt.aml"
        raw = ufs.verify(boot.read(samples, name), ufs.PINS[name])
        require(boot.initial(raw) == 0xABCABCAB, "raw marker")
        for cmd in (["./linux-amd64"], ["qemu-aarch64", "linux-arm64"]):
            for data, code, marker in ((raw, 0, b"PASS"), (raw[:-1], 1, b"wrong private input")):
                proc = subprocess.run(cmd + ["-test.run=^TestDetached$", "-test.v", "-reference"],
                                      cwd=work, input=data, timeout=60, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT)
                require(proc.returncode == code and b"=== RUN   TestDetached" in proc.stdout and
                        marker in proc.stdout, "reference replay")
        print("Raw reference DSDT only, synthetic parent chain, installed STOR unknown")
    print("Linux amd64 and arm64", *before)
    print("Windows arm64 test PE, compile only", build(work, "windows", "arm64"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), args.private)
