"""Windows ARM64 COFF experiment. Compare fixed LLVM listings without linking."""
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import requirements as req, signatures as api, unwind
from tools.reverse_review import ROOT, run
from tools.ufs import check, verify


def compare(code, metadata):
    """Compare two known save patterns with decoded prologue and restore markers."""
    calls = [i for i, s in enumerate(code) if s.startswith(("bl ", "blr "))]
    stores = [i for i, s in enumerate(code) if s.startswith("stp x29,")]
    loads = [i for i, s in enumerate(code) if s.startswith("ldp x29,")]
    check(calls and len(stores) == 1 and loads, "frame markers")
    pos = stores[0]
    check(pos + 1 < calls[0] and pos + 1 < loads[0], "frame order")
    if code[pos] == "stp x29, x30, [sp, #-0x10]!":
        offset = 0
        setup = "mov x29, sp"
        restore = "ldp x29, x30, [sp], #0x10"
        decoded = ["mov fp, sp", "stp x29, x30, [sp, #-16]!"]
        load = "ldp x29, x30, [sp], #16"
    else:
        match = re.fullmatch(r"stp x29, x30, \[sp, #0x([0-9a-f]+)\]", code[pos])
        check(match, "save")
        offset = int(match[1], 16)
        check(offset in range(8, 505, 8), "offset")
        setup = f"add x29, sp, #{offset:#x}"
        restore = f"ldp x29, x30, [sp, #{offset:#x}]"
        decoded = [f"add fp, sp, #{offset}", f"stp x29, x30, [sp, #{offset}]"]
        load = f"ldp x29, x30, [sp, #{offset}]"
    check(code[pos+1] == setup, "frame pointer")
    check(all(code[i] == restore for i in loads), "restore")
    groups = re.findall(r"Prologue \[(.*?)^\s*\]", metadata, re.M | re.S)
    check(len(groups) == 1, "prologue")
    ops = re.findall(r"; ([^\n]+)", groups[0])
    check(ops[:2] == decoded, "decoded setup")
    restores = re.findall(r"; (ldp x29,[^\n]+)", metadata)
    check(restores and all(s == load for s in restores), "decoded restore")
    return offset, len(loads)


def inspect(text, info, framed):
    spans = unwind.compare(text, info, True)
    records = dict(zip((s[0] for s in spans), info.split("RuntimeFunction {")[1:], strict=True))
    result = {}
    chunks = re.split(r"(?m)^[0-9a-f]{16} <(\w+)>:\n", text)
    for name, body in zip(chunks[1::2], chunks[2::2], strict=True):
        code = [" ".join(s.split(":", 1)[1].split("//")[0].split())
                for s in body.splitlines() if s.strip()]
        calls = sum(s.startswith(("bl ", "blr ")) for s in code)
        if calls:
            check(name in records, "missing caller record")
            if framed:
                offset, restores = compare(code, records[name])
            else:
                check(not any(re.search(r"\b[wx]29\b", s) for s in code), "baseline x29")
                offset, restores = None, 0
            result[name] = dict(calls=calls, offset=offset, restores=restores)
    return result, spans


def build(work, item, framed):
    name = "helper.obj"
    dest = work/name
    check(not dest.exists(), "stale object")
    flags = [unwind.FLAG] + (["/Oy-"] if framed else [])
    run(api.CL + flags + [item["source"], "/Fo"+name], work)
    raw = api.read(dest)
    check(raw[:2] == b"\x64\xaa", "machine")
    nm = run(["llvm-nm", "--extern-only", "--defined-only", name], work)
    req.match(item, sorted(re.findall(r"^\w+ T (\S+)$", nm, re.M)), api.undefined(work, name))
    text = run(["llvm-objdump", "-d", "--no-show-raw-insn", name], work)
    info = run(["llvm-readobj", "--unwind", name], work)
    callers, spans = inspect(text, info, framed)
    dest.unlink()
    return dict(coff=sha256(raw).hexdigest(), callers=callers, spans=spans)


def report(work):
    for tool in ("clang", "llvm-readobj", "llvm-objdump", "llvm-nm"):
        check("19.1.7" in run([tool, "--version"], work), tool)
    data = req.snapshot()
    items = data["objects"]
    items["history"] = dict(source="platform_checks/history/history.c",
        source_sha256="aec09c89a557db40cc6fc4b0dc8344a6ffe88cdd21dbbf01152c0d916b388d8f",
        symbols=["venus_battery_history"],
        needs=["__security_check_cookie", "__security_cookie", "venus_battery_sample"])
    for path, pin in data["files"].items():
        if path.endswith(".h"):
            dest = work/path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(verify(api.read(ROOT/path), pin))
    rows = {}
    for key, item in sorted(items.items()):
        src = item["source"]
        dest = work/src
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(verify(api.read(ROOT/src), item["source_sha256"]))
        old = build(work, item, False)
        new = build(work, item, True)
        check(old["callers"].keys() == new["callers"].keys(), "caller drift")
        rows[key] = dict(source=src, needs=item["needs"], unwind_only=old, frame=new)
    output = json.dumps(dict(objects=rows, link="NOT_RUN", windows="NOT_RUN",
                             physical="NOT_TESTED"), indent=2, sort_keys=True)
    digest = sha256((output+"\n").encode()).hexdigest()
    check(digest == "11da7130be654b7d7a70c3f4c4a154ac18482f30e00062437637565cf035ea58", "report drift " + digest)
    return output


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(report(Path(tmp)))
