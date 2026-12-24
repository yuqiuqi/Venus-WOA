"""Read-only, sample-specific Venus storage audit. No AML execution."""
import argparse
import hashlib
import json
import re
import stat
import struct
import subprocess
import tempfile
from pathlib import Path


PINS = {
    "stock-selective/dtb.img": "d2311178f27ef6d66a69009cb68221d7498015b27da8b0e7bb2c40d9394a53f0",
    "stock-selective/dtbo.img": "12f72124d481c8dbe520fd141901932d4828be01ec0168ed0b41e1182ea82ef9",
    "venus-android.dtb": "b6c2841a535004b11437eff288864cd0c68b893a3cab1b2273da7df9826cdc40",
    "venus-dsdt.aml": "e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266",
    "IORT.aml": "6e1bc97bb2c80d616a9886c02c079a740e575de14281c310f48c5988075069e9",
}
SYMBOLS = ("ufsphy_mem", "ufshc_mem")
CELLS = dict(clocks="#clock-cells", resets="#reset-cells", phys="#phy-cells",
             iommus="#iommu-cells", interconnects="#interconnect-cells",
             **{"reset-gpios": "#gpio-cells"})


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify(data, digest):
    check(hashlib.sha256(data).hexdigest() == digest, f"expected SHA-256 {digest}")
    return data


def cells(data):
    check(len(data) % 4 == 0, "unaligned cells")
    return struct.unpack(f">{len(data)//4}I", data)


def string(data):
    check(data.endswith(b"\0") and data.count(b"\0") == 1, "expected one string")
    return data[:-1].decode("ascii")


def split(data):
    """Packed v17 profile with one empty reservation terminator."""
    check(data, "empty image")
    while data:
        check(len(data) >= 56, "short header")
        magic, n, start, names, reserve, ver, last, _, ns, size = cells(data[:40])
        check((magic, start, reserve, ver, last) == (0xd00dfeed, 56, 40, 17, 16)
              and data[40:56] == bytes(16), "unsupported FDT layout")
        check(size % 4 == 0 and start + size == names and names + ns == n <= len(data),
              "invalid FDT boundaries")
        yield data[:n]
        data = data[n:]


def parse(blob):
    limit = cells(blob[12:16])[0]
    pos = 56
    nodes, stack, parents = {}, [], set()
    while pos < limit:
        token, = cells(blob[pos:pos+4])
        pos += 4
        if token == 1:
            end = blob.index(0, pos, limit)
            name = blob[pos:end].decode("ascii")
            check("/" not in name and bool(stack) == bool(name), "bad node")
            if stack:
                parents.add(stack[-1])
            path = (stack[-1].rstrip("/") if stack else "") + "/" + name
            check(path not in nodes and len(stack) < 128, "duplicate or deep node")
            stack.append(path)
            nodes[path] = {}
            pos = (end + 4) & ~3
        elif token == 2:
            check(stack, "unmatched end")
            stack.pop()
        elif token == 3:
            check(stack and stack[-1] not in parents and pos + 8 <= limit, "property position")
            length, offset = cells(blob[pos:pos+8])
            pos += 8
            check(pos + length <= limit and limit + offset < len(blob), "property bounds")
            name = blob[limit+offset:blob.index(0, limit+offset)].decode("ascii")
            props = nodes[stack[-1]]
            check(name and name not in props, "empty or duplicate property")
            props[name] = blob[pos:pos+length]
            pos = (pos + length + 3) & ~3
        elif token == 9:
            check(nodes and not stack and pos == limit, "incorrect end")
            return nodes
        else:
            check(token == 4, "bad token")
    raise ValueError("missing end")


def forest(data):
    return [parse(blob) for blob in split(data)]


def overlay(data):
    check(len(data) >= 32, "short DT table")
    magic, size, header, stride, count, start, _, version = cells(data[:32])
    check((magic, header, stride, count, start, version) == (0xd7b7ab1e, 32, 32, 37, 32, 0)
          and start + stride * count <= size <= len(data), "DT table layout")
    offset = start + 27 * stride
    n, pos = cells(data[offset:offset+8])
    check(start + stride * count <= pos < pos + n <= size, "entry bounds")
    return verify(data[pos:pos+n], "aef7894ad6c2c5fe2446070ebd15a8176e044b0cf7165a72d8251102ca33d626")


def index(nodes):
    refs = {}
    for path, props in nodes.items():
        keys = {"phandle", "linux,phandle"} & props.keys()
        if keys:
            handle, = {cells(props[key]) for key in keys}
            value, = handle
            check(0 < value < 0xffffffff and value not in refs, "invalid phandle")
            refs[value] = path
    return refs


def resolve(nodes, refs, key, data):
    values = cells(data)
    result = []
    while values:
        path = refs.get(values[0])
        check(path is not None, "unknown provider for " + key)
        width, = cells(nodes[path][CELLS[key]]) if key in CELLS else (0,)
        check(width < len(values), "incomplete " + key)
        result.append((path, values[1:1+width]))
        values = values[1+width:]
    check(result, "empty " + key)
    return result


def iort(data):
    check(len(data) >= 48 and data[:4] == b"IORT"
          and int.from_bytes(data[4:8], "little") == len(data), "IORT header")
    count, pos = struct.unpack_from("<II", data, 36)
    check(pos == 48, "IORT first node")
    nodes, matches = {}, []
    for _ in range(count):
        check(pos + 16 <= len(data), "node header")
        kind, size, _, _, n, off = struct.unpack_from("<BHBIII", data, pos)
        check(size >= 16 and pos + size <= len(data), "node size")
        check(not n or 16 <= off <= size - 20*n, "mapping bounds")
        maps = [struct.unpack_from("<5I", data, pos+off+20*i) for i in range(n)]
        nodes[pos] = (kind, maps)
        if kind == 1:
            name = pos + 29
            end = data.index(0, name, pos + (off if n else size))
            if data[name:end] == b"\\_SB.UFS0":
                matches.append(maps)
        pos += size
    check(pos == len(data) and len(matches) == 1, "IORT extent or UFS ambiguity")
    for _, maps in nodes.values():
        check(all(row[3] in nodes for row in maps), "dangling IORT reference")
    check(matches[0] and all(nodes[row[3]][0] == 3 for row in matches[0]), "SMMU target")
    return count, matches[0]


def asl(text):
    """Check selected declarations in pinned iASL output, never evaluate methods."""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    text = " ".join(text.split())
    prefix, sep, rest = text.partition("Device (UFS0)")
    check(sep and "Device (UFS0)" not in rest and r"Scope (\_SB)" in prefix,
          "missing or ambiguous UFS0")
    device = rest.split("Device (DEV0)", 1)[0]
    condition = "If ((STOR == One))"
    check("Name (STOR, 0xABCABCAB)" in prefix
          and "Method (_STA, 0, NotSerialized) { " + condition
          + " { Return (0x0F) } Else { Return (Zero) } }" in device, "status branch")
    for item in (r"Name (_DEP, Package (One) { \_SB.PEP0 })", 'Name (_HID, "QCOM24A5")',
                 "Name (_CCA, One)", "Name (_UID, Zero)", r"Alias (\_SB.PSUB, _SUB)",
                 "Method (_CRS, 0, NotSerialized)", "Return (RBUF)"):
        check(item in device, "UFS declaration " + item)
    check('Device (PEP0) { Name (_HID, "QCOM1A17")' in rest
          and "Method (BPMD, 0, NotSerialized) { " + condition
          + " { Return (CPCC) } Else { Return (FPCC) } }" in rest, "power dependency")
    for name in ("CPCC", "FPCC"):
        check('Name (' + name + r', Package (0x01) { Package (0x06) { "DEVICE", "\\_SB.UFS0",'
              in rest, "power package " + name)
    mem = re.findall(r"Memory32Fixed \(ReadWrite, (0x\w+), (0x\w+),", device)
    irq = re.findall(r"Interrupt \(ResourceConsumer, Level, ActiveHigh, Exclusive, ,, \) { (0x\w+),", device)
    check(len(mem) == len(irq) == 1, "resource pattern")
    return tuple(int(v, 16) for v in (*mem[0], irq[0]))


def paths(d):
    return [string(d["/__symbols__"][s]) for s in SYMBOLS]


def graph(d, resources, routes, smmu):
    refs = index(d)
    phy, host = paths(d)
    result = {}
    for path in (phy, host):
        props = d[path]
        check(string(props["status"]) == "ok", "inactive " + path)
        result[path] = {k: resolve(d, refs, k, v) for k, v in props.items()
                        if k in CELLS or k.endswith("-supply")}
    check(result[host]["phys"][0][0] == phy and result[phy]["resets"][0][0] == host,
          "PHY or reset reference")
    h = d[host]
    check("dma-coherent" in h and "interrupt-parent" not in h
          and "interrupt-parent" not in d["/soc"], "inheritance")
    parent, = cells(d["/"]["interrupt-parent"])
    gic = d[refs[parent]]
    kind, spi, flags = cells(h["interrupts"])
    base, length, irq = resources
    check(string(gic["compatible"]) == "arm,gic-v3" and cells(gic["#interrupt-cells"]) == (3,)
          and (kind, spi + 32, flags) == (0, irq, 4), "SPI/GSI comparison")
    check(cells(d["/soc"]["ranges"]) == (0, 0, 0, 0xffffffff), "bus translation")
    regs = cells(h["reg"]) + cells(d[phy]["reg"])
    check(len(regs) == 8 and base == regs[0]
          and all(base <= start < start + size <= base + length
                  for start, size in zip(regs[::2], regs[1::2])), "resource containment")
    (provider, (sid, mask)), = result[host]["iommus"]
    check(mask == 0 and cells(d[provider]["reg"])[:2] == smmu
          and sid in routes, "SMMU or stream comparison")
    return result, sorted(routes - {sid})


def audit(root):
    inputs = []
    for name, digest in PINS.items():
        path = root / name
        info = path.lstat()
        check(stat.S_ISREG(info.st_mode) and info.st_size <= 1 << 24, "regular files only")
        inputs.append(verify(path.read_bytes(), digest))
    stock, container, android, dsdt, iomap = inputs
    check(sum(dsdt) % 256 == 0 and sum(iomap) % 256 == 45, "raw ACPI sums")
    count, maps = iort(iomap)
    check(count == 23 and len(maps) == 2 and all((m[1], m[3], m[4]) == (0, 48, 0)
                                                for m in maps), "UFS IORT shape")
    smmu = struct.unpack_from("<QQ", iomap, 48 + 16)
    routes = {m[2] for m in maps}
    bases = list(split(stock))
    trees = [parse(b) for b in bases]
    check([len(t) for t in trees] == [3043, 3043, 2994, 3043, 3043, 2994, 3233, 3158, 3158, 1],
          "base inventory")
    patch = overlay(container)
    ov, = forest(patch)
    board, = forest(android)
    check(len(ov) == 1663 and len(board) == 4033 and
          all(ov["/"][k] == board["/"][k] for k in ("model", "qcom,board-id")), "board metadata")
    for t in trees[:-1]:
        check(all(string(t[p]["status"]) == "disabled" for p in paths(board)), "base status")
    for i, symbol in enumerate(SYMBOLS, 74):
        fragment = f"/fragment@{i}"
        check(string(ov["/__fixups__"][symbol]) == fragment + ":target:0"
              and string(ov[fragment + "/__overlay__"]["status"]) == "ok", symbol)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "table.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=tmp, check=True,
                       stdout=subprocess.DEVNULL, timeout=30)
        resources = asl((work / "table.dsl").read_text())
        expected, extra = graph(board, resources, routes, smmu)
        (work / "entry.dtbo").write_bytes(patch)
        results = []
        for i, blob in enumerate(bases[:3]):
            check(string(trees[i]["/"]["compatible"]) == "qcom,lahaina", "family")
            (work / "base.dtb").write_bytes(blob)
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", f"{i}.dtb", "entry.dtbo"],
                           cwd=tmp, check=True, timeout=300)
            merged = (work / f"{i}.dtb").read_bytes()
            d, = forest(merged)
            check(paths(d) == paths(board) and all(d[p] == board[p] for p in paths(board)),
                  f"base {i} UFS properties")
            check(graph(d, resources, routes, smmu) == (expected, extra), f"base {i} providers")
            results.append(dict(base=i, nodes=len(d), sha256=hashlib.sha256(merged).hexdigest()))
    return dict(tier="static", physical="NOT_TESTED", windows_binding="UNKNOWN",
                inputs=PINS, merged=results, providers=expected, iort_raw_sum=45,
                unmatched_iort_outputs=extra, installed_STOR="UNKNOWN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    try:
        print(json.dumps(audit(parser.parse_args().samples), sort_keys=True, indent=2))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))
