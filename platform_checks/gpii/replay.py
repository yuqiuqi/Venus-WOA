"""Detached GPI instance membership, no device or DMA access."""
import argparse
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import platform
import random
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.first import replay as first
from tools import boot, gpi, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

BASE = (0x900000, 0xa00000, 0x800000)
SPIS = (tuple(range(244, 256)), (*range(279, 285), *range(293, 299)), tuple(range(588, 600)))
IDS = ((279, 280), (316,), (621, 624))
POOL = (range(1, 7), range(8), range(8))
PROVIDERS = {1: 0, 2: 0, 3: 1}


def bits(n):
    return {i for i in range(32) if n & (1 << i)}


def expected(profile, direction, tx, rx, same):
    if profile not in PROVIDERS or direction not in (0, 1):
        return -1
    uid = PROVIDERS[profile]
    allowed = set(POOL[uid])
    occupied, existing = bits(tx | rx), bits(same)
    if not existing <= occupied <= allowed or len(existing) > 1:
        return -1
    if existing & bits((tx, rx)[direction]):
        return 3
    choices = existing or (allowed - occupied)
    if not choices:
        return 2
    return int(SPIS[uid][min(choices)]+32 in IDS[uid])


def cases():
    rng = random.Random(8350)
    for profile, direction in product(PROVIDERS, (0, 1)):
        indexes = POOL[PROVIDERS[profile]]
        for state in range(1 << len(indexes)):
            used = sum(1 << i for j, i in enumerate(indexes) if state & (1 << j))
            for tx, rx in ((0, used), (used, 0), (used, used)):
                yield profile, direction, tx, rx, 0
                for i in bits(used):
                    yield profile, direction, tx, rx, 1 << i
        for _ in range(256):
            yield profile, direction, rng.randrange(256), rng.randrange(256), rng.choice(
                [0, 1 << rng.randrange(8), rng.getrandbits(32)])
        for mask in (1, 6, 128, 256, 1 << 31, 2**32-1):
            for tx, rx, same in [(mask, 0, 0), (0, mask, 0), (0, 0, mask), (mask, mask, mask)]:
                yield profile, direction, tx, rx, same
    for profile, direction in product((0, 1, 2, 3, 4, 2**32-1), (0, 1, 2, 2**32-1)):
        yield profile, direction, 0, 0, 0


def emit():
    for row in sorted(set(cases())):
        yield "{" + "".join(f"{x}u," for x in row) + str(expected(*row)) + "},\n"


def reference(samples):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        clean = first.projection(boot.read(work, "ref.dsl").decode())
    for uid, pin in enumerate((
        "c3fc78e0eddc9b931196118f91a76827ebfed5f66fbbfd015e6f89254de6500c",
        "08a3f2f92776ebd2186b3920164b6ccaf160b6abacc4976167c4f6c2f44fd0a8",
        "ff5b9d12d914b65d6f349d135a0a308787354bd3926903f5dc0bbeaaa8f4caee",
    )):
        block = interfaces.block(clean, "Device", f"QGP{uid}")
        verify(block.encode(), pin)
        label = ("Zero", "One", "0x02")[uid]
        boot.sequence(block, 'Name (_HID, "QCOM1A88")', f"Name (_UID, {label})",
                      "Method (_CRS, 0, Serialized)", "Memory32Fixed (ReadWrite,",
                      f"0x{BASE[uid]+0x4000:08X}, 0x00050000,", "Return (RBUF)")
        lines = re.findall(r"Interrupt \(ResourceConsumer, Level, ActiveHigh, Exclusive, ,, \) "
                           r"\{ (0x\w+), \}", block)
        check(tuple(int(n, 16) for n in lines) == IDS[uid], "GSI")
        encoded = pack("<BHBII", 134, 9, 1, BASE[uid]+0x4000, 0x50000)
        encoded += b"".join(pack("<BHBBI", 137, 6, 1, 1, n) for n in IDS[uid]) + b"\x79\0"
        check(raw.count(encoded) == 1 and raw.index(encoded) == (0x12c48, 0x12caf, 0x12d0e)[uid],
              "template")


def board(tree):
    gpi.extract(tree)
    root, soc = tree["/"], tree["/soc"]
    handle, = cells(root["interrupt-parent"])
    path = "/soc/interrupt-controller@17a00000"
    check(ufs.index(tree).get(handle) == path and tree[path]["compatible"] == b"arm,gic-v3\0"
          and cells(tree[path]["#interrupt-cells"]) == (3,)
          and tree[path]["interrupt-controller"] == b"", "GIC")
    check(cells(root["#address-cells"]) == (2,)
          and cells(soc["#address-cells"]) == cells(soc["#size-cells"]) == (1,)
          and cells(soc["ranges"]) == (0, 0, 0, 0xffffffff), "identity translation")
    for uid, base in enumerate(BASE):
        node = tree[f"/soc/qcom,gpi-dma@{base:x}"]
        for props in (soc, node):
            check(not {"interrupt-parent", "interrupt-map", "interrupt-controller",
                       "interrupts-extended"}.intersection(props), "route override")
        check(node["compatible"] == b"qcom,gpi-dma\0" and node["status"] == b"ok\0"
              and node["reg-names"] == b"gpi-top\0" and cells(node["reg"]) == (base, 0x60000)
              and cells(node["qcom,max-num-gpii"]) == (12,), "provider")
        pool, = cells(node["qcom,gpii-mask"])
        check(bits(pool) == set(POOL[uid]) and node.get("qcom,static-gpii-mask") ==
              (pack(">I", 1) if uid == 0 else None), "instance masks")
        check(node["interrupts"] == b"".join(pack(">III", 0, n, 4) for n in SPIS[uid]), "SPI")
        slots = [SPIS[uid].index(n-32) for n in IDS[uid]]
        check(slots == ([3, 4], [5], [1, 4])[uid] and set(slots) <= bits(pool), "projection")


def private(samples, merged, inputs, drivers):
    def source(folder, name, pin):
        raw = boot.read(folder, name)
        reject(lambda b: boot.source(b, pin), raw[:-1])
        return " ".join(boot.source(raw, pin).split())

    dma = source(inputs, "gpi.c", "4d931b63c20ddabbc0136d41cbb3bb2ded6db189")
    hdr = source(inputs, "msm_gpi.h", "d254c0355ebf8999b7b28013913cf8bb745d5c85")
    irq = source(drivers, "irq-gic-v3.c", "3de351e66ee844f8ac0f9d25be6f36cbd2ac2770")
    boot.sequence(irq, "case 0: /* SPI */", "*hwirq = fwspec->param[1] + 32;")
    boot.sequence(hdr, "STATIC_GPII_BMSK (0x2)", "STATIC_GPII_SHFT (0x1)")
    boot.sequence(dma, "static int gpi_find_avail_gpii(", "static_gpii ? gpi_dev->static_gpii_mask",
                  "rx_chan->seid == seid", "return gpii;", "tx_chan->seid == seid", "return gpii;",
                  "tx_chan->vc.chan.client_count || rx_chan->vc.chan.client_count", "continue;",
                  "return gpii;", "return -EIO;", "args->args[4] & STATIC_GPII_BMSK",
                  "gpi_find_avail_gpii(gpi_dev, seid, static_gpii)", "gpii_chan->vc.chan.client_count",
                  "return NULL;", "platform_get_irq(pdev, i);", "gpii->irq = ret;")
    raw = boot.read(inputs, "qcgpi8350.inf")
    check(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() ==
          "d688b2ba7c2274560ba34f98bddd854f71433072", "INF pin")
    check(r"ACPI\QCOM1A88" in interfaces.models(raw.decode("utf-16")), "ARM64 ID")
    reference(samples)
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        board(tree)
        for base in BASE:
            path = f"/soc/qcom,gpi-dma@{base:x}"
            for key in ("reg", "interrupt-parent", "interrupts", "qcom,gpii-mask",
                        "qcom,static-gpii-mask", "qcom,max-num-gpii"):
                reject(board, {**tree, path: {**tree[path], key: bytes(4)}})
    print("Three reference templates, four trees, 72 rejected variants. Assignment unknown.")


PINS = {
    "matrix.c": "dde72b55213c6f021d4e575233c3676edcb7c5b3d91826fa4f3508fd4e65b429",
    "gpii.c": "c3008284762ac11e7f89692f90072469a19135482544058b30a1fb24c55eaa78",
    "oracle": "8dead3aefd519734a6c4fda094a556a2c6f9d184256807545b292d3d7f3a067d",
    "ELF": "9798726c27f07153f417dc1bbf2ead3ae309e14469a80c80bf0a32de81828309",
    "COFF": "fa9444315eec95541e104299c55b40f56d9b25bcb22d213c63fc94e1be18f5b5",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("gpii.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/gpii", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("gpii.c", (work / "gpii.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 12406, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["gpii.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "gpii.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("profile < 1", "profile < 2", 1),
        ("profile < 1 || ", "", 1),
        ("profile > 3", "profile > 4", 1),
        ("direction > 1", "direction > 2", 1),
        ("0xffu", "0x7fu", 1),
        ("0x7eu", "0x7fu", 1),
        ("0x20u", "0x08u", 1),
        ("0x18u", "0x10u", 1),
        ("tx | rx", "tx & rx", 1),
        ("busy & ~pool", "busy & ~pool & 255u", 1),
        ("(same & ~busy) || ", "", 1),
        (" || (same & (same - 1u))", "", 1),
        ("same - 1u", "same + 1u", 1),
        ("direction ? rx : tx", "direction ? tx : rx", 1),
        ("return 3;", "return 2;", 1),
        ("same ? same :", "same ? pool :", 1),
        ("pool & ~busy", "pool | busy", 1),
        ("return 2;", "return 0;", 1),
        ("0u - choices", "0u + choices", 1),
        ("(first & seen) != 0", "(first & seen) == 0", 1),
    ]:
        with mutant(work / "gpii.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "gpii.c", "/Fogpii.obj"], work)
    obj = (work / "gpii.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "gpii.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "gpii.obj"], work)
    check(symbols.split() == ["venus_gpi_observation"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
