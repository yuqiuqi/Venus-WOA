"""Static CPU, GIC and timer comparisons for pinned Venus samples."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from . import boot, ufs
from .ufs import cells, check, string

TABLES = {
    "APIC": "7c3b50cbc6e81a81fba22f9676a3363568c47691dfad57fcf54a43e463eb92c7",
    "PPTT": "b3dcfab34872af5c3f7e9720d5ed89d46486e905c5d08568c43f227c53021d1b",
    "FACP": "7ade1fe3a204b7a29eb8eede48e14557a7ebd782a1165d83f9a02d956bfdc3ce",
    "GTDT": "2a8064d2a0d33dc43af3099294f4addf8d07d16349baac271047bfd4665ca674",
}


def header(data, name):
    check(len(data) >= 36 and data[:4] == name.encode() and
          int.from_bytes(data[4:8], "little") == len(data), "table identity or extent")


def records(data, offset):
    check(0 <= offset <= len(data), "table start")
    while offset < len(data):
        check(offset + 2 <= len(data), "record header")
        tag, size = data[offset:offset+2]
        check(2 <= size <= len(data)-offset, "record length")
        yield offset, tag, data[offset:offset+size]
        offset += size


def madt(data):
    cpus, regions = {}, {}
    for offset, tag, body in records(data, 44):
        check(len(body) == {11: 82, 12: 24, 13: 24, 14: 16}.get(tag),
              f"unsupported MADT entry at {offset}")
        if tag == 11:
            interface, uid, flags = struct.unpack_from("<III", body, 4)
            affinity, = struct.unpack_from("<Q", body, 68)
            check(interface == uid and uid not in cpus and flags & 1, "GICC identity")
            check(struct.unpack_from("<I", body, 20)[0] == 23 and
                  struct.unpack_from("<I", body, 56)[0] == 25, "GICC interrupts")
            cpus[uid] = (affinity, body[76])
        else:
            check(tag not in regions, "duplicate GIC region")
            regions[tag] = body
    check(cpus == {i: (256*i, int(i >= 4)) for i in range(8)}, "CPU map")
    check(set(regions) == {12, 13, 14} and regions[12][20] == 3, "GIC profile")
    distributor, = struct.unpack_from("<Q", regions[12], 8)
    redist, span = struct.unpack_from("<QI", regions[14], 4)
    return cpus, (distributor, redist, span)


def pptt(data):
    """Resolve processor parents, private resources and next-level cache edges."""
    items = {pos: (tag, body) for pos, tag, body in records(data, 36)}
    links, processors = {}, {}
    for pos, (tag, body) in items.items():
        if tag == 0:
            check(len(body) >= 20, "short processor")
            flags, parent, uid, n = struct.unpack_from("<4I", body, 4)
            check(len(body) == 20 + n*4, "resource count")
            refs = struct.unpack_from(f"<{n}I", body, 20)
            check(len(set(refs)) == n and all(r in items and items[r][0] in (1, 2)
                                              for r in refs), "resource target")
            links[pos] = parent
            if flags & 2:
                check(uid not in processors, "duplicate UID")
                processors[uid] = (parent, refs)
        elif tag == 1:
            check(len(body) == 24, "cache size")
            links[pos] = struct.unpack_from("<I", body, 8)[0]
        else:
            check(tag == 2 and len(body) == 30, "ID record")
    done = set()
    for start in links:
        pos, seen = start, set()
        while pos and pos not in done:
            check(pos in links and items[pos][0] == items[start][0] and pos not in seen,
                  "dangling, cyclic or mistyped link")
            seen.add(pos)
            pos = links[pos]
        check(not pos or items[pos][0] == items[start][0], "wrong link type")
        done.update(seen)
    return processors


def timer(data):
    check(len(data) == 156 and struct.unpack_from("<II", data, 88) == (1, 96),
          "GTDT profile")
    check(struct.unpack_from("<BH", data, 96) == (0, 60) and
          struct.unpack_from("<II", data, 108) == (1, 20), "timer frame bounds")
    return (struct.unpack_from("<8I", data, 48), struct.unpack_from("<Q", data, 100)[0],
            struct.unpack_from("<B3xQQ5I", data, 116))


def irq(spec, kind):
    check(len(spec) == 3 and spec[0] == kind and kind in (0, 1), "GIC type")
    check(0 <= spec[1] < (16 if kind else 988), "GIC number")
    return (16 if kind else 32) + spec[1], spec[2]


def namespace(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    ids = re.findall(r'Device \(CPU(\d)\) \{ Name \(_HID, "ACPI0007"\s*\) '
                     r'Name \(_UID, (Zero|One|0x[0-9A-F]+)\) '
                     r'Method \(_STA, 0, NotSerialized\) \{ Return \(0x0F\) \} '
                     r'Name \(_LPI, Package \(0x07\) \{ Zero, Zero, 0x04,', clean)
    check(len(ids) == clean.count("Device (CPU") == 8, "processor declaration count")
    parsed = [(int(i), int({"Zero": "0", "One": "1"}.get(uid, uid), 0)) for i, uid in ids]
    check(sorted(parsed) == [(i, i) for i in range(8)], "processor UID")


def sources(folder, regions, interrupts):
    base = Path(__file__).resolve().parents[1] / "docs" / "research"
    manifest = ufs.verify(boot.read(base, "boot-sources.tsv"), boot.MANIFEST)
    rows = csv.DictReader(io.StringIO(manifest.decode()), delimiter="\t")
    src = {r["key"]: boot.source(boot.read(folder, r["key"]), r["blob"])
           for r in rows if r["key"] in {"qc", "dsc", "and", "fdf"}}
    for name, value in zip(("ArmArchTimerSecIntrNum", "ArmArchTimerIntrNum",
                            "GicDistributorBase", "GicRedistributorsBase", "CoreCount",
                            "ClusterCount"), (*interrupts[:3:2], *regions[:2], 8, 3)):
        literal, = re.findall(rf"^\s*\w+\.Pcd{name}\|(\w+)\s*$", src["qc"], re.M)
        check(int(literal, 0) == value, name)
    check(re.search(r"^\s*USE_PHYSICAL_TIMER\s*=\s*0\s*$", src["dsc"], re.M), "timer mode")
    boot.sequence(src["and"], "!if $(USE_PHYSICAL_TIMER) == 1", "!else",
                  "ArmGenericTimerVirtCounterLib.inf", "!endif")
    boot.sequence(src["fdf"], "ArmGicDxe.inf", "TimerDxe/TimerDxe.inf")


def compare(data, cpus, regions, gtdt):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    parent, = cells(tree["/"]["interrupt-parent"])
    gic = tree[refs[parent]]
    check(string(gic["compatible"]) == "arm,gic-v3" and
          cells(gic["#interrupt-cells"]) == (3,), "GIC binding")
    dist, _, redist, size = cells(gic["reg"])
    check((dist, redist, size) == regions, "GIC resources")
    check(irq(cells(gic["interrupts"]), 1) == (25, 4) and
          irq(cells(tree["/soc/cpu-pmu"]["interrupts"]), 1) == (23, 4), "GIC PPIs")
    check(string(tree["/soc/psci"]["method"]) == "smc" and
          string(tree["/soc/psci"]["compatible"]) == "arm,psci-1.0", "PSCI")
    domains, idle, l2, l3 = {}, {}, set(), set()
    for path, p in tree.items():
        if not re.fullmatch("/cpus/cpu@[^/]+", path):
            continue
        hi, addr = cells(p["reg"])
        check(hi == 0 and addr not in domains and string(p["enable-method"]) == "psci",
              "CPU identity")
        provider, domain, arg = cells(p["qcom,freq-domain"])
        hw = tree[refs[provider]]
        check(string(hw["compatible"]) == "qcom,cpufreq-hw-epss" and
              cells(hw["#freq-domain-cells"]) == (2,) and arg == 4 and
              len(cells(hw["reg"])) == 6, "frequency provider")
        domains[addr] = domain
        state, = cells(p["cpu-idle-states"])
        idle[addr] = refs[state]
        mid, = cells(p["next-level-cache"])
        last, = cells(tree[refs[mid]]["next-level-cache"])
        check(mid != last and "next-level-cache" not in tree[refs[last]], "cache chain")
        l2.add(mid)
        l3.add(last)
    check(domains == {mpidr: (i >= 4) + (i == 7) for i, (mpidr, _) in cpus.items()},
          "frequency grouping")
    check(len(l2) == 8 and len(l3) == 1 and len(set(idle.values())) == 2 and
          all(idle[addr] == idle[0 if addr < 1024 else 1024] for addr in domains),
          "idle/cache grouping")

    core, block, frame = gtdt
    arch = tree["/soc/timer"]
    mem = tree["/soc/timer@17c20000"]
    first = tree["/soc/timer@17c20000/frame@17c21000"]
    for node in (tree["/soc"], gic, tree["/soc/cpu-pmu"], arch, mem, first):
        check("interrupt-parent" not in node and "interrupts-extended" not in node,
              "unexpected interrupt override")
    check(cells(arch["clock-frequency"]) == cells(mem["clock-frequency"]) == (19200000,),
          "DT timer frequency")
    check(string(arch["compatible"]) == "arm,armv8-timer" and "interrupt-names" not in arch,
          "timer order")
    specs = cells(arch["interrupts"])
    pp = [irq(specs[i:i+3], 1) for i in range(0, len(specs), 3)]
    check(pp == [(n, 0xff08) for n in (29, 30, 27, 28)] and
          core == (29, 0, 30, 0, 27, 0, 26, 0), "changed timer discrepancy")
    sp = cells(first["interrupts"])
    check(cells(mem["reg"])[0] == block and cells(first["reg"])[::2] == frame[1:3]
          and cells(first["frame-number"]) == (frame[0],) and len(sp) == 6
          and (irq(sp[:3], 0), irq(sp[3:], 0)) == ((frame[3], 4), (frame[5], 4))
          and frame[4] == frame[6] == 0, "memory timer resources")
    return dict(dt_ppi=pp, gtdt_interrupts=core[::2], gtdt_flags=core[1::2],
                frame_spi=(frame[3], frame[5]), domains=domains, idle=idle)


def audit(samples, tables, source):
    raw = {name: ufs.verify(boot.read(tables, name+".aml"), digest)
           for name, digest in TABLES.items()}
    for name, data in raw.items():
        header(data, name)
    cpus, regions = madt(raw["APIC"])
    topo = pptt(raw["PPTT"])
    check(set(topo) == set(cpus) and set(topo.values()) == {(90, (142, 166))},
          "PPTT vs MADT")
    check(struct.unpack_from("<H", raw["FACP"], 129)[0] == 1, "FADT PSCI")
    gtdt = timer(raw["GTDT"])
    sources(source, regions, gtdt[0])
    dsdt, android = [ufs.verify(boot.read(samples, name), ufs.PINS[name])
                     for name in ("venus-dsdt.aml", "venus-android.dtb")]
    expected = compare(android, cpus, regions, gtdt)
    stock = samples / "stock-selective"
    check(stock.is_dir() and not stock.is_symlink(), "stock directory")
    bases, entries = [ufs.verify(boot.read(stock, name), ufs.PINS["stock-selective/" + name])
                      for name in ("dtb.img", "dtbo.img")]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "table.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=tmp, timeout=30,
                       check=True, stdout=subprocess.DEVNULL)
        namespace(boot.read(folder, "table.dsl").decode())
        (folder / "entry.dtbo").write_bytes(ufs.overlay(entries))
        bases = list(ufs.split(bases))
        for i, digest in enumerate(boot.MERGED):
            (folder / "base.dtb").write_bytes(bases[i])
            name = f"merged{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=tmp, check=True, timeout=300)
            data = ufs.verify(boot.read(folder, name), digest)
            check(compare(data, cpus, regions, gtdt) == expected, "variant difference")
    return dict(expected, uid_affinity_class=cpus, tier="static", physical="NOT_TESTED",
                timer_agreement=False, runtime="UNKNOWN", raw_sums={
                    k: sum(v) % 256 for k, v in raw.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("samples", "tables", "source"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.samples, args.tables, args.source), indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))
