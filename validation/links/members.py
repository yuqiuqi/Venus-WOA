"""Cross-check both COFF indexes and actual per-export extraction on sealed project inputs."""
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from integration import library
from tools.reverse_review import run
from tools.ufs import check, verify
from validation.links import replay


def tables(raw, hashes, owners):
    """Narrow LLVM COFF archive profile. Member content is independently pinned."""
    check(raw.startswith(b"!<arch>\n"), "magic")
    pos = 8

    def take(name):
        nonlocal pos
        h = raw[pos:pos+60]
        check(len(h) == 60 and h[:16] == name.ljust(16) and h[58:] == b"\x60\n"
              and re.fullmatch(rb"[1-9][0-9]* *", h[48:58]), "member header")
        size = int(h[48:58])
        end = pos+60+size
        check(end <= len(raw) and (size % 2 == 0 or raw[end:end+1] == b"\n"), "member bounds")
        body = raw[pos+60:end]
        pos = end+size%2
        return body

    first, second = take(b"/"), take(b"/")
    long = b""
    names = {}
    for name in hashes:
        if len(name) > 15:
            names[name] = b"/"+str(len(long)).encode()
            long += name.encode()+b"\0"
        else:
            names[name] = name.encode()+b"/"
    if long:
        check(take(b"//") == long+b"\n"*(len(long)%2), "long names")
    offsets = {}
    for name, pin in hashes.items():
        offsets[name] = pos
        obj = verify(take(names[name]), pin)
        check(obj[:2] == b"\x64\xaa", "machine")
    check(pos == len(raw), "trailing bytes")

    def number(b, little=True):
        return int.from_bytes(b, "little" if little else "big")

    count, n = len(owners), len(offsets)
    check(number(first[:4], False) == count and number(second[:4]) == n, "index counts")
    members = list(offsets)
    at = 4+4*n
    check([number(second[i:i+4]) for i in range(4, at, 4)] == list(offsets.values())
          and number(second[at:at+4]) == count, "member directory")
    at += 4
    ordered = first[4+4*count:].split(b"\0")
    sorted_names = [name.encode() for name in sorted(owners)]
    check(ordered[-1:] == [b""] and sorted(ordered[:-1]) == sorted_names and
          second[at+2*count:] == b"".join(x+b"\0" for x in sorted_names), "symbol names")
    check([offsets[owners[s.decode()]] for s in ordered[:-1]] ==
          sorted(offsets[owners[s.decode()]] for s in ordered[:-1]), "first order")
    for i, symbol in enumerate(ordered[:-1]):
        owner = owners[symbol.decode()]
        check(number(first[4+i*4:8+i*4], False) == offsets[owner], "first index")
    for i, symbol in enumerate(sorted(owners)):
        slot = number(second[at+2*i:at+2*i+2])
        check(1 <= slot <= n and members[slot-1] == owners[symbol], "second index")
    return offsets


def trace(log, root, owners, expected, runtime, needs):
    lines = log.splitlines()
    check(lines and lines.pop(0) == "lld-link: Reading venus.lib", "input")
    loads = []
    for _ in expected:
        check(len(lines) >= 2, "short log")
        hit = re.fullmatch(r"lld-link: Loaded venus\.lib\((\w+\.obj)\) for (\w+)", lines[1])
        check(hit and lines[0] == f"lld-link: Reading venus.lib({hit[1]})"
              and owners.get(hit[2]) == hit[1], "owner")
        check(not loads or any(hit[2] in needs[name] for name, _ in loads), "trigger")
        loads.append(hit.groups())
        del lines[:2]
    check(loads and loads[0][1] == root and {k for k, _ in loads} == expected, "loaded set")
    if runtime:
        errors = []
        for block in "\n".join(lines).split("\n\n"):
            rows = block.splitlines()
            check(2 <= len(rows) <= 5, "references")
            error = re.fullmatch(r"lld-link: error: undefined symbol: (\w+)", rows[0])
            check(error, "diagnostic")
            errors.append(error[1])
            if len(rows) == 5:
                check(re.fullmatch(r">>> referenced [1-9]\d* more times", rows.pop()), "overflow")
            for row in rows[1:]:
                ref = re.fullmatch(r">>> referenced by venus\.lib\((\w+\.obj)\):\((\w+)\)", row)
                check(ref and ref[1] in runtime and owners.get(ref[2]) == ref[1]
                      and error[1] in needs[ref[1]], "reference")
        check(sorted(errors) == list(replay.RUNTIME), "runtime pair")
    else:
        check(len(lines) == 1 and re.fullmatch(r"lld-link: ICF needed \d+ iterations", lines[0]),
              "link log")
    return loads


def mapping(text, expected, root, address):
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    start = "Address Publics by Value Rva+Base Lib:Object"
    end = "entry point at 0000:00000000"
    check(lines.count(start) == lines.count(end) == 1, "map markers")
    found = {}
    for line in lines[lines.index(start)+1:lines.index(end)]:
        hit = re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{8} (\S+) ([0-9a-f]{16}) venus:(\w+\.obj)", line)
        check(hit and hit[1] not in found, "public row")
        found[hit[1]] = hit[3]
        if hit[1] == root:
            check(int(hit[2], 16) == address, "export address")
    check(found == expected, "public owners")


def exercise(work):
    check("19.1.7" in run(["lld-link", "--version"], work), "LLD")
    data = library.build(work)
    objects = data["objects"]
    hashes = {k+".obj": v["coff"] for k, v in objects.items()}
    functions = {s: k+".obj" for k, v in objects.items() for s in v["symbols"]}
    owners = dict(functions)
    for name, symbols in data["readonly"].items():
        owners.update(dict.fromkeys(symbols, name))
    check(len(functions) == 83 and len(owners) == 89, "inventory")
    offsets = tables((work/library.LIB).read_bytes(), hashes, owners)
    needs = {k+".obj": v["needs"] for k, v in objects.items()}
    image, path = work/"row.dll", work/"row.map"
    results = {}
    for root, member in sorted(functions.items()):
        order, runtime = replay.closure(objects, [member[:-4]])
        expected = {k+".obj" for k in order}
        check(not image.exists() and not path.exists(), "stale outputs")
        log = run(replay.LLD+["/verbose", "/map:row.map", "/export:"+root, library.LIB],
                  work, rc=int(bool(runtime)))
        selected = trace(log, root, owners, expected, {k+".obj" for k in runtime}, needs)
        item = dict(selected=selected, runtime=runtime, log=sha256(log.encode()).hexdigest())
        if runtime:
            check(not image.exists() and not path.exists(), "partial link")
            item.update(status="RUNTIME_BLOCKED", missing=replay.RUNTIME)
        else:
            info = run(["llvm-readobj", "--file-headers", "--coff-exports", "--coff-imports",
                        image.name], work)
            replay.exports(info, [root])
            base, = re.findall(r"^\s*ImageBase: (0x\w+)$", info, re.M)
            rva, = re.findall(r"^\s*RVA: (0x\w+)$", info, re.M)
            public = {s: name for s, name in owners.items() if name in expected}
            mapping(path.read_text(), public, root, int(base, 16)+int(rva, 16))
            item.update(status="NO_ENTRY_PE", pe=sha256(image.read_bytes()).hexdigest(),
                        public=public, rva=rva)
            image.unlink()
            path.unlink()
        results[root] = item
    return library.encode(dict(archive=data["archive"], offsets=offsets, members=hashes,
                               symbols=owners, requests=results))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        report = exercise(Path(tmp))
        verify(report+b"\n", "c27c9ced6b6ad0386c478e97db791f8173471dc5d3a401f2c9c051df01a1c149")
        print(report.decode())
