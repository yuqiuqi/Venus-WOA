"""Change only temporary copies. Require exactly the intended assertion failure."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def suite(work, name=None):
    log = run([sys.executable, "-B", "-m", "unittest", "discover",
               "-s", "tests", "-p", "check_current.py"], work, rc=int(name is not None))
    check("Ran 9 tests" in log and "ERROR:" not in log, "test execution")
    if name:
        check(f"FAIL: test_{name} " in log and "AssertionError" in log and
              "FAILED (failures=1)" in log, "unexpected failure " + log[-800:])


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for folder in ("tools", "tests", "docs"):
        shutil.copytree(ROOT / folder, root / folder)
    suite(root)
    for before, after, target in [
        ("bundle() == BUNDLE and", "bool(bundle()) and", "source"),
        ("tuple(PINS) == tuple(probe.EXTRA)", "True", "coverage"),
        ("verify(data, output)", "pass", "output"),
        ("validate(execute(name), output, elf)", "pass", "sequence"),
        ("elf.encode() in data", "True", "elf"),
        ('bundle() == BUNDLE, "inputs', 'True, "inputs', "after"),
        ('data = verify(execute', 'return {}\n    data = verify(execute', "integration"),
        ('replay="NOT_RUN"', 'replay="MATCHED"', "snapshot"),
        ('optional=links["optional"]', 'optional=False', "snapshot"),
    ]:
        with mutant(root / "tools/current.py", before, after):
            suite(root, target)
    suite(root)
