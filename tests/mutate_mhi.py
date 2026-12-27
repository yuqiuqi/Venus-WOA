"""Run from the trusted root with python3 -B tests/mutate_mhi.py."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def suite(work, name=None):
    output = run([sys.executable, "-B", "-m", "unittest", "discover",
                  "-s", "tests", "-p", "check_mhi.py"], work, rc=int(name is not None))
    check("Ran 5 tests" in output and "ERROR:" not in output, "test execution")
    if name:
        check(f"FAIL: test_{name} " in output and "AssertionError" in output and
              "FAILED (failures=1)" in output, "unexpected failure")


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for path in [ROOT / "tests/check_mhi.py", *ROOT.glob("tools/*.py")]:
        target = root / path.relative_to(ROOT)
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(path.read_bytes())
    suite(root)
    for before, after, target in [
        ("allocated < rings", "allocated > rings", "counts"),
        ("count = len(rows) + 1", "count = len(rows)", "reference"),
        ("base == cursor", "base >= 0", "partition"),
        ('"mhi,offload" not in props', "True", "properties"),
        ("vector < allocated", "vector <= allocated", "vector_space"),
        ("vector not in requests", "True", "vector_space"),
        ("priority >= 2", "priority == 2", "vector_space"),
    ]:
        with mutant(root / "tools/mhi.py", before, after):
            suite(root, target)
    suite(root)
