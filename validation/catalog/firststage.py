"""Check a conditional first-stage name projection. No Android interface."""
import argparse
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.reverse_review import ROOT, mutant, require, run
from validation.catalog.replay import fragments
from validation.handoff.replay import build

DIR = ROOT/"validation/catalog"


def profile(tree, reference):
    root = "/firmware/android"
    require(tree[root] == {"compatible": b"android,firmware\0"}, "Android DT")
    require(tree[root+"/vbmeta"] == {"compatible": b"android,vbmeta\0",
                                    "parts": b"vbmeta,boot,system,vendor,dtbo\0"}, "parts")
    base = root + "/fstab"
    require(tree[base] == {"compatible": b"android,fstab\0"} and
            [k for k in tree if k.startswith(base+"/")] == [base+"/vendor"], "single entry")
    require(tree[base+"/vendor"] == {
        "compatible": b"android,vendor\0",
        "dev": b"/dev/block/platform/soc/1d84000.ufshc/by-name/vendor\0",
        "type": b"ext4\0", "mnt_flags": b"ro,barrier=1,discard\0",
        "fsmgr_flags": b"wait,slotselect,avb\0",
        "status": b"disabled\0" if reference else b"ok\0"}, "vendor fields")
    args = ufs.string(tree["/chosen"]["bootargs"]).split()
    require([a for a in args if a.startswith(("androidboot.slot_suffix=", "androidboot.android_dt_dir="))]
            == (["androidboot.slot_suffix=_a"] if reference else []), "arguments")


def trees(samples, merged):
    name = "venus-android.dtb"
    blobs = [ufs.verify(boot.read(samples, name), ufs.PINS[name])]
    blobs.extend(ufs.verify(boot.read(merged, f"m{i}.dtb"), pin)
                 for i, pin in enumerate(boot.MERGED))
    for i, blob in enumerate(blobs):
        tree, = ufs.forest(blob)
        profile(tree, i == 0)
        base = "/firmware/android/fstab"
        for key, fields in [
            (base+"/vendor", {"fsmgr_flags": b"wait,slotselect,avb,logical\0"}),
            (base+"/vendor", {"status": b"ok\0" if not i else b"disabled\0"}),
            (base+"/system", {}),
            ("/firmware/android", {"slot_suffix": b"_b\0"}),
            ("/firmware/android/vbmeta", {"parts": b"vbmeta,boot,dtbo\0"}),
            ("/chosen", {"bootargs": b"androidboot.slot_suffix=_b\0"}),
        ]:
            try:
                profile({**tree, key: {**tree.get(key, {}), **fields}}, i == 0)
            except RuntimeError:
                continue
            raise RuntimeError("accepted altered tree")


def linux(work, case=None, message=None):
    pair = []
    for arch, cmd in (("amd64", ["./linux-amd64"]), ("arm64", ["qemu-aarch64", "linux-arm64"])):
        pair.append(build(work, "linux", arch))
        if case:
            log = run(cmd + ["-test.run=^"+case+"$"], work, rc=1)
            require("--- FAIL: "+case+" " in log and message in log and "panic:" not in log,
                    "wrong mutant failure "+log)
        else:
            log = run(cmd + ["-test.v", "-test.run=^Test(Sources|Projection)$"], work)
            names = sorted(re.findall(r"^--- PASS: (\w+) ", log, re.M))
            require(log.strip().endswith("PASS") and
                    names == ["TestProjection", "TestSources"],
                    "synthetic inventory")
    return pair


def private(work, root):
    trees(*root)
    data = fragments(root[0])
    for cmd in (["./linux-amd64"], ["qemu-aarch64", "linux-arm64"]):
        for sample, rc, marker in ((data, 0, b"--- PASS: TestStage "),
                                   (data[:-1], 1, b"length"),
                                   (data[:16]+bytes([data[16]^1])+data[17:], 1, b"fragment")):
            result = subprocess.run(cmd+["-test.run=^TestStage$", "-test.v", "-stage"],
                                    cwd=work, input=sample, timeout=60, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            require(result.returncode == rc and marker in result.stdout and
                    (result.stdout.strip().endswith(b"PASS") if not rc else
                     b"--- FAIL: TestStage " in result.stdout) and b"panic:" not in result.stdout, "private comparison")
    print("Stock scenarios A/B: group 4 vbmeta boot dtbo, no system or vendor label. Four trees, 24 faults.")


def exercise(work, root):
    for name in ("catalog.go", "catalog_test.go", "resolve.go", "resolve_test.go", "go.mod"):
        (work/name).write_bytes(boot.read(DIR, name))
    require("go1.27.5 linux/amd64" in run(["go", "version"], work), "Go host")
    require(not run(["gofmt", "-l", "catalog.go", "catalog_test.go", "resolve.go", "resolve_test.go"], work), "format")
    run(["go", "vet", "."], work)
    result = run(["go", "test", "-count=1", "-cover", "."], work)
    require("coverage: 100.0% of statements" in result, "statement coverage")
    before = linux(work)
    for old, new, case, signal in [
        ('chosen != "" && chosen != v', 'false', 'TestSources', 'source disagreement'),
        ('v != "_b"', 'v != "x"', 'TestSources', 'source disagreement'),
        ('s == ""', 's == "x"', 'TestProjection', 'empty source'),
        ('return [5]byte{}, false', 'return masks, false', 'TestProjection', 'incomplete groups'),
        ('name+s', 'name+"_a"', 'TestProjection', 'projection'),
        ('"vendor", "dtbo"', '"dtbo", "vendor"', 'TestProjection', 'projection'),
        ('|= 1 << j', '= 1 << j', 'TestProjection', 'projection'),
        ('_, exists := g.Labels[name+s]; exists', 'size := g.Labels[name+s]; size > 0',
         'TestProjection', 'projection'),
    ]:
        with mutant(work/"resolve.go", old, new):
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
    parser.add_argument("--private", type=Path, nargs=2)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), args.private)
