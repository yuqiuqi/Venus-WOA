"""Link all 91 detached providers and each ledger closure in a temporary directory."""
from collections import Counter
from contextlib import redirect_stdout
import sys
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import registers as g
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

RUNTIME = g.req.RUNTIME
BASE = "f61e9565a7884444c54631f8a38557e6847c5a0d"
BUNDLE = "d0d3ea3b5db0b85a9238ce32fb2a27b38cd323da67a9e5877687432bc7209907"
EXTRA = {
    "coverage": ("validation/coverage/coverage", "A01 A11 P06", "venus_coverage", []),
    "dfps": ("validation/dfps/dfps", "V03", "venus_dfps_diff", []),
    "display_extent": ("validation/display/extent", "V01 V03", "venus_display_extent",
                       [*RUNTIME, "venus_coverage"]),
    "gicc_extent": ("validation/gicc/extent", "A02 A05 A10", "venus_gicc_trbe", []),
    "ports": ("validation/ports/ports", "U03 U04", "venus_port_diff", []),
    "routes": ("validation/routes/audit", "A04 A09", "venus_route_hits", ["venus_mask_match"]),
    "status": ("validation/status/events", "U03 U04", "venus_status_events", []),
    "ucopy": ("validation/ucopy/diff", "U03 U04", "venus_ucsi_diff", []),
    "life": ("validation/vhf/life", "V04", "venus_life", []),
    "pclk": ("integration/pclk", "V03 V07", "venus_pclk", [*RUNTIME, "venus_panel_us"]),
}
HEADER = ["Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)", "AddressOfEntryPoint: 0x0",
          "ImportTableRVA: 0x0", "ImportTableSize: 0x0",
          "DelayImportDescriptorRVA: 0x0", "DelayImportDescriptorSize: 0x0"]
LLD = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
       "/timestamp:0", "/errorlimit:0", "/wx", "/noimplib", "/out:row.dll"]


def names(keys):
    seen = set()
    for key in keys:
        check(re.fullmatch(r"[A-Za-z0-9_]+", key) and key.lower() not in seen, "object collision")
        seen.add(key.lower())


def closure(items, roots):
    order, symbols = g.req.resolve(items, roots)
    runtime = [k for k in order if set(items[k]["needs"]).intersection(RUNTIME)]
    check(symbols == (list(RUNTIME) if runtime else []), "runtime set")
    return order, runtime


def failure(text):
    found = []
    for block in text.strip().split("\n\n"):
        lines = block.splitlines()
        check(len(lines) >= 2, "missing diagnostic")
        match = re.fullmatch(r"lld-link: error: undefined symbol: (\w+)", lines[0])
        check(match, "unexpected linker error")
        found.append(match[1])
        for line in lines[1:]:
            check(re.fullmatch(r">>> referenced (by \w+\.obj:\(\w+\)|\d+ more times?)", line),
                  "unexpected reference "+line)
    check(sorted(found) == list(RUNTIME), "unexpected unresolved symbols")
    return sorted(found)


def exports(info, expected):
    lines = [x.strip() for x in info.splitlines()]
    check(all(lines.count(x) == 1 for x in HEADER), "unexpected PE header")
    check("Import {" not in lines and "DelayImport {" not in lines, "imports")
    actual = [x[6:] for x in lines if x.startswith("Name: ")]
    check(lines.count("Export {") == len(expected) and sorted(actual) == sorted(expected), "exports")


def stage(work):
    items, paths, rows = g.inputs()
    names([*items, *EXTRA, "pump"])
    for key, (stem, ids, symbol, needs) in EXTRA.items():
        items[key] = dict(source=stem+".c", symbols=[symbol], needs=needs)
        for feature in ids.split():
            rows[feature]["helpers"].append(key)
    for stem in [v[0] for v in EXTRA.values()] + ["validation/vhf/pump"]:
        for suffix in (".h", ".c"):
            paths[stem+suffix] = g.req.digest(stem+suffix)
    for name in ("validation/links/probe.c", "tests/linux_start.S"):
        paths[name] = g.req.digest(name)
    verify(g.library.encode(paths), BUNDLE)
    for path, pin in paths.items():
        dest = work/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(verify(g.api.read(ROOT/path), pin))
    check(len({item["source"] for item in items.values()}) == len(items) == 91, "sources")
    for key, item in items.items():
        item.pop("arm64_coff", None)
        item["features"] = sorted(k for k, r in rows.items() if key in r["helpers"])
        check(item["features"], "unmapped helper")
    return items, rows


def compile_objects(work, items):
    flags = [g.unwind.FLAG, "/Oy-", "/clang:-Wmissing-prototypes", "/FI"+g.req.EXPANDED_HEADER]
    flags.extend("/FIintegration/"+n+".h" for n in [*g.library.ADDED, *g.EXTRA])
    flags.extend("/FI"+v[0]+".h" for v in EXTRA.values())
    cc = g.api.CL + flags + g.MODES["general"]
    for key, item in sorted(items.items()):
        obj = key+".obj"
        run(cc + [item["source"], "/Fo"+obj], work)
        raw = g.api.read(work/obj)
        check(raw[:2] == b"\x64\xaa", "machine")
        listing = run(["llvm-nm", "--extern-only", "--defined-only", obj], work)
        defined = sorted(re.findall(r"^\w+ T (\S+)$", listing, re.M))
        needs = g.api.undefined(work, obj)
        check(defined == item["symbols"] and needs == item["needs"],
              f"{key} symbol drift {defined} {needs}")
        item["coff"] = sha256(raw).hexdigest()
        item["source_sha256"] = sha256(g.api.read(work/item["source"])).hexdigest()
    msg = run(cc + ["validation/vhf/pump.c", "/Fopump.obj"], work, rc=1)
    check([x for x in msg.splitlines() if "error:" in x] ==
          ["validation/vhf/pump.h(9,10): fatal error: 'ntddk.h' file not found"] and
          not (work/"pump.obj").exists(), "unexpected kit probe")
    return sha256(msg.encode()).hexdigest()


def link(work, items, roots):
    order, runtime = closure(items, roots)
    result = dict(order=order, runtime_objects=runtime)
    if not order:
        return dict(result, status="NO_HELPER")
    symbols = sorted(s for k in order for s in items[k]["symbols"])
    args = LLD + ["/export:"+s for s in symbols] + [k+".obj" for k in order]
    image = work/"row.dll"
    check(not image.exists(), "stale image")
    msg = run(args, work, rc=1 if runtime else 0)
    if runtime:
        check(not image.exists(), "unexpected output")
        return dict(result, status="RUNTIME_BLOCKED", undefined=failure(msg),
                    diagnostic=sha256(msg.encode()).hexdigest())
    check(not msg, "unexpected diagnostic")
    info = run(["llvm-readobj", "--file-headers", "--coff-exports", "--coff-imports",
                image.name], work)
    exports(info, symbols)
    digest = sha256(g.api.read(image)).hexdigest()
    image.unlink()
    return dict(result, status="NO_ENTRY_PE", pe=digest, exports=symbols)


def linux(work, items, expected=0):
    src = [item["source"] for item in items.values()]
    probe = "validation/links/probe.c"
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Itools"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding", "-static",
             "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start", "tests/linux_start.S"]
    for cc, out, machine in ((host, "host", 62), (guest, "guest", 183)):
        run(cc+flags+src+[probe, "-o", out], work)
        architecture(g.api.read(work/out), machine)
        run(["qemu-aarch64", out] if out == "guest" else ["./host"], work, rc=expected)
    return sha256(g.api.read(work/"guest")).hexdigest()


def build(work):
    for tool in ("clang", "lld-link", "llvm-nm", "llvm-readobj"):
        check("19.1.7" in run([tool, "--version"], work), tool)
    items, rows = stage(work)
    elf = linux(work, items)
    for path, old, new, code in [
        ("dfps/dfps.c", "exact || !flag", "exact && !flag", 1),
        ("routes/audit.c", "s->id, s->mask", "s->id, 0", 3),
        ("ports/ports.c", "selected ? prior[2] : event[1]", "event[1]", 4),
    ]:
        with redirect_stdout(sys.stderr), mutant(work/"validation"/path, old, new):
            linux(work, items, code)
    check(linux(work, items) == elf, "Linux restoration")
    pump = compile_objects(work, items)
    missing = run(LLD + ["/export:venus_display_extent", "display_extent.obj"], work, rc=1)
    check("lld-link: error: undefined symbol: venus_coverage\n" in missing, "missing provider control")
    try:
        failure(missing)
    except ValueError as exc:
        check(str(exc) == "unexpected unresolved symbols", "wrong rejection")
    else:
        raise ValueError("accepted missing coverage")
    full = link(work, items, sorted(items))
    check(full["status"] == "RUNTIME_BLOCKED", "combined link")
    for row in rows.values():
        row["diagnostic_link"] = link(work, items, row["helpers"])
        row["order"] = row["diagnostic_link"]["order"]
        row["runtime_symbols"] = row["diagnostic_link"].get("undefined", [])
        check(row["Compile"] == "NOT_BUILT" and row["Virtual"] == "NOT_MODELED" and
              row["WindowsRuntime"] == "NOT_RUN" and row["Physical"] == "NOT_TESTED", "gate drift")
    states = Counter(row["diagnostic_link"]["status"] for row in rows.values())
    return dict(guest=elf, base=BASE, inputs=BUNDLE, full=full, objects=items, rows=rows, counts=states,
                pump=dict(row="V04", status="MISSING_NTDDK", diagnostic=pump))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        data = g.library.encode(build(Path(tmp)))
    verify(data+b"\n", "9276ecc93236cbbfc34ec0826cc1984eca448bac287c60081a4534228207e08c")
    print(data.decode("ascii"))
