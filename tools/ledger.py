"""Read-only snapshot checks for the Venus offline evidence ledger."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path

from .boot import read
from .ufs import check, verify

ROOT = Path(__file__).resolve().parents[1]
MATRIX = "b41498496ede6fbc7aaaae0e90c0b42424acf389c6665d6dec60932df84da5ec"
LEDGER = "45ff4e82d0c0c1f29d140da38bb4212638da72f6fc54741cb37cc781f537accf"
RECEIPTS = {
    "ufs": "389549b3a123b02fcf8131da0730c4c3494ff21cb44bee923dd27d819a67d411",
    "boot": "d936831b84c210f79ed0e925d04060bd39001827f9a1a00620f766e6f922dc42",
    "cpu": "51983f179a6d2ce5bef4742175639ec1b1a3913ca0125c560871a0c04960035c",
    "usb": "ed1e068fbd11f57048b64f8d4716cf81bd68cf962c3310e83e1f7568fccea590",
    "touch": "71cd9d19045a510b71717bd528005df688e5062088e618b26a49e1ab724f2948",
    "interfaces": "b6c1592a65ec90667fde0f89adb68022b9885a0a92a93b2fa207245d43fc7fc2",
}
REPORTS = {
    "M0-offline-evidence.md", "ROADMAP.md", "research/power-thermal-charging.md",
    "research/acpi-board-resources.md", "research/ufs-storage.md", "research/boot-trace.md",
    "research/cpu-platform.md", "research/usb-roles.md", "research/touch-panel.md",
    "research/audio-radio.md",
}


def load():
    def parse(name, delimiter, expected):
        data = read(ROOT / "docs", name).replace(b"\r\n", b"\n")
        verify(data, expected)
        return list(csv.DictReader(io.StringIO(data.decode()), delimiter=delimiter, strict=True))
    return parse("hardware-acceptance.csv", ",", MATRIX), parse("offline-ledger.tsv", "\t", LEDGER)


def validate(matrix, rows):
    canonical, snapshot = load()
    check(matrix == canonical, "acceptance matrix changed")
    check(len(matrix) == len(rows) == 68, "coverage")
    seen = set()
    for original, row in zip(matrix, rows, strict=True):
        key = original["ID"]
        check(key not in seen and row["ID"] == key, "duplicate or reordered ID")
        seen.add(key)
        check(row["Capability"] == original["Capability"], key + " capability")
        check(row["Static"] in {"BASELINE", "REFERENCE", "PARTIAL", "CONFLICT"},
              key + " static state")
        check(row["Report"] in REPORTS and (ROOT / "docs" / row["Report"]).is_file(),
              key + " missing report")
        check(row["Blocker"].strip() and row["NextEvidence"].strip(), key + " evidence gap")
        check(row["Compile"] == "NOT_BUILT" and row["Virtual"] == "NOT_MODELED"
              and row["WindowsRuntime"] == "NOT_RUN"
              and row["Physical"] == original["Physical status"] == "NOT_TESTED",
              key + " unsupported promotion")
    check(rows == snapshot, "unreviewed ledger change")
    return dict(rows=len(rows), static=Counter(r["Static"] for r in rows),
                compile="NOT_BUILT", virtual="NOT_MODELED", windows="NOT_RUN",
                physical="NOT_TESTED")


def replay(folder):
    for name, digest in RECEIPTS.items():
        filename = name + ".json"
        try:
            data = read(folder, filename)
        except FileNotFoundError as exc:
            raise ValueError("missing receipt " + filename) from exc
        record = json.loads(verify(data, digest))
        check(record["tier"] == "static" and record["physical"] == "NOT_TESTED",
              name + " invalid evidence tier")
    return sorted(RECEIPTS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, help="Compare all six private CLI outputs")
    args = parser.parse_args()
    try:
        result = validate(*load())
        result["receipt_comparison"] = replay(args.receipts) if args.receipts else "NOT_RUN"
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
