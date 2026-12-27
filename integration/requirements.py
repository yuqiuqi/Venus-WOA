"""Resolve per-requirement freestanding helper inputs without linking or loading."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import signatures as api, unwind
from tools import ledger
from tools.reverse_review import ROOT, run
from tools.ufs import check, verify

SOURCE = "e0bc5cd16408cd36d342bf2126cddfb88fd2701e"
PIN = "cd99a4b41110718a4a2cc248789c37f58b733d4b92fbcd5d93f5f98adbda4868"
HEADER = "integration/requirements.h"
RUNTIME = ("__security_check_cookie", "__security_cookie")
NEEDS = {
    "capacity": ("venus_battery_sample",),
    "capture": ("venus_codec_screen",),
    "first": ("venus_active_both", "venus_button_diff"),
    "pair": ("venus_gpio_domain",),
    "presence": ("venus_tag_history",),
    "thermal": ("venus_zone_pair",),
    "haptic": RUNTIME,
    "usb_irq": RUNTIME,
}
ADDED = {
    "model": ("battery-shape", "P01", *unwind.EXTRA["model"]),
    "camp": ("camp", "C01 C02 C03 C04 C05 C06", *unwind.EXTRA["camp"]),
    "gpii": ("gpii", "A07 A08 A09 S07 S08 V04", "venus_gpi_observation",
             "fa9444315eec95541e104299c55b40f56d9b25bcb22d213c63fc94e1be18f5b5"),
}
STUDIES = {
    "reset-path": "A01 P09",
    "spmi": "A11 P06",
    "timer-contract": "A02 A05 A10",
    "hyp": "A05 E04",
    "local-idle": "P08",
    "cooling-graph": "P06 P07",
    "touch-panel": "A07 A08 V01 V03 V04",
    "display-reservation": "A03 V01",
    "gpu-models": "V06",
    "gfx-streams": "V06",
    "sensor-models": "V05 S01 S02 S03 S04 S05 S06",
    "mhi": "N01",
    "gps": "N08",
}


def resolve(items, roots):
    owners = {}
    for key, item in items.items():
        for symbol in item["symbols"]:
            check(symbol not in owners and symbol not in RUNTIME, "duplicate or reserved definition")
            owners[symbol] = key
    visiting, done, order, external = set(), set(), [], set()

    def add(name):
        if name in done:
            return
        check(name in items and name not in visiting, "missing or cyclic provider " + name)
        visiting.add(name)
        for symbol in items[name]["needs"]:
            if symbol in RUNTIME:
                external.add(symbol)
            else:
                check(symbol in owners, "missing symbol " + symbol)
                add(owners[symbol])
        visiting.remove(name)
        done.add(name)
        order.append(name)

    for name in roots:
        add(name)
    return order, sorted(external)


def match(item, defined, needed):
    check(defined == item["symbols"] and needed == item["needs"], "symbol drift")


def digest(path):
    return sha256(api.read(ROOT/path)).hexdigest()


def seal(data):
    measured = sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    check(measured == PIN, "snapshot drift " + measured)


def snapshot():
    original = api.index()
    matrix, baseline = ledger.load()
    ledger.validate(matrix, baseline)
    rows = {r["ID"]: r for r in original["features"]}
    objects = original["objects"]
    for name, (report, ids, symbol, pin) in ADDED.items():
        path = f"platform_checks/{name}/{name}.c"
        objects[name] = dict(source=path, source_sha256=digest(path), features=ids.split(),
                             report=f"docs/research/{report}.md", symbols=[symbol], arm64_coff=pin)
        for key in ids.split():
            rows[key]["helpers"].append(name)
    check(len(objects) == len(rows) == 68 and set(NEEDS) <= objects.keys(), "inventory")
    paths = {"LICENSE", "NOTICE", "THIRD_PARTY.md", HEADER, api.HEADER,
             "docs/research/unwind.md", "docs/research/windows-replay.md"}
    paths.update(p.relative_to(ROOT).as_posix() for p in (ROOT/"tools").glob("*.h"))
    for name, item in objects.items():
        src = Path(item["source"])
        entry = src.with_suffix(".py") if src.parts[0] == "tools" else src.parent/"replay.py"
        if name == "layout":
            entry = Path("tests/cross_layout.sh")
        item["test_entry"] = entry.as_posix()
        item["needs"] = list(NEEDS.get(name, ()))
        paths.update((item["report"], item["test_entry"]))
    for historical in baseline:
        key = historical["ID"]
        row = rows[key]
        check(all(row[k] == v for k, v in historical.items()), "baseline mismatch " + key)
        check(sorted(row["helpers"]) == sorted(k for k, item in objects.items()
                                               if key in item["features"]), "association " + key)
        row["order"], row["runtime_symbols"] = resolve(objects, row["helpers"])
        row["studies"] = sorted(k for k, ids in STUDIES.items() if key in ids.split())
        paths.add("docs/" + row["Report"])
        paths.update(f"docs/research/{k}.md" for k in row["studies"])
    result = dict(source_revision=SOURCE, license=original["license"], rows=rows, objects=objects,
                  files={p: digest(p) for p in sorted(paths)}, ledger_lf=ledger.LEDGER,
                  acceptance_lf=ledger.MATRIX)
    seal(result)
    return result


EXPANDED_HEADER = "integration/expanded.h"
EXPANDED_PIN = "2ef249b479ba4917dd2c93036e97ccafcd9f3d58c0fa7f66bc88748b757b99d1"
RECENT = {
    "history": ("battery-history", "P01 P06", "venus_battery_history",
                [*RUNTIME, "venus_battery_sample"],
                "476a742ace0161087fef23f3ff22974d40d751ebc840a9c054a376149df67d64"),
    "dsi": ("dsi-route", "V01 V03", "venus_dsi_ranges", [],
            "b89e41a03aa6f14569cb2143135de6aa18202b003ca05103280d7ea6a23e4307"),
    "winusb": ("winusb", "U01", "venus_winusb_profile", [],
               "e5cdd2aff08d0cad7c3f1eea7a7118b03e745e29ca868e16dec869c1c40c0ff6"),
}
RELATED = {"panel-selection": "V01 V03", "display-crosscheck": "V01 V03",
           "urs-models": "U01 U02 U03"}


def sources(root):
    found = set()
    check(root.is_dir() and not root.is_symlink(), "invalid source root")
    for child in root.iterdir():
        check(not child.is_symlink(), "symlink in source tree")
        if child.is_dir():
            found.update(child.name + "/" + path for path in sources(child))
        elif child.suffix == ".c":
            check(child.is_file(), "invalid C file")
            found.add(child.name)
    return found


def expand(data):
    objects, rows, files = data["objects"], data["rows"], data["files"]
    files[EXPANDED_HEADER] = digest(EXPANDED_HEADER)
    for name, (report, ids, symbol, needs, pin) in RECENT.items():
        folder = f"platform_checks/{name}"
        path = f"{folder}/{name}.c"
        item = dict(source=path, source_sha256=digest(path), features=ids.split(),
                    report=f"docs/research/{report}.md", symbols=[symbol], needs=list(needs),
                    arm64_coff=pin, test_entry=folder+"/replay.py")
        objects[name] = item
        for field in ("report", "test_entry"):
            files[item[field]] = digest(item[field])
        for key in item["features"]:
            rows[key]["helpers"].append(name)
    for study, ids in RELATED.items():
        path = f"docs/research/{study}.md"
        files[path] = digest(path)
        for key in ids.split():
            rows[key]["studies"].append(study)
    for row in rows.values():
        row["studies"].sort()
        row["order"], row["runtime_symbols"] = resolve(objects, row["helpers"])

    found = {folder + "/" + p for folder in ("tools", "audits", "contracts", "platform_checks")
             for p in sources(ROOT/folder)}
    registered = {item["source"] for item in objects.values()}
    check(len(registered) == len(objects) == 71 and registered <= found, "source inventory")
    data["excluded_c"] = sorted(found - registered)
    data["source_revision"] = "ce8f6c63240587c3e9e2d6cc49628dc1ad0d1d25"
    measured = sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    check(measured == EXPANDED_PIN, "expanded drift " + measured)
    return data


def select(data, key):
    if key is None:
        return resolve(data["objects"], sorted(data["objects"]))[0]
    check(key in data["rows"], "unknown requirement")
    return data["rows"][key]["order"]


def compile_set(data, order, work, header=HEADER):
    for path, pin in data["files"].items():
        if path.endswith(".h"):
            dest = work/path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(verify(api.read(ROOT/path), pin))
    for key in order:
        item = data["objects"][key]
        src = item["source"]
        dest = work/src
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(verify(api.read(ROOT/src), item["source_sha256"]))
        name = "helper.obj"
        check(not (work/name).exists(), "stale object")
        run(api.CL + ["/FI"+header, "/clang:-Wmissing-prototypes", src, "/Fo"+name], work)
        raw = verify(api.read(work/name), item["arm64_coff"])
        check(raw[:2] == b"\x64\xaa", "machine")
        nm = run(["llvm-nm", "--extern-only", "--defined-only", name], work)
        match(item, sorted(re.findall(r"^\w+ T (\S+)$", nm, re.M)), api.undefined(work, name))
        (work/name).unlink()


def report(key=None, compile_objects=False, *, expanded=False):
    data = expand(snapshot()) if expanded else snapshot()
    order = select(data, key)
    state = "NOT_RUN"
    if compile_objects:
        if order:
            with TemporaryDirectory() as tmp:
                compile_set(data, order, Path(tmp), EXPANDED_HEADER if expanded else HEADER)
            state = "VERIFIED_COFF"
        else:
            state = "NO_HELPERS"
    if key is not None:
        data["rows"] = {key: data["rows"][key]}
        data["objects"] = {name: data["objects"][name] for name in order}
        row = data["rows"][key]
        keep = {"LICENSE", "NOTICE", "THIRD_PARTY.md", "docs/"+row["Report"],
                "docs/research/unwind.md", "docs/research/windows-replay.md"}
        keep.update("docs/research/"+study+".md" for study in row["studies"])
        for obj in data["objects"].values():
            keep.update((obj["report"], obj["test_entry"]))
        data["files"] = {p: h for p, h in data["files"].items()
                         if p in keep or (order and p.endswith(".h"))}
    data.update(build_order=order, helper_check=state, link="NOT_RUN", helper_execution="NOT_RUN")
    return data


def summary(data):
    lines = [f"Helper check {data['helper_check']} | link and execution NOT_RUN",
             "Driver gates unchanged | NOT_BUILT NOT_MODELED NOT_RUN NOT_TESTED"]
    for key, row in data["rows"].items():
        scope = "optional" if row["optional"] else "required"
        order = ", ".join(row["order"]) or "NO_HELPERS"
        lines.append(f"{key} [{scope}] {row['Capability']} | {order}")
        if row["runtime_symbols"]:
            lines.append("  External runtime required | " + ", ".join(row["runtime_symbols"]))
        if len(data["rows"]) == 1:
            lines.extend(["  Baseline gap | " + row["Blocker"],
                          "  Next evidence | " + row["NextEvidence"],
                          "  Baseline | docs/" + row["Report"]])
            for name in row["order"]:
                obj = data["objects"][name]
                role = "direct" if name in row["helpers"] else "dependency"
                lines.append(f"  {role} | {obj['source']} | {obj['report']}")
            for study in row["studies"]:
                lines.append("  Study | docs/research/" + study + ".md")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--id", choices=[r["ID"] for r in ledger.load()[1]])
    parser.add_argument("--expanded", action="store_true", help="include history, DSI and WinUSB")
    parser.add_argument("--compile", action="store_true")
    parser.add_argument("--summary", action="store_true", help="print a compact text view")
    args = parser.parse_args()
    result = report(args.id, args.compile, expanded=args.expanded)
    if args.summary:
        print(summary(result))
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
