"""V06. Classify only pinned A660 revision evidence."""
import argparse
from hashlib import sha256
import platform
import re
from struct import pack
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import boot, ufs
from contracts.adreno import replay as graphics
from contracts.video.replay import reject
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

LEGACY = b"qcom,kgsl-3d0\0"
MODERN = b"qcom,adreno-660.1\0qcom,adreno\0"
PATCH = (bytes.fromhex("06060000"), bytes.fromhex("06060001"))


def generate(work):
    def values(data):
        return "{" + ",".join(map(str, data or b"\0")) + "}"

    def flips(data):
        for i in range(8 * len(data)):
            trial = bytearray(data)
            trial[i // 8] ^= 1 << (i % 8)
            yield bytes(trial)

    def variations(data):
        return [*flips(data), *(data[:i] for i in range(len(data))), data + b"\0"]

    rows = []
    accepted = {(LEGACY, PATCH[0]): 1, (LEGACY, PATCH[1]): 2, (MODERN, PATCH[1]): 2}
    for compat in (LEGACY, MODERN):
        for key in [compat, *variations(compat)]:
            for chip in PATCH:
                rows.append((key, chip))
        for chip in PATCH:
            rows.extend((compat, trial) for trial in variations(chip))
        rows.extend((compat, pack(">I", 0x06060000 + i)) for i in range(256))
    cases = ["{%s,%d,%s,%d,%d}," % (values(c), len(c), values(v), len(v), accepted.get((c, v), 0))
             for c, v in rows]
    print("Generated", len(rows), "revision cases")
    (work / "cases.inc").write_text(
        "static const uint8_t legacy[] = " + values(LEGACY) + ";\n"
        "static const uint8_t modern[] = " + values(MODERN) + ";\n"
        "static const uint8_t patch[] = " + values(PATCH[1]) + ";\n"
        "static const struct { uint8_t compat[32]; unsigned n; uint8_t id[5]; unsigned m;"
        " int expected; } cases[] = {\n" + "\n".join(cases) + "\n};\n")


PINS = {
    "adreno.c": "497dc81897d7da08505fef00e1948ac6f4f0d6b6",
    "adreno.h": "76d85bce8dfe784308ebba2db6128a7916ac3409",
    "adreno_a6xx_gmu.c": "52150a8cec244aea381509558dfbc7f60ea4aaf1",
    "adreno-gpulist.h": "7e02a2ab980367de347c066888489117bb7f2225",
    "adreno_device.c": "28f744f3caf7c59412aab06f912cd09a01e185ea",
    "a6xx_catalog.c": "44df6410bce17613702d7d04906469de4dd021b5",
    "adreno_gpu.h": "390fa6720d9b096f4fa7d1639645d453d43b153a",
}


def catalog(text):
    profiles = {}
    for name in ("a660", "a660v2", "a660_shima"):
        decl = text.split(" adreno_gpu_core_" + name + " = {", 1)[1].split("};", 1)[0]
        selector = re.search(r"DEFINE_ADRENO_REV\(ADRENO_REV_A660, 6, 6, 0, (\w+)\)", decl)
        check(selector and ".pdc_in_aop = true," in decl, "profile")
        profiles[name] = selector[1], "ADRENO_ACD" in decl, ".compatible =" in decl
    check(profiles == {"a660": ("0", False, False), "a660v2": ("ANY_ID", True, False),
                       "a660_shima": ("ANY_ID", False, True)}, "selectors")
    array = text.split("*adreno_gpulist[] = {", 1)[1].split("};", 1)[0]
    order = re.findall(r"&adreno_gpu_core_(a660\w*)\.base", array)
    check(order == list(profiles) and "qcom,kgsl-3d0" not in text, "lookup order")
    return [next(name for name in order if profiles[name][0] in ("ANY_ID", str(patch)))
            for patch in (0, 1)]


def linux(text):
    ids = re.findall(r"\.chip_ids = ADRENO_CHIP_IDS\(([^)]+)\),\s*"
                     r"\.family = ADRENO_6XX_GEN4,\s*\.revn = 660,", text)
    check(ids == ["0x06060001"], "Linux A660")
    return int(ids[0], 16).to_bytes(4, "big")


def board(tree):
    graphics.compare(tree)
    gpu = tree[graphics.GPU]
    check(gpu["compatible"] == LEGACY and "qcom,soc-hw-rev-efuse" not in gpu and
          all(p.split("/")[-1].split("@")[0] != "qcom,soc-hw-revisions" for p in tree),
          "revision source")
    chip = gpu["qcom,chipid"]
    check(chip in PATCH, "unknown revision")
    return chip


def private(samples, merged, dts, source):
    inputs = {k: boot.source(boot.read(source, k), v) for k, v in PINS.items()}
    table = inputs["adreno-gpulist.h"]
    check(catalog(table) == ["a660", "a660v2"], "selection")
    reject(catalog, table.replace("ADRENO_REV_A660, 6, 6, 0, 0", "ADRENO_REV_A660, 6, 6, 0, ANY_ID"))
    reject(catalog, table.replace("pdc_in_aop = true", "pdc_in_aop = false"))
    reject(catalog, table.replace("&adreno_gpu_core_a660.base", "&adreno_gpu_core_a660v2.base"))
    reject(catalog, table.replace("ADRENO_ACD", "UNKNOWN"))
    mainline = inputs["a6xx_catalog.c"]
    check(linux(mainline) == PATCH[1], "patch")
    reject(linux, mainline.replace("0x06060001", "0x06060000"))
    soc = boot.source(boot.read(dts, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    graphics.upstream(soc)
    strings = re.findall(r'"([^"]+)"', soc.splitlines()[2033])
    check(b"".join(s.encode() + b"\0" for s in strings) == MODERN, "compatible list")
    results = []
    for i in range(4):
        name = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        blob = verify(boot.read(samples if not i else merged, name),
                      ufs.PINS[name] if not i else boot.MERGED[i-1])
        tree, = ufs.forest(blob)
        results.append(board(tree))
        reject(board, {**tree, "/soc/qcom,soc-hw-revisions": {}})
        for key, value in [("qcom,chipid", b"\x06\x06\x00\x10"),
                           ("qcom,soc-hw-rev-efuse", bytes(12)), ("compatible", MODERN)]:
            reject(board, {**tree, graphics.GPU: {**tree[graphics.GPU], key: value}})
    check(results == [PATCH[1]] * 3 + [PATCH[0]], "input order")
    print("Seven code blobs, SM8350 include, patches 1/1/1/0, 21 rejection cases")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    generate(work)
    for name in ("revision.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/revision", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["revision.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "revision.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("m != 4", "m < 4", 1),
        ("m == 0", "m != 0", 1),
        ("i < n", "i + 1 < n", 2),
        ("n == sizeof legacy", "n >= sizeof legacy", 1),
        ("n == sizeof modern", "n == sizeof modern + 1", 1),
        ("id[0] != 6", "id[0] == 6", 2),
        ("id[1] != 6", "id[1] == 6", 2),
        ("id[2] != 0", "id[2] == 1", 2),
        ("id[3] > 1", "id[3] > 2", 2),
        ("current && id[3] == 0", "current && id[3] == 1", 2),
        ("1 + id[3]", "1", 2),
    ]:
        with mutant(work / "revision.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "90427617e36c34512842db607a8db547089eb4e0125f5205ac76733ca0e46f16")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "revision.c", "/Forevision.obj"], work)
    obj = (work / "revision.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "revision.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "revision.obj"], work)
    check(symbols.split() == ["venus_revision_compare"], "exports")
    verify(obj, "41daf2ddd425fa428f8cbe43aeabe214fb223e9b1a948e391f79481c4b5a0ffa")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=4, metavar=("SAMPLES", "MERGED", "DTS", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
