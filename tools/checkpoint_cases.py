"""Black-box Linux rehearsal cases. Optional reviewed local preview archives only."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import time

PINS = {"x64": "ed82b78efd4a611cd285408e1c2861897909082f0542798c85abba3bfca4b4d8",
        "arm64": "537d0aef0ccaa2c13c466db2d849ae54e036745cbda8fc9e6ea7108e2e60d0bc"}
YES = "\n\nREHEARSE ONLY\n"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def cases(command, root, preview):
    def call(folder, verb, rc, answers=""):
        p = subprocess.run([*command, verb], text=True, input=answers, capture_output=True,
                           cwd=folder, timeout=30)
        require(p.returncode == rc, (folder.name, verb, rc, p.returncode, p.stdout, p.stderr))
        return p.stdout

    def state(folder, expected):
        data = json.loads(call(folder, "diagnose", 0))
        require((data["Hardware"], data["Physical"], data["Next"]) ==
                ("DISABLED", "NOT_TESTED", expected), data)

    def complete(folder):
        text = call(folder, "resume", 0, YES)
        positions = [text.index(f"] {name} - ") for name in ("screen", "review", "risk")]
        require(positions == sorted(positions), "wrong prompt order")
        state(folder, "complete")

    checkpoint = Path("venus-session/checkpoint.json")
    for i, step in enumerate(("screen", "review", "risk")):
        folder = root / step
        folder.mkdir()
        output = call(folder, "demo", 2, "\n" * i)
        require(preview or output.count("Time remaining (seconds)") == i + 1, step)
        state(folder, step)
        stopped = call(folder, "resume", 2)
        require("] screen - " in stopped and "] review - " not in stopped, "skipped restart")
        state(folder, "screen")
        complete(folder)
        call(folder, "resume", 1, YES)

        # Observe a complete bookmark before stopping this child at its input wait.
        folder = root / ("stop-" + step)
        folder.mkdir()
        proc = subprocess.Popen([*command, "demo"], stdin=subprocess.PIPE, cwd=folder,
                                stdout=subprocess.DEVNULL)
        try:
            proc.stdin.write(b"\n" * i)
            proc.stdin.flush()
            deadline = time.monotonic() + 30
            while True:
                require(time.monotonic() < deadline and proc.poll() is None, step)
                try:
                    if json.loads((folder / checkpoint).read_bytes())["Next"] == step:
                        break
                except (FileNotFoundError, json.JSONDecodeError):
                    pass
                time.sleep(0.01)
        finally:
            proc.kill()
            proc.wait(timeout=10)
            proc.stdin.close()
        require(proc.returncode == -9, "child did not stop as expected")
        state(folder, step)
        complete(folder)

    for fault in ("missing", "truncated", "forged", "directory", "pending", "unterminated"):
        folder = root / fault
        folder.mkdir()
        path = folder / checkpoint
        if fault == "unterminated":
            call(folder, "demo", 0 if preview else 2, YES[:-1])
            state(folder, "complete" if preview else "risk")
            continue
        call(folder, "demo", 2)
        if fault == "pending":
            path.with_name(".pending-example").write_bytes(b"{")
        elif fault == "truncated":
            path.write_bytes(b"{")
        elif fault == "forged":
            raw = path.read_bytes()
            require(b'"Next":"screen"' in raw, "wrong fixture")
            path.write_bytes(raw.replace(b'"Next":"screen"', b'"Next":"install"'))
        else:
            path.unlink()
            if fault == "directory":
                path.mkdir()
        call(folder, "resume", 0 if preview and fault == "pending" else 1, YES)


def historical(directory):
    for arch, pin in PINS.items():
        data = (directory / f"venus-toolbox-0.1.0-preview.2-linux-{arch}.tar.gz").read_bytes()
        require(sha256(data).hexdigest() == pin, "archive digest mismatch")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "venus"
            with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
                member = archive.getmember("venus")
                require(member.isfile(), "expected regular executable")
                binary.write_bytes(archive.extractfile(member).read())
            binary.chmod(0o700)
            cases([binary] if arch == "x64" else ["qemu-aarch64", binary], root, True)
            print("preview.2", arch, sha256(binary.read_bytes()).hexdigest(),
                  "reproduced pending-file and incomplete-line acceptance")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    historical(parser.parse_args().directory)
