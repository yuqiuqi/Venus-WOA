"""Join eight pinned helper experiments to the immutable acceptance ledger."""
import argparse
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import ledger
from .boot import read
from .ufs import check, verify

ROOT = ledger.ROOT
SOURCE = "1ac0583f5eafd4a554c4aa54eecd015d2d5f551f"
TABLE = "d2c59f975d575ff6a5b13bfecb74d5c9459e794a7226ec987fd0182a1ac1620a"
BUNDLE = "0410197253e9ba7864400f4ac05514289da3c3edbf78a5fcc08025b2e742ef2c"
HELPERS = ("storage", "ufs_clock", "usb_irq", "battery", "layout", "panel", "finger", "swr")
inputs = ledger.load


def source_hash(path):
    parent, name = path.split("/")
    return sha256(read(ROOT / parent, name)).hexdigest()


def source_files():
    files = ["tests/linux_start.S", "tests/cross_layout.sh"]
    for name in HELPERS:
        files.extend([f"tools/{name}.c", f"tools/{name}.h", f"tests/{name}_matrix.c"])
        if name != "layout":
            files.append(f"tools/{name}.py")
    files.extend(f"tools/{name}.py" for name in (
        "ufs", "boot", "cpu", "usb", "touch", "interfaces", "reverse_review", "checkpoint_cases"))
    return sorted(files)


def bundle():
    digest = sha256()
    for path in source_files():
        digest.update(path.encode() + b"\0" + bytes.fromhex(source_hash(path)))
    return digest.hexdigest()


def manifest():
    return read(ROOT / "docs/research", "helper-evidence.tsv")


def parse(data):
    text = verify(data, TABLE).decode("ascii")
    rows = list(csv.DictReader(io.StringIO(text), delimiter="\t", strict=True))
    check(tuple(row["helper"] for row in rows) == HELPERS, "helper coverage")
    return rows


def command(name):
    check(name in HELPERS, "unknown helper")
    if name == "layout":
        return ["sh", "tests/cross_layout.sh"]
    return ["python3", "-B", "-m", "tools." + name]


def execute(name):
    args = command(name)
    if args[0] == "python3":
        args[0] = sys.executable
    with TemporaryDirectory() as tmp:
        env = dict(os.environ, TMPDIR=str(Path(tmp).resolve()), LC_ALL="C")
        result = subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=1200,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        if name != "layout":
            return result.stdout
        # The layout script also prints tool banners, PID and random paths.
        # Hash the actual files inside this invocation's private directory.
        outputs = list(Path(tmp).glob("*/layout.obj"))
        check(len(outputs) == 1, "layout output")
        directory = outputs[0].parent
        digests = [sha256(read(directory, n)).hexdigest() for n in ("layout.obj", "linux-test")]
        return (" ".join(digests) + "\n").encode("ascii")


def verify_output(profile, data):
    verify(data, profile["output_sha256"])
    for column in ("linux_arm64_elf", "arm64_coff"):
        check(profile[column].encode() in data, "missing artifact digest")


def report(replay=False):
    matrix, rows = inputs()
    states = ledger.validate(matrix, rows)
    check(bundle() == BUNDLE, "helper source bundle changed")
    profiles = parse(manifest())
    index = {row["ID"]: [] for row in rows}
    for profile in profiles:
        name = profile["helper"]
        check(source_hash(f"tools/{name}.c") == profile["c_sha256"], "C source changed")
        check((ROOT / "docs/research" / profile["report"]).is_file(), "helper report missing")
        profile["command"] = command(name)
        profile["features"] = profile["features"].split(",")
        for feature in profile["features"]:
            check(feature in index and name not in index[feature], "invalid feature link")
            index[feature].append(name)
        profile["replay"] = "NOT_RUN"
    if replay:
        for profile in profiles:
            name = profile["helper"]
            print("Running", name, file=sys.stderr, flush=True)
            verify_output(profile, execute(name))
            profile["replay"] = "MATCHED"
        check(bundle() == BUNDLE, "helper source changed during replay")
    return {
        "source_commit": SOURCE, "helper_bundle_sha256": BUNDLE,
        "source_license": "PolyForm Noncommercial 1.0.0",
        "scope": "Recorded Linux x64 and QEMU user AArch64 tests and freestanding ARM64 COFF only",
        "helpers": profiles, "driver_states": states,
        "features": [dict(row, helpers=index[row["ID"]]) for row in rows],
        "windows": {
            "run": "https://github.com/yuqiuqi/Venus-WOA/actions/runs/51596889477",
            "report": "docs/research/windows-replay.md",
            "toolbox_test_pe_sha256": "85b6a8c58279243f45dbcf1f325d1ee0de2d307ae96bbd2461e47267e7f218ab",
            "toolbox_execution": "FAILED", "wdk_compile": "NOT_ATTEMPTED",
            "wdk_link": "NOT_ATTEMPTED", "uploaded_artifacts": 0,
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="rebuild and run all eight Linux matrices")
    args = parser.parse_args()
    print(json.dumps(report(args.replay), sort_keys=True, indent=2))
