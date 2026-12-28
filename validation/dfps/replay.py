"""Compare synthetic DFPS metadata only. No clock settings or live inputs."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from tempfile import TemporaryDirectory

from tools import boot, reservation, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from validation.display import replay as display

BASE = "validation/dfps/"
SOURCES = {
    "dsi_phy.c": "254a4bb978f97b4c8b6bfd141f6cd904431f66e7",
    "dsi_pll.c": "ce5d1cf3e2456a6142aab191fc9d17519fa51e50",
    "dsi_pll.h": "386fe6a93101236b8f0ca5998824ddc389a5ab69",
    "dsi_pll_5nm.c": "7bd2046d54084368eda4d4ff9a954bfd3be549b4",
    "Makefile": "d83751cf56043d26a96f77c80792abae3fd5bc78"
}


def private(samples, merged, sec, fb, kernel):
    probes = display.private(samples, merged, sec, fb)
    s = {n: boot.source(boot.read(kernel, n), pin) for n, pin in SOURCES.items()}
    boot.sequence(s["Makefile"], "CONFIG_DRM_MSM_DSI", "dsi/dsi_phy.o",
                  "dsi/dsi_pll.o", "dsi/dsi_pll_5nm.o")
    boot.sequence(s["dsi_phy.c"], '"qcom,dsi-phy-v4.2"', "dsi_pll_init(pdev, &dsi_phy->pll)")
    boot.sequence(s["dsi_pll.h"], "DFPS_MAX_NUM_OF_FRAME_RATES 16", "struct dfps_pll_codes {",
                  "uint32_t pll_codes_1;", "uint32_t pll_codes_2;", "uint32_t pll_codes_3;",
                  "struct dfps_codes_info {", "uint32_t is_valid;", "uint32_t clk_rate;",
                  "struct dfps_pll_codes pll_codes;", "struct dfps_info {", "uint32_t vco_rate_cnt;",
                  "struct dfps_codes_info codes_dfps[DFPS_MAX_NUM_OF_FRAME_RATES];")
    boot.sequence(s["dsi_pll.c"], '"memory-region", 0', "of_get_address(pnode, 0",
                  "memcpy_fromio(pll_res->dfps, trim_codes, sizeof(struct dfps_info))",
                  "dsi_pll_free_bootmem(offsets[0], offsets[1])", '"pll-label"', '"dsi_pll_5nm"',
                  '"cell-index"', '"qcom,dsi-pll-in-trusted-vm"', "dsi_pll_clock_register(pdev, pll_res)",
                  "if (!(pll_res->index))", "dsi_pll_parse_dfps(pdev, pll_res);")
    boot.sequence(" ".join(s["dsi_pll_5nm.c"].split()), "dsi_pll_read_stored_trim_codes(",
                  "i < pll_res->dfps->vco_rate_cnt", "vco_clk_rate != codes_info->clk_rate &&",
                  "codes_info->is_valid) continue;", "found = true;", "break;",
                  "shadow_vco_5nm_set_rate(", "dsi_pll_read_stored_trim_codes(rsc, rate)")
    for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, pin))
        node = tree["/soc/qcom,mdss_dsi_phy0@ae94900"]
        check(node["compatible"] == b"qcom,dsi-phy-v4.2\0" and
              node["pll-label"] == b"dsi_pll_5nm\0" and ufs.cells(node["cell-index"]) == (0,) and
              "qcom,dsi-pll-in-trusted-vm" not in node, "PHY0 profile")
        _, (base, size) = reservation.compare(data, probes[1])
        check(size >= 324 and display.oracle(display.MODE, base, 324) == 4, "DFPS span")
        overlap = [max(0, min(a+n, base+324) - max(a, base)) for a, n in probes]
        check(overlap == [0, 324, 0], "frame, whole, cursor")
        print(i, hex(base), hex(base+324), overlap)


def oracle(raw, query):
    count, = unpack_from("<I", raw)
    if count > 16:
        return -1
    pairs = [unpack_from("<II", raw, 4+20*i) for i in range(count)]
    exact = [i for i, (_, rate) in enumerate(pairs) if rate == query]
    zero = [i for i, (flag, _) in enumerate(pairs) if flag == 0]
    first = min(exact+zero, default=None)
    return (int(not exact) + 2*(len(exact) > 1) + 4*bool(zero) +
            8*any(flag > 1 for flag, _ in pairs) +
            16*(first is not None and first not in exact) + 32*(first in zero))


def cases():
    rng = Random(152)

    def record(rows):
        data = pack("<I", len(rows))
        for flag, rate in rows:
            data += pack("<II", flag, rate) + rng.randbytes(12)
        return data + rng.randbytes(324-len(data))

    yield record([(1, 7)]), 7
    for n in range(4):
        for rows in product(list(product([0, 1, 2], [7, 8])), repeat=n):
            yield record(rows), 7
    for count in [*range(256), 256, 65536, 1 << 24, 0xffffffff]:
        yield pack("<I", count)+rng.randbytes(320), 7
    for i in range(16):
        rows = [(1, 3)]*16
        rows[i] = (1, 0xfedcba98)
        yield record(rows), 0xfedcba98
        yield record(rows), 0x1fedcba98
    for _ in range(512):
        query = rng.getrandbits(32)
        rows = [(rng.choice([0, 1, rng.getrandbits(32)]), rng.choice([query, rng.getrandbits(32)]))
                for _ in range(rng.randrange(17))]
        yield record(rows), query
        yield record(rows), query
        yield record(rows[::-1]), query
    yield bytes(324), 0


def exercise(work):
    for name in ("test_dfps.c", "dfps.h", "dfps.c"):
        (work/name).write_bytes(boot.read(ROOT/BASE, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    rows = []
    for raw, rate in cases():
        rows.append("{0,{%s},%dULL,%d},\n" % (",".join(map(str, raw)), rate, oracle(raw, rate)))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    print("cases", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_dfps.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "dfps.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "dfps.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("length != 324", "length < 324", 2),
        ("length != 324", "length > 324", 2),
        ("count > 16", "count >= 16", 3),
        ("word(copy)", "copy[0]", 3),
        ("20 * i", "16 * i", 3),
        ("entry + 4", "entry + 8", 3),
        ("== query", "== (uint32_t)query", 3),
        ("flag > 1", "flag >= 1", 3),
        ("exact || !flag", "exact && !flag", 3),
        ("seen = 1", "seen = 0", 3),
        ("matches > 1", "matches > 2", 3),
        ("mask |= 32", "mask = 32", 3),
    ]:
        with mutant(work/"dfps.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", "dfps.c", "/Fodfps.obj"], work)
    obj = boot.read(work, "dfps.obj")
    verify(obj, "db0d1b995d075249f47019cbb3ab39c7857b76be7e26f48111692e5ef3013b12")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "dfps.obj"], work).split() == ["venus_dfps_diff"] and
          not run(nm+["--undefined-only", "dfps.obj"], work).split(), "symbols")
    print("ARM64 COFF", sha256(obj).hexdigest())


    run(["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
         "/timestamp:0", "/wx", "/noimplib", "/export:venus_dfps_diff",
         "/out:check.dll", "dfps.obj"], work)
    image = verify(boot.read(work, "check.dll"),
                   "2968828f40e885a8ee7c04dd596995e922e60b9b08af729a5a7305c3b4f638a3")
    info = run(["llvm-readobj", "--file-headers", "--coff-exports", "--coff-imports",
                "check.dll"], work)
    lines = [line.strip() for line in info.splitlines()]
    for line in ("Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)", "AddressOfEntryPoint: 0x0",
                 "ImportTableRVA: 0x0", "ImportTableSize: 0x0", "DelayImportDescriptorRVA: 0x0",
                 "DelayImportDescriptorSize: 0x0", "Export {", "Name: venus_dfps_diff"):
        check(lines.count(line) == 1, "PE profile")
    print("Single helper no-entry ARM64 PE", sha256(image).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=5)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
