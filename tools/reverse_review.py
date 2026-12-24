"""Run from a clean, trusted checkout with the offline toolchain on PATH."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import storage

ROOT = storage.ROOT
PY = [sys.executable, "-B", "-m"]
GO = ["go", "test", "-tags=purego", "-trimpath", "-buildvcs=false"]
ENV = dict(os.environ, GOENV="off", GOFLAGS="", GOWORK="off", GOOS="linux", GOARCH="amd64",
           GOTOOLCHAIN="local", GOPROXY="off", CGO_ENABLED="0", GOAMD64="v1", GOARM64="v8.0")
for key in ("GOEXPERIMENT", "GODEBUG", "PYTHONPATH", "PYTHONOPTIMIZE"):
    ENV.pop(key, None)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(cmd, cwd=ROOT, rc=0, arm=False, answers=''):
    result = subprocess.run(cmd, cwd=cwd, env=dict(ENV, GOARCH="arm64") if arm else ENV,
                            timeout=300, input=answers, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    require(result.returncode == rc, f"{cmd} expected {rc}, got {result.returncode}\n{result.stdout}")
    return result.stdout


@contextmanager
def mutant(path, before, after):
    source = path.read_bytes()
    require(source.count(before.encode()) == 1, f"ambiguous mutation {before}")
    try:
        path.write_bytes(source.replace(before.encode(), after.encode()))
        yield
    finally:
        path.write_bytes(source)
        require(path.read_bytes() == source, "restore failed")
    print("killed", path.name, before, "->", after)


def go_suite(module):
    native = run(GO + ["-v", "-count=1"], module)
    binary = module.parent / "arm-test"
    run(GO + ["-c", "-o", binary], module, arm=True)
    arm = run(["qemu-aarch64", binary, "-test.v"], module)

    def passed(log):
        require("SKIP:" not in log and log.strip().splitlines().count("PASS") == 1, log)
        return sorted(re.findall(r"--- PASS: (\S+)", log))

    names = passed(native)
    require(len(names) == 66 and names == passed(arm) and {"TestInputTimeout/P", "TestSyntheticStates", "TestWalk",
            "TestMutatedRecords", "TestPromptDisconnect", "FuzzRecord/seed#6"} <= set(names),
            "different or missing Go cases")
    digest = sha256(binary.read_bytes()).hexdigest()
    require(digest == "fc1eb560f226e8e1aa32bd502704b402671a281c463b50a0eea6d9d4a82988a6", digest)
    print("Go cases including parents", len(names), "ARM64 SHA256", digest)
    print(run(GO + ["-count=1", "-cover"], module).split("coverage: ")[-1].splitlines()[0])


def challenge(work):
    module = work / "toolbox"
    for name, old, new, case, witness in [
        ("model.go", "!identity(d.Devices)", "false", "TestGuardReasons/identity", "want identity got"),
        ("model.go", "digest(b) != item.SHA256", "len(b) == 0", "TestGuardReasons/payload", "want payload got"),
        ("main.go", "err != nil || strings.TrimSuffix", "err == io.EOF || strings.TrimSuffix",
         "TestInputTimeout/P", "timeout accepted after")]:
        with mutant(module / name, old, new):
            pattern = "/".join("^" + part + "$" for part in case.split("/"))
            log = run(GO + ["-count=1", "-run", pattern], module, rc=1)
            require("--- FAIL: " + case + " " in log and witness in log, log)

    timer = PY + ["unittest", "discover", "-s", "tests", "-p", "test_timer_contract.py"]
    run(timer, work)
    with mutant(work / "tools/timer_contract.py", "16 <= number < 32", "16 <= number <= 32"):
        log = run(timer, work, rc=1)
        require("FAIL: test_checksum_and_limits" in log and "ValueError not raised : 48" in log
                and "FAILED (failures=1)" in log, log)
    run(timer, work)

    vectors = storage.vectors(list(storage.synthetic())).encode("ascii")
    require(sha256(vectors).hexdigest() == "d56e6675ce93e706f23b558550d5507ccf6ad928163665691132903dd93cdd05",
            "unexpected synthetic corpus")
    print("vector SHA256", sha256(vectors).hexdigest())
    (work / "vectors.inc").write_bytes(vectors)

    def matrix(rc):
        run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I.",
             "tools/storage.c", "tests/storage_matrix.c", "-o", "matrix"], work)
        run(["./matrix"], work, rc=rc)

    matrix(0)
    for rc, (old, new) in enumerate([
            ("last < first", "last <= first"),
            ("(stream | mask) == (output | mask)", "stream == output"),
            ("gsi - 32", "gsi - 31")], 1):
        with mutant(work / "tools/storage.c", old, new):
            matrix(rc)
    matrix(0)


def walkthrough(work):
    binary = work / "venus"
    run(["go", "build", "-tags=purego", "-trimpath", "-buildvcs=false", "-o", binary, "."],
        work / "toolbox")
    user = work / "session"
    user.mkdir()
    phrase = "\n\nREHEARSE ONLY"
    run([binary, "demo"], user, rc=2, answers=phrase)
    for state in ("risk", "complete"):
        if state == "complete":
            run([binary, "resume"], user, answers=phrase + "\n")
        report = json.loads(run([binary, "diagnose"], user))
        require((report["Next"], report["Hardware"], report["Physical"]) ==
                (state, "DISABLED", "NOT_TESTED"), report)
    run([binary, "resume"], user, rc=1, answers=phrase + "\n")
    print("CLI paused, resumed, rejected replay")


def main():
    require(os.uname().machine == "x86_64" and sys.platform == "linux", "Linux x64 required")
    for args, pin in [(["go", "version"], "go1.27.5 "), (["gcc", "-dumpfullversion"], "14.2.0"),
                      (["clang", "--version"], "19.1.7"), (["ld.lld", "--version"], "19.1.7"),
                      (["qemu-aarch64", "--version"], "10.0.13")]:
        line = run(args).splitlines()[0]
        require(pin in line, line)
        print(line)
    paths = [p.relative_to(ROOT) for glob in ("tools/*.py", "toolbox/*.go", "toolbox/go.mod",
             "tests/test_timer_contract.py", "tests/storage_matrix.c", "tools/storage.[ch]")
             for p in sorted(ROOT.glob(glob))]
    originals = {p: (ROOT / p).read_bytes() for p in paths}
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        for path, data in originals.items():
            (work / path).parent.mkdir(exist_ok=True)
            (work / path).write_bytes(data)
        go_suite(work / "toolbox")
        walkthrough(work)
        challenge(work)
        for path, data in originals.items():
            require((work / path).read_bytes() == data == (ROOT / path).read_bytes(), str(path))
        go_suite(work / "toolbox")
    log = run(PY + ["unittest", "discover", "-s", "tests"])
    require("Ran 68 tests" in log and log.strip().endswith("OK"), log)
    print("Python suite passed (68 tests)")
    output = json.loads(run(PY + ["tools.storage"]))
    require(output["synthetic"] == 3528 and output["linux_sha256"] ==
            "4a4ac5bad3f55f2c3404aea688aa210b52f68e0697f8f2b38a1566753008de96", output)
    print(json.dumps(output, sort_keys=True))
    print("7 mutants killed, 0 survived. Offline scope only.")


if __name__ == "__main__":
    main()
