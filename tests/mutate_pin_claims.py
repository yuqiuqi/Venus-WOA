"""Exercise specific assertions using disposable copies of the pin comparison."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("refs.get(provider) == TLMM", "True", "identity"),
    ("refs.get(active) == STATE", "True", "identity"),
    ("flags == 0", "True", "identity"),
    ("in names else", "not in names else", "intersection"),
    ('check(tree[path].get("status"', 'check(True or tree[path].get("status"', "status"),
    ('cells(tree[path]["reg"]) == reg', 'True', "identity"),
)


def main():
    args = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests",
            "-p", "check_pin_claims.py"]
    original = ROOT / "tools/pin_claims.py"
    source = original.read_text()
    with TemporaryDirectory() as tmp:
        for folder in ("tools", "tests"):
            shutil.copytree(ROOT / folder, Path(tmp) / folder)
        target = Path(tmp) / "tools/pin_claims.py"
        subprocess.run(args, cwd=tmp, check=True, timeout=60)
        for i, (old, new, test) in enumerate(CASES, 1):
            if source.count(old) != 1:
                raise ValueError(old)
            target.write_text(source.replace(old, new))
            result = subprocess.run(args, cwd=tmp, capture_output=True, text=True, timeout=60)
            if result.returncode != 1 or "FAIL: test_" + test + " (" not in result.stderr:
                raise RuntimeError(f"Mutant {i} survived or failed unexpectedly\n{result.stderr}")
            print("Killed", i, test)
        target.write_text(source)
        subprocess.run(args, cwd=tmp, check=True, timeout=60)
    if original.read_text() != source:
        raise ValueError("source drift")


if __name__ == "__main__":
    main()
