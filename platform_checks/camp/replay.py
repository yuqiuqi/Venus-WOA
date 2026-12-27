"""Detached CAMP resource comparison for a pinned camera profile."""
import argparse
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import platform
import random
import re
from struct import iter_unpack, pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.first import replay as first
from tools import boot, camera, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

BASES = (0xac4f000, 0xac50000, 0xac40000, 0xac4d000)
SPIS = (460, 271, 459, 461)


def encode(regions, numbers):
    mem = b"".join(pack("<BHBII", 134, 9, 1, start, size) for start, size in regions)
    irq = b"".join(pack("<BHBBI", 137, 6, 3, 1, x) for x in numbers)
    return mem + irq + b"\x79\0"


def expected(raw):
    if len(raw) != 119:
        return -1
    regions = [(a, n) for _, _, _, a, n in iter_unpack("<BHBII", raw[:72])]
    numbers = [row[-1] for row in iter_unpack("<BHBBI", raw[72:117])]
    if raw != encode(regions, numbers) or len(set(numbers)) != 5 or not all(
            32 <= x < 1020 for x in numbers):
        return -1
    spans = sorted((a, a+n-1) for a, n in regions)
    if any(lo > hi or hi >= 2**32 for lo, hi in spans):
        return -1
    if any(left[1] >= right[0] for left, right in zip(spans, spans[1:])):
        return -1
    mask = 0
    for i, (start, spi) in enumerate(zip(BASES, SPIS)):
        target = (start, start+4095)
        if target in spans:
            mask |= 1 << i
        elif any(max(start, lo) <= min(target[1], hi) for lo, hi in spans):
            mask |= 16 << i
        if spi+32 in numbers:
            mask |= 256 << i
    return mask


def corpus():
    regions = [(x, 4096) for x in BASES] + [(0, 4096), (2**32-4096, 4096)]
    numbers = [x+32 for x in SPIS] + [1019]
    full = encode(regions, numbers)
    for n in range(120):
        yield full[:n]
    yield full + b"\0"
    for i in range(8*len(full)):
        changed = bytearray(full)
        changed[i//8] ^= 1 << (i % 8)
        yield bytes(changed)
    for order in permutations(numbers):
        yield encode(regions[::-1], order)
    for i in range(5):
        for x in [0, 31, 32, 1019, 1020, 2**32-1, *numbers]:
            yield encode(regions, numbers[:i]+[x]+numbers[i+1:])
    for i in range(6):
        for a, n in regions:
            for shift in (-4096, -4095, -1, 0, 1, 4095, 4096):
                for size in (0, 1, n-1, n, n+1, 2**32-1):
                    other = regions.copy()
                    other[i] = ((a+shift) % 2**32, size)
                    yield encode(other, numbers)
    rng = random.Random(8350)
    for _ in range(512):
        spans = [(rng.choice(BASES) + rng.randrange(-8192, 8192), rng.randrange(1, 4097))
                 for _ in range(6)]
        yield encode(spans, rng.sample(range(32, 1020), 5))


def emit(extra):
    for raw in [*corpus(), *extra]:
        data = ",".join(map(str, raw)) or "0"
        yield f"{{{len(raw)},{expected(raw)},{{{data}}}}},\n"


def board(tree):
    camera.project(tree)
    root, soc = tree["/"], tree["/soc"]
    check(cells(root["#address-cells"]) == (2,) and
          cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,) and
          cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "identity window")
    handle, = cells(root["interrupt-parent"])
    gic = "/soc/interrupt-controller@17a00000"
    check(ufs.index(tree).get(handle) == gic and tree[gic]["compatible"] == b"arm,gic-v3\0"
          and cells(tree[gic]["#interrupt-cells"]) == (3,)
          and tree[gic]["interrupt-controller"] == b"", "GIC")
    for i, (suffix, kind, labels, irq_name) in enumerate([
        ("cci0", "cci\0simple-bus", "cci", "cci"),
        ("cci1", "cci\0simple-bus", "cci", "cci"),
        ("cam-cpas", "cam-cpas", "cam_cpas_top\0cam_camnoc\0cam_rpmh", "cpas_camnoc"),
        ("cpas-cdm0", "cam-cpas-cdm1_2", "cpas-cdm", "cpas-cdm"),
    ]):
        node = tree["/soc/qcom,"+suffix]
        check(node["compatible"] == ("qcom,"+kind+"\0").encode() and node["status"] == b"ok\0",
              "provider")
        for props in (soc, node):
            check(not {"interrupt-parent", "interrupts-extended", "interrupt-map",
                       "interrupt-controller"}.intersection(props), "route override")
        tail = (0xac42000, 0x8000, 0xbbf0000, 0x1f00) if i == 2 else ()
        check(cells(node["reg"]) == (BASES[i], 4096, *tail)
              and node["reg-names"] == (labels+"\0").encode(), "region")
        check(cells(node["interrupts"]) == (0, SPIS[i], 1)
              and node["interrupt-names"] == (irq_name+"\0").encode(), "route")


def reference(samples):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        clean = first.projection(boot.read(work, "ref.dsl").decode())
    camp = interfaces.block(clean, "Device", "CAMP")
    verify(camp.encode(), "309e613554ab08139e72883183136028bf9881c33059df19ea8e57839d245651")
    crs = interfaces.block(camp, "Method", "_CRS, 0, NotSerialized")
    regions = [(int(a, 16), int(n, 16)) for a, n in re.findall(
        r"Memory32Fixed \(ReadWrite, (0x\w+), (0x\w+), ", crs)]
    irqs = [int(x, 16) for x in re.findall(
        r"Interrupt \(ResourceConsumer, Edge, ActiveHigh, Exclusive, ,, \) \{ (0x\w+), \}", crs)]
    data = encode(regions, irqs)
    check(len(regions) == 6 and len(irqs) == 5 and raw.count(data) == 1
          and raw.index(data) == 0x13721 and expected(data) == 0x70c, "CAMP template")
    return data


def private(samples, merged, drivers, gic):
    def source(folder, name, digest):
        raw = boot.read(folder, name)
        reject(lambda b: boot.source(b, digest), raw[:-1])
        return " ".join(boot.source(raw, digest).split())

    cci = source(drivers, "cam_cci_soc.c", "fde91ad134599779c0aec518e834b814c8274b42")
    util = source(drivers, "cam_soc_util.c", "db2dd9dd77f2b968e3bab8be1f784ab81d5950c8")
    irq = source(gic, "irq-gic-v3.c", "3de351e66ee844f8ac0f9d25be6f36cbd2ac2770")
    boot.sequence(cci, "soc_info->reg_map[0].mem_base", "cam_soc_util_get_dt_properties(soc_info)",
                  "cam_soc_util_request_platform_resource(soc_info, cam_cci_irq, new_cci_dev)")
    boot.sequence(util, '"reg-names"', "platform_get_resource_byname(soc_info->pdev, IORESOURCE_MEM",
                  '"interrupt-names"', "platform_get_resource_byname(soc_info->pdev, IORESOURCE_IRQ",
                  "int cam_soc_util_request_platform_resource(", "reg_map[i].mem_base = ioremap(",
                  "devm_request_irq(")
    boot.sequence(irq, "if (is_of_node(fwspec->fwnode))", "case 0: /* SPI */",
                  "*hwirq = fwspec->param[1] + 32;")
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(raw, digest))
        board(tree)
        for key in ("/soc/qcom,cci0", "/soc/qcom,cci1", "/soc/qcom,cam-cpas", "/soc/qcom,cpas-cdm0"):
            for field in ("reg", "reg-names", "interrupts", "interrupt-names", "interrupt-parent"):
                reject(board, {**tree, key: {**tree[key], field: b""}})
        reject(board, {**tree, "/soc": {**tree["/soc"], "ranges": bytes(16)}})
    print("Four trees, 84 rejected variants, three source pins. Runtime unknown.")
    return [reference(samples)]


PINS = {
    "matrix.c": "3ff0917dea539a282f8fb3de5c3675e4d20852dada8a8d0c6fa13f2201244dbc",
    "camp.c": "b6550e40458da0168849cbcb641c065e437057b5ee8d554015f1658f90e8e797",
    "oracle": "ff84a4d9c625ce29ddd5030ef893b4c516e80e922d657fba5b3746d369e3e588",
    "oracle-private": "e3afc9253595c66be6214bda925d5dd6b54764e9f3a2cc743c9d5c7104ffcc94",
    "ELF": "d5f467a7345584c18616deb91fa6d21a14f408d1b755f2dd60b39e56b3553adc",
    "ELF-private": "8270dfa203d75debeb17404c2b41a743576e403901897dca37d7412f5944ef37",
    "COFF": "4986b8c6ef45ed47f26447aadd03f08b12e2f2bac6c4284ef4e12af43220ed39",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work, extra):
    suffix = '-private' if extra else ''
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("camp.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/camp", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("camp.c", (work / "camp.c").read_bytes())
    vectors = "".join(emit(extra)).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 3272 + len(extra), "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle"+suffix, vectors))
    reject(lambda data: pinned("oracle"+suffix, data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["camp.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "camp.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF"+suffix, elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("size != 119", "size < 119", 1),
        ("p[117] != 0x79", "p[117] < 0x79", 1),
        (" || p[118]", "", 1),
        ("!= 0x01000986", "< 0x01000986", 1),
        (" || !n ||", " ||", 1),
        ("(uint64_t)a + n", "a + n", 1),
        ("end > (UINT64_C", "end >= (UINT64_C", 1),
        ("a < b +", "a <= b +", 1),
        ("b < end", "b <= end", 1),
        ("n == 4096", "n <= 4096", 1),
        ("a < bases[k]", "a <= bases[k]", 1),
        ("bases[k] < end", "bases[k] <= end", 1),
        ("16 << k", "8 << k", 1),
        ("!= 0x03000689", "< 0x03000689", 1),
        ("d[4] != 1", "d[4] > 1", 1),
        ("irq < 32", "irq < 31", 1),
        ("irq > 1019", "irq > 1020", 1),
        ("9*j) == irq", "9*j) == irq && irq == 0", 1),
        ("492, 303", "460, 271", 1),
        ("256 << k", "128 << k", 1),
    ]:
        with mutant(work / "camp.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "camp.c", "/Focamp.obj"], work)
    obj = (work / "camp.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "camp.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "camp.obj"], work)
    check(sorted(row.split()[1:] for row in symbols.splitlines()) == [
        ["R", "__xmm@000001ed000001eb0000012f000001ec"],
        ["R", "__xmm@00000800000004000000020000000100"],
        ["T", "venus_camp_compare"],
    ], "external definitions")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    extra = private(*args.private) if args.private else []
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve(), extra)
