"""A02. Offline EPSS resource identity and synthetic LUT field comparison."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, cpu, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

NODE = "/soc/qcom,cpufreq-hw"
GIC = "/soc/interrupt-controller@17a00000"
DOMAINS = (0, 0, 0, 0, 1, 1, 1, 2)
REG = (0x18591000, 4096, 0x18592000, 4096, 0x18593000, 4096)
IRQ = (0, 30, 4, 0, 31, 4, 0, 19, 4)


def board(tree):
    refs = ufs.index(tree)
    parent, = cells(tree["/"]["interrupt-parent"])
    gic, node = tree[GIC], tree[NODE]
    check(refs.get(parent) == GIC and gic["compatible"] == b"arm,gic-v3\0" and
          cells(gic["#interrupt-cells"]) == (3,) and gic["interrupt-controller"] == b"" and
          all("interrupt-parent" not in tree[k] and "interrupt-map" not in tree[k]
              for k in ("/soc", NODE)) and "interrupts-extended" not in node, "GIC")
    check(node["compatible"] == b"qcom,cpufreq-hw-epss\0" and
          cells(node["reg"]) == REG and cells(node["interrupts"]) == IRQ and
          cells(node["#freq-domain-cells"]) == (2,) and cells(node["qcom,lut-row-size"]) == (4,),
          "provider")
    check({k for k in tree if re.fullmatch("/cpus/cpu@[^/]+", k)} ==
          {f"/cpus/cpu@{i*256:x}" for i in range(8)}, "processors")
    for uid, expected in enumerate(DOMAINS):
        child = tree[f"/cpus/cpu@{uid*256:x}"]
        handle, index, limit = cells(child["qcom,freq-domain"])
        check(refs.get(handle) == NODE and (index, limit) == (expected, 4) and
              cells(child["reg"]) == (0, uid*256), "processor domain")


def generic(text):
    for uid, domain in enumerate(DOMAINS):
        block = text.split(f"cpu{uid}: cpu@{uid*256:x} {{")
        check(len(block) == 2 and f"qcom,freq-domain = <&cpufreq_hw {domain}>;" in
              block[1].split("};")[0], "generic CPU")
    pieces = text.split("cpufreq_hw: cpufreq@18591000 {")
    check(len(pieces) == 2, "generic provider")
    node = pieces[1].split("};")[0]
    check('"qcom,sm8350-cpufreq-epss", "qcom,cpufreq-epss"' in node and
          "#freq-domain-cells = <1>;" in node and
          tuple(map(int, re.findall(r"GIC_SPI (\d+) IRQ_TYPE_LEVEL_HIGH", node))) == IRQ[1::3]
          and tuple(int(x, 16) for x in re.findall(r"0x[0-9a-f]+", node)) == REG, "generic resources")


def declarations(text):
    cpu.namespace(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    check('Device (PEP0) { Name (_HID, "QCOM1A17")' in clean and
          'Method (CTPM, 0, NotSerialized) { Name (CTPN, Package (0x02) { "CORE_TOPOLOGY", '
          '0x08 }) Return (CTPN) } Name (DCVS, Zero) Method (PGDS, 0, NotSerialized) '
          '{ Return (DCVS) }' in clean and "_CPC" not in clean, "PEP markers")


def private(samples, merged, source):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        name = "venus-dsdt.aml"
        (work / "ref.aml").write_bytes(verify(boot.read(samples, name), ufs.PINS[name]))
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    declarations(text)
    for token in ("QCOM1A17", "CORE_TOPOLOGY", "ACPI0007", "DCVS, Zero"):
        reject(declarations, text.replace(token, "unknown"))
    dts = boot.source(boot.read(source, "sm8350.dtsi"), "fc4ce9d4977e811c993291a3b5c8ed477b69c75e")
    generic(dts)
    for token in ("GIC_SPI 19", "0x18592000", "&cpufreq_hw 2", "#freq-domain-cells"):
        reject(generic, dts.replace(token, "unknown"))
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        blob = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(blob, digest))
        board(tree)
        faults = [(NODE, key, b"") for key in ("reg", "interrupts", "compatible",
                                              "#freq-domain-cells", "qcom,lut-row-size")]
        faults.append((NODE, "interrupts-extended", b""))
        for uid, domain in enumerate(DOMAINS):
            path = f"/cpus/cpu@{uid*256:x}"
            key = "qcom,freq-domain"
            raw = tree[path][key]
            faults.extend([(path, key, raw[:-4]), (path, key, raw[:-4] + pack(">I", 3)),
                           (path, key, raw[:4] + pack(">II", domain ^ 1, 4)),
                           (path, key, tree[GIC]["phandle"] + raw[4:]),
                           (path, "reg", pack(">II", 0, (uid ^ 1)*256))])
        for path, key, bad in faults:
            reject(board, {**tree, path: {**tree[path], key: bad}})
    print("Four trees, reference DSDT and generic DTS, 192 negatives")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("epss.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/epss", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["epss.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "epss.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("uid >= 8", "uid > 8", 1),
        ("size != 40", "size < 40", 1),
        ("size != 40", "size > 40", 1),
        ("uid >= 8", "uid == 9", 1),
        ("provider == 0", "provider == 17", 2),
        ("provider == UINT32_MAX", "provider == 17", 2),
        ("uid < 4", "uid < 5", 2),
        ("uid < 7", "uid < 6", 2),
        ("cell(p) != 0", "cell(p) == 3", 3),
        ("cell(p + 8) != provider", "cell(p + 8) == 17", 2),
        ("cell(p + 12) != index", "cell(p + 12) == 17", 3),
        ("limit != 4", "limit == 17", 3),
        ("cell(p + 20) !=", "cell(p + 20) <", 3),
        ("cell(p + 24) != 4096", "cell(p + 24) < 4096", 3),
        ("cell(p + 28) != 0", "cell(p + 28) == 3", 3),
        ("cell(p + 32) != spi", "cell(p + 32) < spi", 3),
        ("cell(p + 36) != 4", "cell(p + 36) < 4", 3),
        ("word >> 16", "word >> 15", 4),
        ("& 7u", "& 15u", 4),
        ("!= limit", "== limit", 2),
    ]:
        with mutant(work / "epss.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "fc74fbe79effcda4fac5332792c56cc2d19b068fd5f3761abae47972fecaaf77")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "epss.c", "/Foepss.obj"], work)
    obj = (work / "epss.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "epss.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "epss.obj"], work)
    check(symbols.split() == ["venus_epss_compare"], "exports")
    verify(obj, "1c64b793f9f8c8856fbc73bb64f8cd7170454a9669151f07018e3bb13fb10a9e")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=3, metavar=("SAMPLES", "MERGED", "SOURCE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
