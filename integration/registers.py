"""Pinned ARM64 COFF compiler comparison. No link or target execution."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import frames, library, requirements as req, signatures as api, unwind
from tools.reverse_review import ROOT, run
from tools.ufs import check, verify

BASE = "b962365b5672663539f6895c29e73642cd0aa3d3"
EXTRA = {
    "location": ("S01 S02 V05", ["venus_location"], []),
    "queue": ("V04", ["venus_enqueue", "venus_next"],
              [*req.RUNTIME, "venus_contact_frame", "venus_fifo", "venus_gap", "venus_stage"]),
    "ratio": ("P01", ["venus_ratio"], ["venus_battery_shape"]),
    "sbc": ("R04", ["venus_sbc"], []),
    "wake": ("A06 P08", ["venus_wake_line"], ["venus_pdc_spi"]),
}
MODES = {"base": [], "kernel": ["/kernel"],
         "general": ["/kernel", "/clang:-mgeneral-regs-only"]}


def inspect(text, restricted):
    """Count instructions naming selected registers in this LLVM syntax only."""
    unwind.stack(text)
    uses = Counter()
    count = 0
    for line in text.splitlines():
        label = re.fullmatch(r"[0-9a-f]{16} <(\w+)>:", line.strip())
        if label:
            name = label[1]
            continue
        match = re.match(r"\s*[0-9a-f]+:\s*(.*)", line)
        if not match:
            continue
        count += 1
        check('<unknown>' not in line, "unknown instruction")
        instruction = match[1].split("//")[0].split("<")[0]
        check(not re.search(r"\b[wx]18\b", instruction), "platform register")
        operands = instruction.split(None, 1)
        if len(operands) == 2 and re.search(r"\b[bhsdqv][0-9]+\b", operands[1]):
            uses[name] += 1
    check(not restricted or not uses, "unexpected vector operand")
    return count, dict(uses)


def marker(before, after):
    """Exact paired byte comparison, limited to trusted compiler outputs."""
    tag = b"@feat.00"
    check(before.count(tag) == after.count(tag) == 1, "marker count")
    left, right = before.split(tag)
    head, tail = after.split(tag)
    check(left == head and right.startswith(bytes(4)+b"\xff\xff\0\0\3\0")
          and tail == bytes(3)+b"\x40"+right[4:], "unexpected COFF delta")


def changes(before, after):
    check(before.keys() == after.keys(), "inventory")
    return sorted(k for k in before if before[k]["coff"] != after[k]["coff"])


def inputs():
    snapshot = library.inputs()
    items, rows = snapshot["objects"], snapshot["rows"]
    paths = {p: pin for p, pin in snapshot["files"].items() if p.endswith(".h")}
    for name, (keys, symbols, needs) in EXTRA.items():
        stem = "integration/" + name
        paths[stem+".h"] = req.digest(stem+".h")
        items[name] = dict(source=stem+".c", source_sha256=req.digest(stem+".c"),
                           symbols=symbols, needs=needs)
        for key in keys.split():
            rows[key]["helpers"].append(name)
    for item in items.values():
        paths[item["source"]] = item["source_sha256"]
    for row in rows.values():
        row["order"], row["runtime_symbols"] = req.resolve(items, row["helpers"])
    req.resolve(items, sorted(items))
    check(len(items) == 81 and len(rows) == 68, "scope")
    verify(library.encode(paths), "5052d278a58550a7d416ff077d88bb00c96120687447da4d6fc70410c5c2c5e4")
    return items, paths, rows


def compile_one(work, mode, key, item):
    target = "helper.obj"
    flags = [unwind.FLAG, "/Oy-", "/clang:-Wmissing-prototypes", "/FI"+req.EXPANDED_HEADER]
    flags.extend("/FIintegration/"+stem+".h" for stem in [*library.ADDED, *EXTRA])
    run(api.CL + flags + MODES[mode] + [item["source"], "/Fo"+target], work)
    raw = api.read(work/target)
    check(raw[:2] == b"\x64\xaa", "ARM64 COFF")
    value = "00000000" if mode == "base" else "40000000"
    symbols = run(["llvm-nm", target], work).splitlines()
    check([s for s in symbols if "@feat.00" in s] == [value+" a @feat.00"], key+" marker")
    if mode == "base":
        (work/(key+".baseline")).write_bytes(raw)
    if mode == "kernel":
        marker(api.read(work/(key+".baseline")), raw)
    listing = run(["llvm-nm", "--extern-only", "--defined-only", target], work)
    if mode == "general" and key in ("camp", "camera"):
        check(listing.splitlines() and all(re.fullmatch(r"[0-9a-f]{8} T \w+", line)
              for line in listing.splitlines()) and
              sorted(line[11:] for line in listing.splitlines()) == sorted(item["symbols"]),
              key+" definitions")
    else:
        library.definitions(key+".obj", item["symbols"], listing)
    needs = api.undefined(work, target)
    check(needs == item["needs"], key+" dependencies "+str(needs))
    code = run(["llvm-objdump", "-d", "--no-show-raw-insn", target], work)
    count, uses = inspect(code, mode == "general")
    info = run(["llvm-readobj", "--unwind", target], work)
    callers, spans = frames.inspect(code, info, True)
    (work/target).unlink()
    return dict(coff=sha256(raw).hexdigest(), instructions=count, uses=uses,
                definitions=listing.splitlines(), needs=needs, callers=callers, spans=spans)


def build(work):
    items, paths, rows = inputs()
    for tool in ("clang", "llvm-nm", "llvm-readobj", "llvm-objdump"):
        check("19.1.7" in run([tool, "--version"], work), tool)
    for path, pin in paths.items():
        dest = work/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(verify(api.read(ROOT/path), pin))
    modes = {}
    for mode, flags in MODES.items():
        probe = ("#ifdef _KERNEL_MODE\n#error unexpected\n#endif\n" if mode == "base"
                 else "#if _KERNEL_MODE != 1\n#error missing\n#endif\n")
        (work/"probe.c").write_text(probe)
        run(api.CL + flags + ["/clang:-fsyntax-only", "probe.c"], work)
        modes[mode] = {k: compile_one(work, mode, k, v) for k, v in sorted(items.items())}
    changed = changes(modes["kernel"], modes["general"])
    check(changed == sorted(k for k, v in modes["kernel"].items() if v["uses"]),
          "general register delta")
    return dict(revision=BASE, paths=paths, modes=modes, rows=rows,
                kernel_changes=changes(modes["base"], modes["kernel"]),
                general_changes=changed)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        result = library.encode(build(Path(tmp))) + b"\n"
        verify(result, "a42b9bb84cfdd5fd49ea07ff9151eaaccfe32471681e05e0f19b382d209ec93e")
        print(result.decode(), end="")
