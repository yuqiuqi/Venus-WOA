"""Exercise specific assertions using disposable copies of the PE audit."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("result.returncode == 1", "True", "diagnostic"),
    ("sorted(blocks) == sorted(expected)", "True", "diagnostic"),
    ("verify(image, PIN)", "pass", "pin"),
    ("data[opt+120:opt+240] == bytes(120)", "True", "directories"),
    ("0x2009 <= rva", "0x2008 <= rva", "export_bounds"),
    ("== (0xaa64, 2, 0, 0, 0, 240, 0x2022)", "!= ()", "faults"),
    ("data[start:start+n] == expected.encode()", "data[start:start+n] != b''", "faults"),
)


def main():
    args = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests",
            "-p", "check_link.py"]
    original = ROOT / "tools/link_check.py"
    source = original.read_text()
    with TemporaryDirectory() as tmp:
        for folder in ("tools", "tests", "docs"):
            shutil.copytree(ROOT / folder, Path(tmp) / folder)
        target = Path(tmp) / "tools/link_check.py"
        subprocess.run(args, cwd=tmp, check=True, timeout=60)
        for i, (old, new, test) in enumerate(CASES, 1):
            if source.count(old) != 1:
                raise ValueError(old)
            target.write_text(source.replace(old, new))
            result = subprocess.run(args, cwd=tmp, capture_output=True, text=True, timeout=60)
            if result.returncode != 1 or "ERROR:" in result.stderr or "FAIL: test_" + test + " (" not in result.stderr:
                raise RuntimeError(f"Mutant {i} survived or failed unexpectedly\n{result.stderr}")
            print("Killed", i, test)
        target.write_text(source)
        subprocess.run(args, cwd=tmp, check=True, timeout=60)
    if original.read_text() != source:
        raise ValueError("source drift")


if __name__ == "__main__":
    main()
