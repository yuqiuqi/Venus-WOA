"""Read one detached GenFv .Fv.txt inventory. Never infer dispatch or safety."""
from hashlib import sha256
from pathlib import Path
import argparse
import re

from tools.boot import read
from tools.ufs import check

WATCH = {
    "SecureBootProvisioningDxe": "6442BCC0-BFDF-43FA-9564-7E8389AF7B5B",
    "AdvancedFileLogger": "06E49122-4EF4-45FE-9766-E2EAF2F9472F",
    "VariableRuntimeDxe": "CBD2E4D5-7068-4FF5-B462-9822B4AD8D60",
}


def size(line, key):
    match = re.fullmatch(b"EFI_FV_"+key+b"_SIZE = 0x([1-9a-f][0-9a-f]{0,7})", line)
    check(match, "unexpected size record")
    return int(match[1], 16)


def inspect(data):
    check(type(data) is bytes and len(data) <= 1048576, "text input")
    nl = b"\r\n" if b"\r" in data else b"\n"
    check(data.endswith(nl) and 3 <= data.count(nl) <= 4098, "record count or ending")
    total_line, taken_line, *rows = data[:-len(nl)].split(nl)
    total, taken = size(total_line, b"TOTAL"), size(taken_line, b"TAKEN")
    check(taken <= total, "occupied size")
    offsets = set()
    files = {}
    for row in rows:
        match = re.fullmatch(b"0x([0-9A-F]{8}) ([0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12})", row)
        check(match, "unexpected file record")
        offset, guid = int(match[1], 16), match[2].decode("ascii")
        check(0 < offset < total and offset % 8 == 0, "file start")
        check(offset not in offsets and guid not in files, "ambiguous inventory")
        offsets.add(offset)
        files[guid] = offset
    return total, taken, len(files), tuple(files.get(g) for g in WATCH.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="trusted directory with detached FVMAIN.Fv.txt")
    data = read(parser.parse_args().directory, "FVMAIN.Fv.txt")
    total, taken, count, found = inspect(data)
    print("Unbound text SHA256", sha256(data).hexdigest())
    print("Declared bytes", total, "occupied", taken, "file rows", count)
    for name, offset in zip(WATCH, found):
        print(name, "unobserved" if offset is None else f"listed at FV offset {offset:#x}")
    print("Build identity, completeness, dispatch and effects UNKNOWN. Diagnostic boot BLOCKED.")
