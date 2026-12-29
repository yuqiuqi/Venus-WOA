"""Record exact blocked link streams and check the reference counts against sealed ARM64 code."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from integration import library, unwind
from tools.reverse_review import ENV, run
from tools.ufs import check, verify
from validation.links import members, replay

REPORT = "c27c9ced6b6ad0386c478e97db791f8173471dc5d3a401f2c9c051df01a1c149"
COOKIE = "__security_cookie"
CHECK = "__security_check_cookie"


def positions(listing, name, span):
    """Fixed objdump profile for the six sealed members with one unwind span each."""
    rows = [" ".join(line.split()) for line in listing.splitlines() if line.strip()]
    check(rows[:2] == [name+": file format coff-arm64", "Disassembly of section .text:"], "header")
    function, start, size = span
    labels, hits = {}, []
    cursor = 0
    insn = None
    for row in rows[2:]:
        label = re.fullmatch(r"([0-9a-f]{16}) <(\w+)>:", row)
        if label:
            check(int(label[1], 16) == cursor and cursor not in labels, "label")
            labels[cursor] = label[2]
            insn = None
            continue
        rel = re.fullmatch(r"([0-9a-f]{16}): IMAGE_REL_ARM64_(\w+) (\S+)", row)
        if rel:
            off = int(rel[1], 16)
            check(insn and off == cursor-4, "site")
            if rel[3] in (COOKIE, CHECK):
                check(start <= off and off+4 <= start+size, "span")
                hits.append((off, insn, rel[2], rel[3]))
            insn = None
            continue
        op = re.fullmatch(r"([0-9a-f]+): ([a-z]\w*(?:\.\w+)?)( .*)?", row)
        check(op and int(op[1], 16) == cursor and labels, "instruction")
        insn = op[2]
        cursor += 4
    check(labels.get(start) == function and
          min((x for x in labels if x > start), default=cursor) == start+size, "function")
    check([h[1:] for h in hits] == [("adrp", "PAGEBASE_REL21", COOKIE),
                                    ("ldr", "PAGEOFFSET_12L", COOKIE),
                                    ("bl", "BRANCH26", CHECK)], "relocations")
    return [h[0] for h in hits]


def references(errors, users):
    """Order and multiplicity are specific to these pinned no-debug links."""
    blocks, counts = [], {}
    for symbol, copies in ((COOKIE, 2), (CHECK, 1)):
        refs = [f">>> referenced by venus.lib({obj}):({fn})" for obj, fn in users for _ in range(copies)]
        counts[symbol] = len(refs)
        rows = ["lld-link: error: undefined symbol: "+symbol, *refs[:3]]
        if len(refs) > 3:
            rows.append(f">>> referenced {len(refs)-3} more times")
        blocks.append("\n".join(rows))
    check(errors == "\n\n".join(blocks)+"\n", "diagnostic attribution")
    return counts


def streams(status, stdout, stderr, pin):
    check(status == 1 and stdout == b"", "link result")
    return verify(stderr, pin).decode("ascii")


def collect(work):
    report = json.loads(verify(members.exercise(work)+b"\n", REPORT))
    sites, cases = {}, {}
    for root, item in report["requests"].items():
        if item["status"] != "RUNTIME_BLOCKED":
            continue
        users = []
        for obj, _ in item["selected"]:
            if obj[:-4] not in item["runtime"]:
                continue
            if obj not in sites:
                pin = report["members"][obj]
                verify((work/obj).read_bytes(), pin)
                listing = run(["llvm-objdump", "-dr", "--no-show-raw-insn", obj], work)
                info = run(["llvm-readobj", "--unwind", obj], work)
                check(info.lstrip().startswith("File: "+obj+"\n"), "object")
                span, = unwind.records(info.replace("File: "+obj+"\n", "File: helper.obj\n", 1))
                check(report["symbols"].get(span[0]) == obj, "owner")
                sites[obj] = dict(coff=pin, span=span, offsets=positions(listing, obj, span))
            users.append((obj, sites[obj]["span"][0]))
        check(sorted(x[:-4] for x, _ in users) == sorted(item["runtime"]), "runtime users")
        argv = replay.LLD+["/verbose", "/map:row.map", "/export:"+root, library.LIB]
        result = subprocess.run(argv, cwd=work, env=ENV, input=b"", capture_output=True, timeout=300)
        log = streams(result.returncode, result.stdout, result.stderr, item["log"])
        check(not (work/"row.dll").exists() and not (work/"row.map").exists(), "partial output")
        counts = references(log[log.index("lld-link: error:"):], users)
        cases[root] = dict(argv=argv, exit=result.returncode, stdout=result.stdout.decode("ascii"),
                           stderr=log, digest=item["log"], selected=item["selected"],
                           direct=any(fn == root for _, fn in users), counts=counts)
    check(len(cases) == 10 and len(sites) == 6, "scope")
    return library.encode(dict(archive=report["archive"], report=REPORT, sites=sites, cases=cases))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        proof = collect(Path(tmp))
        verify(proof+b"\n", "23e328a335845a670be659338d3f7c479c86d6679f6ffd50c32bff7685a696d0")
        print(proof.decode())
