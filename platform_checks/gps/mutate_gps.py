"""Run only project-owned Python code against disposable source copies."""
import argparse
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from tools.reverse_review import PY, ROOT, mutant, run
from tools.ufs import check

PUBLIC = [
    ("build >= MINIMUM", "build > MINIMUM"),
    ("build >= 22000", "build > 22000"),
    ('arch == "arm64"', "True"),
    ("hid == HID", "True"),
    ("type(build) is int", "True"),
    ("build in CLIENTS", "True"),
    ("len(values) == 1", "len(values) >= 1"),
    ("header[1] not in out", "True"),
]
PRIVATE = [
    ('("", ".hw", ".services")', '("", ".hw")', "wudfrd.nt.services"),
    ('("", ".hw", ".services")', '("", ".services")', "wudfrd.nt.hw"),
    ('expect(wdf, "umdfserviceorder", "qcgnss")', 'pass', "umdfserviceorder"),
    ('check(interfaces.block(clean, "Device", name) == expected, name)', 'check(name == "GLNK" or interfaces.block(clean, "Device", name) == expected, name)', "QCOM1A84"),
]


def replay(inputs):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "tools").mkdir()
        (root / "tests").mkdir()
        (root / "platform_checks/gps").mkdir(parents=True)
        for p in [*ROOT.glob("tools/*.py"), *ROOT.glob("platform_checks/gps/*.py"), ROOT / "tests/check_gps.py"]:
            copyfile(p, root / p.relative_to(ROOT))
        target = root / "platform_checks/gps/gps.py"
        public = PY + ["unittest", "discover", "-s", "tests", "-p", "check_gps.py"]
        run(public, root)
        for before, after in PUBLIC:
            with mutant(target, before, after):
                result = run(public, root, rc=1)
                check("AssertionError" in result and "errors=" not in result, "unexpected failure")
        if inputs:
            private = PY + ["platform_checks.gps.gps", *(str(p.resolve()) for p in inputs)]
            expected = run(private, root)
            for before, after, token in PRIVATE:
                with mutant(target, before, after):
                    result = run(private, root, rc=1)
                    check(result.strip().endswith("ValueError: surviving fault " + token),
                          "unexpected private failure")
            check(run(private, root) == expected, "changed report")
        run(public, root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path)
    replay(parser.parse_args().private)
