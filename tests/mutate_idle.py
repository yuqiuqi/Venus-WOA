"""Run from the trusted root with python3 -B tests/mutate_idle.py."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def suite(work, name=None):
    output = run([sys.executable, "-B", "-m", "unittest", "discover",
                  "-s", "tests", "-p", "check_idle.py"], work, rc=int(name is not None))
    check("Ran 4 tests" in output and "ERROR:" not in output, "test execution")
    if name:
        check(f"FAIL: test_{name} " in output and "AssertionError" in output and
              "FAILED (failures=1)" in output, "unexpected failure")


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for path in ["tests/check_idle.py", "tools/idle.py", "tools/boot.py",
                 "tools/ufs.py", "tools/cpu.py"]:
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_bytes((ROOT / path).read_bytes())
    suite(root)
    for before, after, target in [
        ("entry + leave", "leave", "difference"),
        ("a[1] - b[1]", "b[1] - a[1]", "difference"),
        ("int(match[7], 16) == 0x40000004", "True", "namespace"),
        ('"wakeup-latency-us" not in state', "True", "resource"),
        ("targets == [targets[0]]*4 + [targets[4]]*4", "True", "dependencies"),
    ]:
        with mutant(root / "tools/idle.py", before, after):
            suite(root, target)
    suite(root)
