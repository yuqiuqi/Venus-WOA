"""Offline replay of the one-time Windows validation argument failure on Linux."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .boot import read
from .reverse_review import ENV, GO, ROOT, mutant, require, run
from .ufs import verify

SOURCES = {
    "go.mod": "b24d13476fdb4d2aa1dcc4d7fbd72fbcafa7dc2a89b9e4b633332db4f1ab2fdb",
    "main.go": "e6ded444f7c19f747064323567032213d48db6110d7cf3782edccd86c9b64eea",
    "main_test.go": "92f93fc305b06954a7922e4b05abdcc23836a64ba17e5ccbfbc0272f1aa027bb",
    "model.go": "5919b9475bab2cd484a6a9cc555afd76590d2b7bab35f5c289b61b838bc14399",
    "negative_test.go": "3efa7c104425cdaab3e1f9ae5ead13375ccafe29811da0b8db86eed7e02b197f",
    "rehearsal_test.go": "9d937c947b68ece4f30ceb8b710ba3b4eff69f947dc4ce296545abae892b8c15",
}
WINDOWS = "85b6a8c58279243f45dbcf1f325d1ee0de2d307ae96bbd2461e47267e7f218ab"
COMMAND = ["pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File", "arguments.ps1"]


def replay(work):
    module = work / "toolbox"
    module.mkdir()
    for name, digest in SOURCES.items():
        (module / name).write_bytes(verify(read(ROOT / "toolbox", name), digest))
    script = work / "receipt.ps1"
    script.write_bytes(read(ROOT / "validation", script.name))
    (work / "arguments.ps1").write_bytes(read(ROOT / "tests", "arguments.ps1"))
    require(run(["go", "version"]).strip() == "go version go1.27.5 linux/amd64", "Go pin")
    require("10.0.13" in run(["qemu-aarch64", "--version"]).splitlines()[0], "QEMU pin")
    for binary, arm in (("native.test", False), ("guest.test", True)):
        run(GO + ["-c", "-o", work / binary], module, arm=arm)
    subprocess.run(GO + ["-c", "-o", work / "toolbox.test.exe"], cwd=module,
                   env=dict(ENV, GOOS="windows", GOARCH="arm64"), timeout=300, check=True)
    verify(read(work, "toolbox.test.exe"), WINDOWS)
    print("Matched Windows ARM64 test cross-build", WINDOWS)

    def invoke(rc=0):
        env = dict(ENV, POWERSHELL_TELEMETRY_OPTOUT="1", POWERSHELL_UPDATECHECK="Off")
        result = subprocess.run(COMMAND, cwd=work, env=env, timeout=300, text=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        require(result.returncode == rc, result.stdout)
        return result.stdout

    def clean():
        output = invoke()
        require(output.splitlines() == [
            "Reproduced unquoted option failure (exit 2)",
            "native passed 68 entries, rejected 14 faults",
            "guest passed 68 entries, rejected 14 faults",
        ], output)
        return output

    original = clean()
    print(original, end="")
    for before, after, reason in [
        ("$code -ne 0", "$code -gt 1", "exit"),
        ("!$lines[-1].Equals('PASS', [StringComparison]::Ordinal)", "$false", "summary"),
        ("Count -ne 1", "Count -lt 1", "summary"),
        ("throw 'incomplete'", "return", "incomplete"),
        ("throw 'format'", "continue", "format"),
        ("$digest -ne", "$false -and $digest -ne", "inventory"),
    ]:
        with mutant(script, before, after):
            output = invoke(3)
            require(output.splitlines()[1:] == ["Missed " + reason] * (4 if reason == "incomplete" else 2), output)
    require(clean() == original, "restored output")
    print("6 receipt mutants killed, 0 survived. Windows tests not run.")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        replay(Path(tmp).resolve())
