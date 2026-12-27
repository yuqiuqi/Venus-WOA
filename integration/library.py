"""Private deterministic archive of reviewed Windows-target ARM64 helper objects."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from integration import frames, requirements as req, signatures as api, unwind
from tools.reverse_review import ENV, ROOT, run
from tools.ufs import check, verify

BASE = "d3dcb3e559cefbac7a3da6d9426f923ea071afb5"
ADDED = {
    "contact_frame": ("V04", "contact-frames", "contacts", ["venus_contact_frame"],
                      [*req.RUNTIME, "venus_finger"]),
    "touch_packet": ("V04", "touch-packets", "packets", ["venus_touch_max", "venus_touch_packet"],
                     [*req.RUNTIME, "venus_contact_frame"]),
    "delivery": ("V04", "touch-delivery", "delivery",
                 ["venus_gap", "venus_ready", "venus_return", "venus_stage"],
                 [*req.RUNTIME, "venus_touch_packet"]),
    "fifo": ("V04", "touch-fifo", "fifo", ["venus_fifo"], []),
    "drain": ("P01", "drain", "drain", ["venus_drain"], ["venus_battery_shape"]),
}
READONLY = {
    "camera.obj": ["__xmm@00000010000000080000000400000002",
                   "__xmm@00000100000000800000004000000020"],
    "camp.obj": ["__xmm@000001ed000001eb0000012f000001ec",
                 "__xmm@00000800000004000000020000000100"],
    "nfc.obj": ["??_C@_09IPGCOEDL@?2_SB?4GIO0?$AA@", "??_C@_09MJFJHFGM@?2_SB?4IC18?$AA@"],
}
LIB = "venus.lib"


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def inputs():
    data = req.expand(req.snapshot())
    objects, rows, files = data["objects"], data["rows"], data["files"]
    for name, (key, report, test, symbols, needs) in ADDED.items():
        src = f"integration/{name}.c"
        item = dict(source=src, source_sha256=req.digest(src), features=[key],
                    report=f"docs/research/{report}.md", test_entry=f"integration/{test}.py",
                    symbols=symbols, needs=needs)
        objects[name] = item
        for path in (src[:-1]+"h", item["report"], item["test_entry"]):
            files[path] = req.digest(path)
        rows[key]["helpers"].append(name)
    for row in rows.values():
        row["order"], row["runtime_symbols"] = req.resolve(objects, row["helpers"])
    req.resolve(objects, sorted(objects))
    data["source_revision"] = BASE
    verify(encode(data), "f98d22aef7d2773041cec15e5313aeed6b6554033ddc4a891c7f6689279048c4")
    return data


def members(expected, names, raw):
    check(names == list(expected), "archive members")
    check(raw == list(expected.values()), "member bytes")


def index(owners, listing):
    header, sep, _ = listing.partition("\n\n")
    expected = [f"{symbol} in {owners[symbol]}" for symbol in sorted(owners)]
    check(sep and header.splitlines() == ["Archive map", *expected], "archive map")


def definitions(target, symbols, listing):
    lines = listing.splitlines()
    expected = ["T "+s for s in symbols] + ["R "+s for s in READONLY.get(target, [])]
    check(all(re.fullmatch(r"[0-9a-fA-F]{8} [TR] \S+", line) for line in lines)
          and sorted(line[9:] for line in lines) == sorted(expected), target+" definitions")


def compile_one(work, item, target):
    name = "helper.obj"
    flags = [unwind.FLAG, "/Oy-", "/clang:-Wmissing-prototypes", "/FI"+req.EXPANDED_HEADER]
    flags.extend("/FIintegration/"+key+".h" for key in ADDED)
    run(api.CL + flags + [item["source"], "/Fo"+name], work)
    raw = api.read(work/name)
    check(raw[:2] == b"\x64\xaa", "machine")
    names = ["llvm-nm", "--extern-only", "--defined-only", name]
    definitions(target, item["symbols"], run(names, work))
    check(api.undefined(work, name) == item["needs"], target+" dependencies")
    code = run(["llvm-objdump", "-d", "--no-show-raw-insn", name], work)
    metadata = run(["llvm-readobj", "--unwind", name], work)
    callers, spans = frames.inspect(code, metadata, True)
    (work/name).rename(work/target)
    return raw, dict(coff=sha256(raw).hexdigest(), callers=callers, spans=spans,
                     source=item["source"], source_sha256=item["source_sha256"],
                     symbols=item["symbols"], needs=item["needs"])


def build(work):
    check(not any(work.iterdir()), "nonempty build directory")
    data = inputs()
    for tool in ("clang", "llvm-ar", "llvm-nm", "llvm-readobj", "llvm-objdump"):
        check("19.1.7" in run([tool, "--version"], work), tool)
    paths = {p: pin for p, pin in data["files"].items() if p.endswith(".h")}
    for item in data["objects"].values():
        paths[item["source"]] = item["source_sha256"]
    for path, pin in paths.items():
        dest = work/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(verify(api.read(ROOT/path), pin))

    objects, expected, owners = {}, {}, {}
    for key, item in sorted(data["objects"].items()):
        name = key + ".obj"
        expected[name], objects[key] = compile_one(work, item, name)
        for symbol in item["symbols"] + READONLY.get(name, []):
            check(symbol not in owners, "duplicate symbol")
            owners[symbol] = name
    run(["llvm-lib", "/WX", "/machine:arm64", "/out:"+LIB, *reversed(expected)], work)
    archive = verify(api.read(work/LIB),
                     "54191eb6da047382353811f8ad059b8a285332f8235d97ad74e7b58275dac229")
    names = run(["llvm-ar", "t", LIB], work).splitlines()
    raw = [subprocess.run(["llvm-ar", "p", LIB, member], cwd=work, env=ENV,
                          timeout=60, check=True, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE).stdout for member in expected]
    members(expected, names, raw)
    index(owners, run(["llvm-nm", "--print-armap", "--extern-only", "--defined-only", LIB], work))
    result = dict(source_revision=BASE, archive=sha256(archive).hexdigest(), size=len(archive),
                  objects=objects, rows=data["rows"], definitions=len(owners), readonly=READONLY)
    verify(encode(result)+b"\n", "026636dc71cb1a806778f043b86dc6b74c4b810de1794441315041b2d064aaa1")
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        result = build(Path(tmp))
        print(encode(result).decode())
