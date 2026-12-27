"""Compile synthetic ABI observations only. Never load objects or search for a kit."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from struct import calcsize, pack
from tempfile import TemporaryDirectory

from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from tools.boot import read

PINS = {
    "emit.inc": "07bb9a1b30eb1805cf2d839b892b8b977a15282e621f61ffa732fdd42d311c8f",
    "facts.inc": "fbb5d7c14696de8994fa8257607e79381998762fc7308770badebd91a12842ad",
    "installed.c": "05aad520e9d2f64ed0d730ec29d8a606d186a521d091aefcaa97bad8ce665870",
    "synthetic.c": "121c282836836be028811a80c749608e91b1c681af8d79a1050faec47b529fda",
}
LAYOUTS = {
    "mask": "3e11d38029fa5ae271ed190e9478d4208e366e6a955b4eaa38895c5813294445",
    "wait": "d65af7948425f33da15bc71398a927e7d800b61e2c6c7f9fd70675b74004a197",
    "satellite": "f84e9bf21815f073ecb4b4f214eaa25706ceda64b1b7f61a6aae0df2873ce21a",
}
COFF = "86dae2bc7af50546878049853fce4cf0404d962be09b9993fae049ac97d1afb0"


def expected():
    word = calcsize("<I")
    header = [0, word, 2*word]
    array = calcsize("<III4x")
    stride = calcsize("<Iiddd")
    return pack("<23I", 8, calcsize("<IIIHHI"), int.from_bytes(b"AeoB", "little"),
                2, *header, calcsize("<III"), calcsize("<IIIH"), calcsize("<IIIHH"),
                calcsize("<III"), *header, array + 64*stride, *header, array, 64,
                stride, word, calcsize("<i"))


def compile_sample(work, diagnostic=None, target="aarch64"):
    obj = work / "synthetic.obj"
    obj.unlink(missing_ok=True)
    result = run(["clang", "--driver-mode=cl", f"--target={target}-pc-windows-msvc",
                  "/Brepro", "/std:c11", "/W4", "/WX", "/c", "/clang:-ffreestanding",
                  "synthetic.c", "/Fosynthetic.obj"], work, rc=int(diagnostic is not None))
    if diagnostic is not None:
        errors = [s for s in result.splitlines() if "error:" in s]
        check(len(errors) == 1 and errors[0].endswith("venus:" + diagnostic)
              and not obj.exists(), "unexpected rejection " + result)
        return
    data = obj.read_bytes()
    check(data[:2] == b"\x64\xaa", "ARM64 COFF required")
    verify(data, COFF)
    check(not run(["llvm-nm", "--undefined-only", obj.name], work).strip(), "imports")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   obj.name], work).split()
    check("venus_synthetic_layout" in symbols and "venus_installed_layout" not in symbols,
          "profile identity")
    raw = work / "profile.bin"
    raw.unlink(missing_ok=True)
    run(["llvm-objcopy", "--dump-section=.vabi=profile.bin", obj.name, "copy.obj"], work)
    check(raw.read_bytes() == expected(), "layout record")
    return data


def replay(root):
    base = Path("validation/abi")
    work = root / base
    work.mkdir(parents=True)
    for name, pin in PINS.items():
        (work / name).write_bytes(verify(read(ROOT / base, name), pin))
    for component, pin in LAYOUTS.items():
        folder = Path("platform_checks") / component
        (root / folder).mkdir(parents=True)
        (root / folder / "layout.c").write_bytes(verify(read(ROOT / folder, "layout.c"), pin))

    before = compile_sample(work)
    for target in ("x86_64", "arm64ec"):
        compile_sample(work, "plain_windows_arm64_required", target)
    facts = work / "facts.inc"
    labels = set()
    for line in facts.read_text().splitlines():
        if line.startswith("FACT("):
            label = line[5:].split(",")[0]
            prefix, value = line.rsplit(", ", 1)
            check(label not in labels and re.fullmatch("[a-z_]+", label), "label")
            labels.add(label)
            with mutant(facts, line, prefix + ", " + str(int(value[:-1], 0) ^ 1) + ")"):
                compile_sample(work, label)
    for label, original, altered in [
        ("acpi_length", "offsetof(struct sample, size)", "offsetof(struct sample, count)"),
        ("wait_lower", "offsetof(struct wait_fields, lower)", "offsetof(struct wait_fields, upper)"),
        ("satellite_used", "offsetof(struct item, used)", "offsetof(struct item, code)"),
    ]:
        with mutant(facts, original, altered):
            compile_sample(work, label)
    check(len(labels) == 23 and compile_sample(work) == before, "coverage or restoration")
    print("Synthetic ARM64 COFF", sha256(before).hexdigest())
    print("Synthetic record", sha256(expected()).hexdigest())
    print("Installed headers NOT_RUN, WDK link NOT_RUN, Windows execution NOT_RUN")


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__, allow_abbrev=False).parse_args()
    with TemporaryDirectory() as tmp:
        replay(Path(tmp).resolve())
