"""Classify detached storage stream declarations. No device or ACPI operations."""
import argparse
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from random import Random
import re
from tempfile import TemporaryDirectory

from tools import boot, storage, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from validation.gicc.replay import fields

BASE = "validation/routes/"
KEYS = [(1, 0x81030000), (1, 0x81030001), (2, 0x86030000), (2, 0x86030001)]
BUILTIN = [0x4a0, 0xe0, 0x4e0, 0xc0]
SILICIUM = [0x4e0, 0xe0, 0x4a0, 0xc0]
DIRECT = [(1, 0xe0, 0), (2, 0x4a0, 0)]


def routes(outputs):
    return [(*key, 0, value, 48, 0) for key, value in zip(KEYS, outputs, strict=True)]


def oracle(rows, streams):
    if sorted(r[:2] for r in rows) != KEYS or len({r[3] for r in rows}) != 4:
        return -1
    if not 1 <= len(streams) <= 128 or any(label not in (1, 2, 3) or max(sid, mask) > 65535
                                           for label, sid, mask in streams):
        return -1
    result = 0
    for k, (_, _, count, output, ref, flags) in enumerate(sorted(rows)):
        if count or flags or ref != 48 or output > 65535:
            return -1
        labels = [label for label, sid, mask in streams if storage.matches(sid, mask, output)]
        result += 16**k * (4 if len(labels) > 1 else sum(labels))
    return result


def named(text):
    body = text.split("Raw Table Data:", 1)[0]
    data = fields("\n".join(line for line in body.splitlines() if " Padding :" not in line))
    check(data[36, 4, "Node Count"] == 16 and data[40, 4, "Node Offset"] == 48, "directory")
    check(data[48, 1, "Type"] == 3 and data[64, 8, "Base Address"] == 0x15000000, "parent")
    rows = []
    at = 48
    for _ in range(16):
        size = data[at+1, 2, "Length"]
        check(size >= 16 and at+size <= 5503, "node extent")
        if at in (4435, 4536):
            owner, label = (2, "SDC2") if at == 4435 else (1, "UFS0")
            pattern = rf'^\[{at+29:X}h {at+29} 00Ah\]\s+Device Name : "\\_SB\.{label}"$'
            check(re.search(pattern, body, re.M) and data[at, 1, "Type"] == 1, "name")
            start = data[at+12, 4, "Mapping Offset"]
            check(data[at+8, 4, "Mapping Count"] == 2 and start == 61 and start+40 == size, "extent")
            keys = ("Input base", "ID Count", "Output Base", "Output Reference", "Flags (decoded below)")
            for pos in (at+start, at+start+20):
                rows.append((owner, *(data[pos+4*j, 4, key] for j, key in enumerate(keys))))
        at += size
    check(at == data[4, 4, "Table Length"] == 5503 and sorted(rows) == routes(SILICIUM), "routes")
    return rows


def private(samples, merged, refs):
    pins = {"venus.dsc": "b5d25f131bd556a6fbdb9accb91b05e19440a376",
            "venus.fdf": "d1ed98d0aee35853767ca408761cc72ca31fdbd8",
            "AcpiTables.inf": "466aa50ec48f3de3c3a4c11a47aa5d6a12862e09",
            "IORT.dsl": "c65f8f37aefab0f62b634fa0b7e9904d1b4b6c5b",
            "sm8350.dtsi": "37a2aba0d4cae0421c8ddc09d70373836dac8b33"}
    texts = {k: boot.source(boot.read(refs, k), pin) for k, pin in pins.items()}
    for k in ("venus.dsc", "venus.fdf"):
        check("venus/AcpiTables.inf" in texts[k], "package")
    entries = texts["AcpiTables.inf"].split("[Binaries]")[1].split()
    check(entries == ["ASL|"+x+".aml" for x in
                      ("DSDT", "Common/SSDT", "Lahaina/APIC", "Lahaina/FACP", "Lahaina/GTDT")], "list")
    for marker, value in (("ufs_mem_hc: ufshc@1d84000", "0xe0"), ("sdhc_2: mmc@8804000", "0x4a0")):
        block = texts["sm8350.dtsi"].split(marker)[1].split("};")[0]
        check("iommus = <&apps_smmu "+value+" 0x0>;" in block, "SoC tuple")
    alternate = named(texts["IORT.dsl"])
    print("Venus INF omits IORT. Installed mapping UNKNOWN")
    for index, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = verify(boot.read(merged, f"m{index-1}.dtb") if index else
                      boot.read(samples, "venus-android.dtb"), digest)
        storage.inspect_tree(data, (0x1d84000, 0x1c000, 297), BUILTIN, [])
        tree, = ufs.forest(data)
        handles = ufs.index(tree)
        streams = []
        for path, props in tree.items():
            if "iommus" in props and not path.startswith("/__"):
                label = {storage.HOST: 1, "/soc/sdhci@8804000": 2}.get(path, 3)
                for provider, pair in ufs.resolve(tree, handles, "iommus", props["iommus"]):
                    if provider == storage.PROVIDER:
                        streams.append((label, *pair))
        check(len(streams) == 90, "tuple count")
        for mapping, expected in ((routes(BUILTIN), 0x12), (alternate, 0x210)):
            check(oracle(mapping, streams) == expected, "pinned comparison")
            yield mapping, streams
        print(index, "90 tuples, 0012 vs 0210")


def synthetic():
    for outputs in permutations(BUILTIN):
        for order in permutations(routes(outputs)):
            yield order, DIRECT
    base = routes(BUILTIN)
    for i in range(4):
        for j in range(6):
            for value in [0, 1, 2, 3, 47, 49, 65536, 0xffffffff, *base[(i+1)%4]]:
                changed = [list(row) for row in base]
                changed[i][j] = value
                yield list(map(tuple, changed)), DIRECT
    for i in range(3):
        for value in [0, 4, 65536, 0xffffffff]:
            stream = [3, 0, 65535]
            stream[i] = value
            yield base, [*DIRECT, (1, 0, 65535), tuple(stream)]
    yield base, [(2, 0, 65535)] * 128
    yield base, [(1, 0xe0, 0)] * 2
    rng = Random(148)
    for _ in range(512):
        outputs = rng.sample(range(65536), 4)
        streams = [(rng.randrange(1, 4), rng.choice(outputs), rng.randrange(65536))
                   for _ in range(rng.randrange(1, 9))]
        yield routes(outputs), streams


def exercise(work, vectors):
    for sub in (BASE, "tools"):
        (work/sub).mkdir(parents=True)
    for name in ("audit.c", "audit.h", "test_audit.c"):
        (work/BASE/name).write_bytes(boot.read(ROOT/BASE, name))
    for name, pin in [("storage.h", "e2a4f4cb8aaae8a3b6d1f11d06e3c4cfc29b68c4ceb80ae6c5d18754df212ad4"),
                      ("storage.c", "88e5a2583dd9dabfeea5feada08bde2992a1b44eea73b3eaabf7e97835f9ca0c")]:
        (work/"tools"/name).write_bytes(verify(boot.read(ROOT/"tools", name), pin))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))

    def array(rows):
        return "{"+",".join("{"+",".join(str(i)+"u" for i in row)+"}" for row in rows)+"}"

    lines = ["{%s,%s,%d,%d},\n" % (array(r), array(s), len(s), oracle(r, s)) for r, s in vectors]
    data = "".join(lines).encode()
    (work/BASE/"cases.inc").write_bytes(data)
    print("cases", len(lines), sha256(data).hexdigest())
    source = BASE+"audit.c"
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", BASE+"test_audit.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "tools/storage.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "tools/storage.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("n > 128", "n > 129", 2),
        ("total != 4", "total > 4", 2),
        ("n > 128", "n >= 128", 3),
        ("component != 2", "component != 3", 3),
        ("r->count ||", "r->count > 1 ||", 3),
        ("reference != 48", "reference > 48", 3),
        ("|| r->flags", "|| r->flags > 1", 3),
        ("r->input != base+1", "r->input != base+2", 3),
        ("seen |= 1u", "seen |= 0u", 3),
        ("routes[j].output == r->output", "routes[j].input == r->input", 3),
        ("label > 3", "label > 4", 3),
        ("s->id, s->mask", "s->id, 0", 3),
        ("match < 0", "match == 2", 3),
        ("hit ? 4", "hit ? hit", 3),
        ("4*slot", "3*slot", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", source, "/Foaudit.obj"], work)
    obj = boot.read(work, "audit.obj")
    verify(obj, "c33e314be44384a0e712944867e05d8f7e3c7b986510e57505d264ee6ffa4c20")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "audit.obj"], work).split() == ["venus_route_hits"] and
          run(nm+["--undefined-only", "audit.obj"], work).split() == ["venus_mask_match"], "symbols")
    print("ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    vectors = list(synthetic())
    if args.private:
        vectors.extend(private(*args.private))
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), vectors)
