"""Compare stack references and decoded ARM64 unwind spans in project COFF files."""
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import signatures as api
from tools.reverse_review import ROOT, run
from tools.ufs import check, verify

BASE = "5d39d142e76f0c1a15f1406a5820c858177deb47"
EXTRA = {
    "camp": ("venus_camp_compare", "4986b8c6ef45ed47f26447aadd03f08b12e2f2bac6c4284ef4e12af43220ed39"),
    "model": ("venus_battery_shape", "120378d42d629938278f74699d071f04d6f5a0f6536a1313a16e2d32b0ca421f"),
}
FLAG = "/clang:-funwind-tables"


def stack(text):
    """Single contiguous .text section in the pinned LLVM listing format."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    check(len(lines) > 2 and lines[0].split() == ["helper.obj:", "file", "format", "coff-arm64"]
          and lines[1] == "Disassembly of section .text:", "listing header")
    offset = 0
    spans = []
    seen = set()
    name = None
    for line in lines[2:] + [None]:
        label = re.fullmatch(r"([0-9a-f]{16}) <(\w+)>:", line or "")
        if label or line is None:
            if name is not None:
                check(offset > start, "empty function")
                if uses_sp:
                    spans.append((name, start, offset - start))
            if line is None:
                break
            name = label[2]
            start = int(label[1], 16)
            check(start == offset and name not in seen, "label")
            seen.add(name)
            uses_sp = False
            continue
        insn = re.fullmatch(r"([0-9a-f]+):\s+([a-z].*)", line)
        check(insn and name is not None, "instruction")
        address = int(insn[1], 16)
        check(address == offset, "instruction address")
        uses_sp |= bool(re.search(r"\bw?sp\b", insn[2].split("//")[0]))
        offset += 4
    return spans


def records(text):
    """Project name, start and decoded byte length only. LLVM owns opcode parsing."""
    header, sep, body = text.strip().partition("UnwindInformation [")
    check(sep and header.split() == "File: helper.obj Format: COFF-ARM64 Arch: aarch64 AddressSize: 64bit".split()
          and body.endswith("]"), "unwind header")
    prefix, *groups = body[:-1].split("RuntimeFunction {")
    check(not prefix.strip(), "unwind prefix")
    result = []
    for group in groups:
        names = re.findall(r"^\s*Function: (\w+) \(0x([0-9a-fA-F]+)\)$", group, re.M)
        lengths = re.findall(r"^\s*FunctionLength: (\d+)$", group, re.M)
        check(group.rstrip().endswith("}") and len(names) == 1 and len(lengths) == 1,
              "unwind record")
        result.append((names[0][0], int(names[0][1], 16), int(lengths[0])))
    return result


def compare(text, info, enabled):
    found = stack(text)
    actual = records(info)
    required = found if enabled else []
    check(actual == required, f"unwind mismatch {actual} vs {required}")
    return found


def inventory(work):
    objects = api.index()["objects"]
    for name, (symbol, pin) in EXTRA.items():
        objects[name] = dict(source=f"platform_checks/{name}/{name}.c", arm64_coff=pin,
                             symbols=[symbol])
    paths = [r["source"] for r in objects.values()]
    check(len(set(paths)) == len(paths) == 67, "source inventory")
    bundle = sha256()
    for name in sorted(paths + [p.relative_to(ROOT).as_posix() for p in (ROOT/"tools").glob("*.h")]):
        data = api.read(ROOT/name)
        target = work/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        bundle.update(name.encode()+b"\0"+sha256(data).digest())
    digest = bundle.hexdigest()
    check(digest == "d2d51db027e220d74464700b4e1ae00850c8a47f394a15daa1684c464f98bf90", "bundle drift " + digest)
    return objects, digest


def build(work, item, enabled):
    name = "helper.obj"
    dest = work/name
    check(not dest.exists(), "stale object")
    run(api.CL + ([FLAG] if enabled else []) + [item["source"], "/Fo"+name], work)
    data = api.read(dest)
    if not enabled:
        verify(data, item["arm64_coff"])
    listing = run(["llvm-objdump", "-d", "--no-show-raw-insn", name], work)
    info = run(["llvm-readobj", "--unwind", name], work)
    spans = compare(listing, info, enabled)
    nm = run(["llvm-nm", "--extern-only", "--defined-only", name], work)
    check(sorted(re.findall(r"^\w+ T (\S+)$", nm, re.M)) == item["symbols"], "functions")
    imports = api.undefined(work, name)
    dest.unlink()
    return dict(sha256=sha256(data).hexdigest(), stack_spans=spans,
                listing_sha256=sha256(listing.encode()).hexdigest(), undefined=imports)


def report(work):
    for tool in ("clang", "llvm-readobj", "llvm-objdump", "llvm-nm"):
        check("19.1.7" in run([tool, "--version"], work), tool)
    entries, bundle = inventory(work)
    rows = {}
    for name, item in sorted(entries.items()):
        old = build(work, item, False)
        new = build(work, item, True)
        check(old["undefined"] == new["undefined"], "dependency change " + name)
        check([s[0] for s in old["stack_spans"]] == [s[0] for s in new["stack_spans"]],
              "stack reference change " + name)
        rows[name] = dict(source=item["source"], baseline=old, variant=new)
    result = dict(base=BASE, source_bundle=bundle, added_flag=FLAG, objects=rows,
                  scope="COFF spans only", link="NOT_RUN", windows="NOT_RUN", physical="NOT_TESTED")
    output = json.dumps(result, sort_keys=True, indent=2)
    digest = sha256((output+"\n").encode()).hexdigest()
    check(digest == "13133a109f9312f714b7bbaf718b8b2b9cfb365f5c9c7db8d432942493594887", "report drift " + digest)
    return output


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(report(Path(tmp)))
