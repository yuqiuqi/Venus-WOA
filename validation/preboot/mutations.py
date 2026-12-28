"""Run only from the trusted checkout root. Edit temporary copies only."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from tools.reverse_review import ROOT, mutant, require


def test(work, name, rc, signal):
    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "validation.preboot.check_audit.Boot." + name],
        cwd=work, env=dict(os.environ, PYTHONPATH=str(ROOT)), text=True, timeout=60,
        stderr=subprocess.STDOUT, stdout=subprocess.PIPE)
    require(result.returncode == rc and signal in result.stdout, result.stdout)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        directory = work/"validation/preboot"
        directory.mkdir(parents=True)
        for folder in (directory, directory.parent):
            (folder/"__init__.py").touch()
        for name in ("audit.py", "check_audit.py"):
            shutil.copyfile(ROOT/"validation/preboot"/name, directory/name)
        for old, new, case, signal in [
            ('policy == "disabled"', 'policy != "enabled"', "test_registration",
             "AssertionError: Tuples differ"),
            ("if directory:", "if directory and force:", "test_registration",
             "AssertionError: Tuples differ"),
            ("start + span <= 2**64", "start + span", "test_container",
             "AssertionError: ValueError not raised"),
            ("base + size <= start", "base + size - 1 <= start", "test_container",
             "AssertionError: ValueError not raised"),
        ]:
            test(work, case, 0, "OK")
            with mutant(directory/"audit.py", old, new):
                test(work, case, 1, signal)
            test(work, case, 0, "OK")
