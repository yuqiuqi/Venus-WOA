"""Cross-check copied resource values. All code inputs are project-owned."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import tempfile

from . import boot, ufs
from .ufs import cells, check, string

ROOT = Path(__file__).resolve().parents[1]
COFF = "de7f29c5dd6034219a92a94c0ffc1927b43ccac9fda5931dab6a4a35c0084b80"
HOST = "/soc/ufshc@1d84000"
PHY = "/soc/ufsphy_mem@1d87000"
SHARED = "/soc/hwkm@10c0000"
PROVIDER = "/soc/apps-smmu@15000000"


def intersection(a, n, b, m):
    if not n or not m or max(a+n, b+m) > 2**32:
        return -1
    return max(0, min(a+n, b+m) - max(a, b))


def matches(stream, mask, output):
    if max(stream, mask, output) >= 65536:
        return -1
    return int(all(mask & bit or (stream & bit) == (output & bit)
                   for bit in (1 << i for i in range(16))))


def spi(kind, number, flags, gsi):
    if kind or number >= 988 or flags != 4 or not 32 <= gsi < 1020:
        return -1
    return int(number + 32 == gsi)


def literal(value):
    check(type(value) is int and 0 <= value < 2**32, "unsigned vector field")
    return str(value) + "u"


def vectors(rows):
    inputs, expected = [], []
    for kind, args in rows:
        check(kind in (0, 1, 2) and len(args) == (4, 3, 4)[kind], "case schema")
        data = [kind, *args] + [0] * (4 - len(args))
        inputs.append("{" + ",".join(map(literal, data)) + "}")
        expected.append(str((intersection, matches, spi)[kind](*args)))
    check(inputs, "no cases")
    return ("static const uint32_t cases[][5] = {\n" + ",\n".join(inputs)
            + "\n};\nstatic const int64_t expected[] = {" + ",".join(expected) + "};\n")


def synthetic():
    rng = random.Random(8350)
    top = 2**32 - 1
    for args in [(0, 1, 1, 1), (4, 4, 7, 5), (top, 1, top, 1), (0, top, 0, top),
                 (0, 0, 0, 1), (top, 2, 1, 1), (1, 1, top, 2)]:
        yield 0, args
    for _ in range(512):
        yield 0, tuple(rng.getrandbits(32) for _ in range(4))
        a, m = rng.getrandbits(16), rng.getrandbits(16)
        yield 1, (a, m, a ^ (m & rng.getrandbits(16)))
        yield 1, (a, m, rng.getrandbits(16))
    for args in [(65536, 0, 0), (0, 0, top), (0, 65536, 0), (0, 65535, 65535)]:
        yield 1, args
    for n in range(988):
        yield 2, (0, n, 4, n+32)
        yield 2, (0, n, 4, (n+1) % 988 + 32)
    for args in [(1, 0, 4, 32), (0, 988, 4, 32), (0, 0, 8, 32),
                 (0, 0, 4, 31), (0, 0, 4, 1020)]:
        yield 2, args


def inspect_tree(data, resources, outputs, cases):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    soc, host, provider = tree["/soc"], tree[HOST], tree[PROVIDER]
    base, size, gsi = resources
    check(cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,)
          and cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "bus profile")
    parent, = cells(tree["/"]["interrupt-parent"])
    gic = tree[refs[parent]]
    check(string(gic["compatible"]) == "arm,gic-v3" and cells(gic["#interrupt-cells"]) == (3,)
          and all("interrupt-parent" not in n and "interrupts-extended" not in n
                  for n in (soc, host)), "GIC inheritance")
    irq = (*cells(host["interrupts"]), gsi)
    check(len(irq) == 4 and spi(*irq) == 1, "UFS interrupt mismatch")
    cases.append((2, irq))
    check(string(provider["compatible"]) == "qcom,qsmmu-v500"
          and cells(provider["#iommu-cells"]) == (2,) and "stream-match-mask" not in provider,
          "SMMU profile")
    hits = {hex(x): [] for x in outputs}
    intervals, empty, streams, masked, spans = [], 0, 0, 0, 0
    for path, props in tree.items():
        if path.startswith("/soc/") and path.count("/") == 2 and "reg" in props:
            reg = cells(props["reg"])
            check(len(reg) % 2 == 0, "unaligned reg")
            for index, (addr, length) in enumerate(zip(reg[::2], reg[1::2])):
                if not length:
                    empty += 1
                    continue
                spans += 1
                interval = (base, size, addr, length)
                cases.append((0, interval))
                overlap = intersection(*interval)
                check(overlap >= 0, "invalid span")
                if overlap:
                    check(overlap == length, "partial overlap")
                    intervals.append((path, index, addr, length))
        if path.startswith("/__") or "iommus" not in props:
            continue
        for controller, args in ufs.resolve(tree, refs, "iommus", props["iommus"]):
            if controller != PROVIDER:
                continue
            streams += 1
            masked += int(args[1] != 0)
            for value in outputs:
                case = (*args, value)
                cases.append((1, case))
                result = matches(*case)
                check(result >= 0, "stream width")
                if result:
                    hits[hex(value)].append((path, *args, string(props["status"])))
    check((streams, masked, empty) == (90, 55, 6) and hits == {
        "0xe0": [(HOST, 224, 0, "ok")], "0x4a0": [("/soc/sdhci@8804000", 1184, 0, "disabled")],
        "0xc0": [], "0x4e0": []}, "stream comparison")
    check(len(intervals) == 5 and len(set(intervals)) == 5 and
          {(p, i) for p, i, _, _ in intervals} ==
          {(HOST, 0), (HOST, 1), (HOST, 2), (PHY, 0), (SHARED, 1)}, "unexpected window")
    check(host["reg-names"].split(b"\0")[2] == b"ufs_ice_hwkm"
          and tree[SHARED]["reg-names"].split(b"\0")[1] == b"ice_slave", "range labels")
    collisions = []
    for i, (p, _, a, n) in enumerate(intervals):
        for q, _, b, m in intervals[:i]:
            cases.append((0, (a, n, b, m)))
            if intersection(a, n, b, m):
                check({p, q} == {HOST, SHARED} and (a, n) == (b, m), "unexpected alias")
                collisions.append((a, n))
    check(collisions == [(0x1d90000, 0x9000)], "missing shared interval")
    covered = sum(n for _, n in {(a, n) for _, _, a, n in intervals})
    check(spans == 446 and size-covered == 29168, "unexpected window coverage")
    return dict(shared_range=collisions[0], uncovered_bytes=size-covered,
                nonempty=spans, zero_lengths=empty, streams=streams, masked=masked, hits=hits, irq=irq)


def private(samples, merged, cases, work):
    def pinned(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])
    raw = pinned("IORT.aml")
    check(sum(raw) % 256 == 45, "archival IORT checksum")
    outputs = sorted(x for rows in boot.mappings(raw).values() for x in rows.values())
    (work / "dsdt.aml").write_bytes(pinned("venus-dsdt.aml"))
    subprocess.run(["iasl", "-d", "dsdt.aml"], check=True, timeout=30,
                   cwd=work, stdout=subprocess.DEVNULL)
    resource = ufs.asl(boot.read(work, "dsdt.dsl").decode())
    check(resource == (0x1d84000, 0x1c000, 297), "ACPI profile")
    reference = inspect_tree(pinned("venus-android.dtb"), resource, outputs, cases)
    for i, pin in enumerate(boot.MERGED):
        data = ufs.verify(boot.read(merged, f"m{i}.dtb"), pin)
        check(inspect_tree(data, resource, outputs, cases) == reference, "variant difference")
    return reference


def execute(work, rows):
    def run(args):
        subprocess.run(args, cwd=ROOT, timeout=90, check=True)
    (work / "vectors.inc").write_text(vectors(rows), encoding="ascii")
    flags = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-I", str(work)]
    sources = ["tools/storage.c", "tests/storage_matrix.c"]
    run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
         "-fno-sanitize-recover=all", *sources, "-o", work / "host"])
    run([work / "host"])
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fo" + str(work / "storage.obj")])
    ufs.verify(boot.read(work, "storage.obj"), COFF)
    objs = []
    for i, name in enumerate(sources + ["tests/linux_start.S"]):
        objs.append(work / f"{i}.o")
        opts = flags + ["-ffreestanding"] if i < 2 else []
        run(["clang", "--target=aarch64-linux-gnu", *opts, "-c", name, "-o", objs[-1]])
    run(["ld.lld", "-static", "-e", "_start", *objs, "-o", work / "linux-test"])
    run(["qemu-aarch64", work / "linux-test"])
    return sha256(boot.read(work, "linux-test")).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            rows = list(synthetic())
            count = len(rows)
            evidence = private(*args.private, rows, work) if args.private else None
            digest = execute(work, rows)
            print(json.dumps(dict(synthetic=count, private_cases=len(rows)-count,
                                  evidence=evidence, host="PASS", linux_user_arm64="PASS",
                                  linux_sha256=digest, helper_coff=COFF,
                                  windows="NOT_RUN", physical="NOT_TESTED"), sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
