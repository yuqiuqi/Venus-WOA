"""Compare the existing record checker with two bounded Mu functions privately."""
import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.reverse_review import require
from validation.watch.dispatch import matrix

PINS = {
    "Page.c": (76747, "544c621cff7263653f1eced8be3dc7f71185a93ece08f241f557a73f3c005275", 2301, 2357),
    "DxeMain.c": (38523, "bf96c08f7baae086b4cde0dc7d596b61e541f3c5f305f587358bbfa1ad62698d", 788, 878),
}


def select(root, name):
    size, digest, first, last = PINS[name]
    path = root / name
    if not path.is_file() or path.is_symlink():
        raise ValueError("expected detached regular file " + name)
    with path.open("rb") as stream:
        data = stream.read(size + 1)
    if sha256(data).hexdigest() != digest:
        raise ValueError("unexpected source " + name)
    lines = data.splitlines(keepends=True)
    return b"".join(lines[:7] + lines[first - 1:last])


def replay(root):
    source = b"".join(select(root, name) for name in PINS)
    with TemporaryDirectory() as folder:
        work = Path(folder)
        for src, dst in (("retry.c", "probe.c"), ("record.c", "record.c")):
            (work / dst).write_bytes(Path(__file__).with_name(src).read_bytes())
        target = work / "selected.inc"
        target.write_bytes(source)
        baseline = matrix(work, 0)
        for code, before, after in (
            (2, b"MapKey == mMemoryMapKey", b"MapKey != mMemoryMapKey"),
            (2, b"Entry->End + 1", b"Entry->End + 0"),
            (3, b"mExitBootServicesCalled = TRUE", b"mExitBootServicesCalled = FALSE"),
            (3, b"SetTimerPeriod (gTimer, 0)", b"SetTimerPeriod (gTimer, 1)"),
            (4, b"AtRuntime = TRUE", b"AtRuntime = FALSE"),
        ):
            require(source.count(before) == 1, "ambiguous mutation")
            target.write_bytes(source.replace(before, after))
            matrix(work, code)
            print("killed on x64 and arm64", code, before.decode())
        target.write_bytes(source)
        require(matrix(work, 0) == baseline, "restoration drift")
        print("restored x64 arm64", *baseline)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    replay(parser.parse_args().directory)
