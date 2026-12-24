"""Exercise specific assertions using disposable copies of the ledger reader."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ('check(bundle() == BUNDLE, "helper source bundle changed")', "pass", "source_drift"),
    ("ledger.validate(matrix, rows)", "{}", "promotion"),
    ("verify(data, TABLE)", "data", "receipt_corruption"),
    ('verify(data, profile["output_sha256"])', 'pass', "output_integrity"),
    ('("linux_arm64_elf", "arm64_coff")', '("arm64_coff",)', "artifact_substitution"),
    ('("linux_arm64_elf", "arm64_coff")', '("linux_arm64_elf",)', "artifact_substitution"),
    ('check(bundle() == BUNDLE, "helper source changed during replay")', "pass", "restoration"),
    ('profile["replay"] = "NOT_RUN"', 'profile["replay"] = "MATCHED"', "scope"),
)


def main():
    args = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests",
            "-p", "check_evidence.py"]
    original = ROOT / "tools/evidence.py"
    source = original.read_text()
    with TemporaryDirectory() as tmp:
        for folder in ("tools", "tests", "docs"):
            shutil.copytree(ROOT / folder, Path(tmp) / folder)
        target = Path(tmp) / "tools/evidence.py"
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
