"""C11 helper interface checks. Compile and inspect only. No linker or target execution."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import json
import sys
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from audits.suite import read
from integration import portfolio
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

HEADER = "integration/venus_offline.h"
EXTRA = {
    "adc": ("venus_adc_pair", "8135a39d96f379f59f44479d6bf45e9baf17bd15fb3d1e7f3ed3aa317e79dfc5"),
    "capture": ("venus_capture_pair", "d212117396cd512d354b2a41ce3e32a257aff48399e6ff690d0274fab8d42210"),
    "presence": ("venus_presence", "4adeffe0e70c6b94fa5acd1caf9a30cd57f5701a47f74acd15108e15b07a2a4a"),
    "slots": ("venus_slot_map", "2d4cfe509cb50e59d70d5ecdcd0936599517b49d40cfb9c74ced5776e1f47ad9"),
    "sms": ("venus_sms_conflicts", "2ffe792ae7b7aee5938c2b5dd1c44ccb368ea1a233c1ea1dd372bf2c9c4f6ae7"),
    "tag": ("venus_tag_history", "b9c39a4654adda78379193dad6031352c16cebf2209169ad1d1c15922390b9e6"),
}
CL = ["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
      "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/Itools", "/clang:-ffreestanding", "/c"]
FORCE = ["/FI" + HEADER, "/clang:-Wmissing-prototypes"]


ADDITIONS = {
    "adc": ("P06", "adc-pair.md"),
    "capture": ("C07 V08", "capture.md"),
    "presence": ("P01 P10", "presence.md"),
    "slots": ("N07", "slots.md"),
    "sms": ("N06", "sms.md"),
    "tag": ("P01 P10", "tag.md"),
}


def index():
    j = portfolio.j
    names = dict(j.p.prior.FUNCTIONS)
    names.update({k: row[2] for k, row in j.p.PINS.items()})
    for table in (j.PINS, portfolio.PINS):
        names.update({k: row[1] for k, row in table.items()})
    names.update({k: row[0] for k, row in EXTRA.items()})
    previous = portfolio.report()
    rows = {r["helper"]: r for r in previous["helpers"]}
    features = previous["features"]
    pins = {k: v["arm64_coff"] for k, v in rows.items()}
    pins.update({k: v[1] for k, v in EXTRA.items()})
    check(len(names) == 65 and pins.keys() == names.keys(), "provider count")
    objects = {}
    for name, symbols in names.items():
        if name in j.p.prior.PINS:
            path = f"contracts/{name}/{name}.c"
        elif name in j.p.prior.suite.PINS:
            path = f"audits/{name}/{name}.c"
        elif name in j.p.prior.FUNCTIONS:
            path = f"tools/{name}.c"
        else:
            path = f"platform_checks/{name}/{j.p.module(name)}.c"
        if name in rows:
            keys, report = rows[name]["features"], rows[name]["report"]
        else:
            ids, report = ADDITIONS[name]
            keys = ids.split()
            for row in features:
                if row["ID"] in keys:
                    row["helpers"].append(name)
        check((ROOT/"docs/research"/report).is_file(), "report")
        objects[name] = dict(source=path, symbols=sorted(symbols.split()), features=keys,
                             report="docs/research/"+report, arm64_coff=pins[name],
                             source_sha256=sha256(read(ROOT/path)).hexdigest())
    for row in features:
        del row["audits"]  # This index only reports C providers.
    data = dict(base="43e46c21ea9b9531124ed22d2632c3f474a4a941", objects=objects,
                features=features, license=previous["source_license"])
    validate(data)
    return data


def validate(data):
    objects, rows = data["objects"], data["features"]
    ids = {row["ID"] for row in rows}
    check(len(ids) == len(rows) == 68 and len(objects) == 65, "inventory")
    symbols = [s for obj in objects.values() for s in obj["symbols"]]
    check(len(symbols) == len(set(symbols)) == 68, "symbol count")
    for name, obj in objects.items():
        path = Path(obj["source"])
        keys = obj["features"]
        check(path.name == portfolio.j.p.module(name) + ".c" and obj["symbols"]
              and keys and set(keys) <= ids and len(keys) == len(set(keys)), "provider " + name)
    for row in rows:
        check(row["optional"] is (row["ID"] == "P04") and
              [row[k] for k in ("Compile", "Virtual", "WindowsRuntime", "Physical")] ==
              ["NOT_BUILT", "NOT_MODELED", "NOT_RUN", "NOT_TESTED"], "driver state")
        expected = [k for k, obj in objects.items() if row["ID"] in obj["features"]]
        check(sorted(row["helpers"]) == sorted(expected), "links " + row["ID"])


def undefined(work, obj):
    return sorted(run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work).split())


def conflict(work, src, symbol):
    obj = work/"reject.obj"
    check(not obj.exists(), "stale output")
    result = run(CL + FORCE + [src, "/Foreject.obj"], work, rc=1)
    check(result.count("error:") == 1 and f"conflicting types for '{symbol}'" in result
          and not obj.exists(), "wrong rejection: " + result[:400])


def audit(work):
    data = index()
    files = {r["source"]: (r["symbols"], r["arm64_coff"]) for r in data["objects"].values()}
    symbols = sorted(s for group, _ in files.values() for s in group)
    check(len(files) == 65, "path collision")
    headers = sorted((ROOT/"tools").glob("*.h"))
    check(len(headers) == 18, "header count")
    bundle = sha256()
    for path in [ROOT/HEADER, *headers, *(ROOT/s for s in sorted(files))]:
        dest = work/path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        content = read(path)
        dest.write_bytes(content)
        bundle.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha256(content).digest())
    check(bundle.hexdigest() == "4863a0d9b36a974672288943e73a1ffd3684508a07938810f9289984e6f1fc75",
          "input drift")
    print("Source bundle", bundle.hexdigest())

    # Reproduce a width error that still names the intended dependency.
    src = "platform_checks/presence/presence.c"
    with mutant(work/src, "const uint32_t *, size_t);", "const uint32_t *, uint32_t);"):
        run(CL + [src, "/Fowrong.obj"], work)
        check(undefined(work, "wrong.obj") == ["venus_tag_history"], "control symbol")
        verify(read(work/"wrong.obj"), "88da7fe7e0eb211333539c31efbacd8343b8418a384e1b50ba3b80c34a974039")
        conflict(work, src, "venus_tag_history")
    check(read(work/src) == read(ROOT/src), "restored source")

    # A separate consumer references every entry, without calling any of them.
    probe = f'#include "{HEADER}"\n' * 2
    probe += '_Static_assert(sizeof(size_t) == 8 && sizeof(uint32_t) == 4, "width");\n'
    probe += "".join(f"__typeof__(&{s}) ref_{s} = &{s};\n" for s in symbols)
    (work/"consumer.c").write_text(probe, encoding="ascii")
    run(CL + ["consumer.c", "/Foconsumer.obj"], work)
    check(undefined(work, "consumer.obj") == symbols, "consumer references")
    verify(read(work/"consumer.obj"), "019e9400543751faa73069ac9f1c3ae6164587a682015e252a395bd6d7dbb112")

    for path, (expected, pin) in sorted(files.items()):
        run(CL + FORCE + [path, "/Fohelper.obj"], work)
        verify(read(work/"helper.obj"), pin)
        nm = run(["llvm-nm", "--extern-only", "--defined-only", "helper.obj"], work)
        check(sorted(re.findall(r"^\w+ T (\S+)$", nm, re.M)) == expected, path)
        (work/"helper.obj").unlink()
    print("65 pinned ARM64 objects, 68 consumer references")
    for symbol in symbols:
        (work/"bad.c").write_text(f"void {symbol}(void);\n", encoding="ascii")
        conflict(work, "bad.c", symbol)
    print("68 rejected prototypes and one rejected cross-unit width fault")
    print("No link, WDK, Windows execution or hardware test")
    data.update(scope="Freestanding Windows ARM64 COFF only", bundle=bundle.hexdigest(),
                consumer_sha256=sha256(read(work/"consumer.obj")).hexdigest(),
                prototypes_rejected=68, width_fault_rejected=True, link="NOT_RUN")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as folder, redirect_stdout(sys.stderr if args.json else sys.stdout):
        result = audit(Path(folder))
    if args.json:
        print(json.dumps(result, sort_keys=True, indent=2))
