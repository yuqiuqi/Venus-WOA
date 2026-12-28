"""Compare watchdog and AOP interrupt domains. No device I/O."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from struct import pack

from tools import boot, touch, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check
from validation.map_windows.replay import silent

from validation.preboot.audit import inventory

DIR = ROOT/"validation/watch"
WDT = "/soc/qcom,wdt@17c10000"
QMP = "/soc/qcom,qmp-aop@c300000"
IPCC = "/soc/qcom,ipcc@408000"
GIC = "/soc/interrupt-controller@17a00000"


def paths(tree, reference):
    refs = ufs.index(tree)
    soc = tree["/soc"]
    w, q, ip, g = (tree[k] for k in (WDT, QMP, IPCC, GIC))
    for k in ("/", "/soc", WDT, QMP, IPCC, GIC):
        check(not {"interrupt-map", "interrupts-extended"} & tree[k].keys(), "indirect")
        if k != WDT:
            check("status" not in tree[k], "unexpected status")
    check(all("interrupt-parent" not in tree[k] for k in ("/soc", WDT, IPCC))
          and all("#interrupt-cells" not in tree[k] for k in ("/", "/soc"))
          and touch.target(refs, tree["/"]["interrupt-parent"]) == GIC
          and touch.target(refs, q["interrupt-parent"]) == IPCC, "parents")
    for provider, name in ((g, b"arm,gic-v3\0"), (ip, b"qcom,ipcc\0")):
        check(provider["compatible"] == name and provider["interrupt-controller"] == b""
              and ufs.cells(provider["#interrupt-cells"]) == (3,), "provider")
    check(w["compatible"] == b"qcom,msm-watchdog\0" and w["reg-names"] == b"wdt-base\0"
          and q["compatible"] == b"qcom,qmp-mbox\0"
          and w.get("status") == (b"disabled\0" if reference else None), "devices")
    for k, width in (("/", 2), ("/soc", 1)):
        for prop in ("#address-cells", "#size-cells"):
            check(ufs.cells(tree[k][prop]) == (width,), "width")
    check(ufs.cells(soc["ranges"]) == (0, 0, 0, 0xffffffff)
          and ufs.cells(w["reg"]) == (0x17c10000, 0x1000), "window")
    check([ufs.cells(node["interrupts"]) for node in (w, q, ip)] ==
          [(0, 0, 4), (0, 0, 1), (0, 229, 4)], "interrupt declarations")
    return [(1, w["interrupts"]), (2, q["interrupts"]), (1, ip["interrupts"])]


def source_sense(kernel):
    # One-based anchors identify a manually reviewed path in immutable text.
    pins = {
        "qcom_soc_wdt.c": ("1814d4e8d5b15d5c2de720a2bde23892c00761b0",
                           {93: '"wdt-base"', 105: "qcom_wdt_register", 116: '"qcom,msm-watchdog"'}),
        "qcom_wdt_core.c": ("85e9715422ffb29a38466f67afc79be055f615f1",
                            {841: "devm_request_irq", 843: "IRQF_TRIGGER_RISING",
                             908: "platform_get_irq(pdev, 0)"}),
        "qcom_ipcc.c": ("821132dfe4d29ccbed44d628612611caaf86ec1b",
                        {70: "IPCC_CLIENT_ID_SHIFT", 172: "qcom_ipcc_get_packed_id"}),
        "irq-gic-v3.c": ("b3056dd1b3ae3c02bc1655b4a0b5a0938d2f9fe1",
                         {1362: "case 0:", 1363: "param[1] + 32"}),
        "interrupt.h": ("2ccad949658b86265730c12d4df28f933983c800", {30: "IRQF_TRIGGER_RISING"}),
        "irq.h": ("9e3d183e138191fe5227cb5ffc5ff52d81036b15", {17: "IRQ_TYPE_LEVEL_HIGH"}),
    }
    rows = {}
    for name, (blob, anchors) in pins.items():
        rows[name] = boot.source(boot.read(kernel, name), blob).splitlines()
        check(all(key in rows[name][i-1] for i, key in anchors.items()), name)
    return int(rows["interrupt.h"][29].split()[2], 0), int(rows["irq.h"][16].split()[2], 0)


def private(samples, merged, src, kernel):
    requested, level = source_sense(kernel)
    check((requested, level) == (1, 4), "trigger definitions")
    mem = boot.source(boot.read(src, "mem"), inventory()["mem"])
    check(" ".join(mem.splitlines()[82].split()) ==
          '{"APSS_HM", 0x17800000, 0x00D99000, AddDev, MMAP_IO, UNCACHEABLE, MmIO, NS_DEVICE},',
          "reference MMIO")
    name = "venus-android.dtb"
    blobs = [ufs.verify(boot.read(samples, name), ufs.PINS[name])]
    blobs.extend(ufs.verify(boot.read(merged, f"m{i}.dtb"), pin)
                 for i, pin in enumerate(boot.MERGED))
    for i, data in enumerate(blobs):
        tree, = ufs.forest(data)
        check(paths(tree, i == 0) == observed(), "route inputs")
        sense = ufs.cells(tree[WDT]["interrupts"])[2]
        check(sense == level and sense != requested, "watchdog trigger discrepancy")
        for path, key, value in [
            (WDT, "interrupt-parent", tree[IPCC]["phandle"]),
            (IPCC, "interrupt-parent", tree[IPCC]["phandle"]),
            (QMP, "interrupt-parent", tree[GIC]["phandle"]),
            (WDT, "status", b"ok\0"),
            (WDT, "reg", tree[IPCC]["reg"]),
            (WDT, "interrupts", tree[QMP]["interrupts"]),
            (QMP, "interrupts", tree[WDT]["interrupts"]),
            (IPCC, "interrupts", tree[WDT]["interrupts"]),
            ("/soc", "ranges", bytes(16)),
            ("/soc", "interrupt-map", b""),
            (WDT, "interrupts-extended", b""),
            (GIC, "#interrupt-cells", pack(">I", 4)),
        ]:
            try:
                paths({**tree, path: {**tree[path], key: value}}, i == 0)
            except RuntimeError:
                continue
            raise RuntimeError("accepted altered path")
    print("Private: four static trees, 48 rejected faults, APSS_HM declaration, DT 4 vs driver 1")


def observed():
    return [(1, pack(">III", 0, 0, 4)), (2, pack(">III", 0, 0, 1)),
            (1, pack(">III", 0, 229, 4))]


def expected(domain, raw):
    a, b, sense = ufs.cells(raw)
    if sense not in (1, 4):
        return 0
    if domain == 1 and a == 0 and b in range(988):
        ident = b+32
    elif domain == 2 and max(a, b) <= 65535 and (a, b) != (65535, 65535):
        ident = 65536*a+b
    else:
        return 0
    return int.from_bytes(bytes([domain, sense])+ident.to_bytes(4, "big"), "big")


def examples(work):
    pairs = set(observed())
    for domain, raw in observed():
        for bit in range(96):
            pairs.add((domain, (int.from_bytes(raw, "big") ^ (1 << bit)).to_bytes(12, "big")))
    for d in (0, 1, 2, 3, 0xffffffff):
        for a in (0, 1, 65534, 65535, 65536, 0xffffffff):
            for b in (0, 1, 987, 988, 65534, 65535, 65536, 0xffffffff):
                for f in (0, 1, 2, 4, 8, 0x101):
                    pairs.add((d, pack(">III", a, b, f)))
    rows = ["{%du,{%s},%dULL},\n" % (d, ",".join(map(str, raw)), expected(d, raw))
            for d, raw in sorted(pairs)]
    data = ("static const struct { unsigned domain; unsigned char raw[12]; "
            "unsigned long long expected; } cases[] = {\n"+"".join(rows)+"};\n").encode()
    (work/"vectors.h").write_bytes(data)
    print("cases", len(rows), "header", sha256(data).hexdigest())


def exercise(work):
    for status, reason in [(1, "reserved status"), (41, "unexpected test diagnostic")]:
        probe = "import sys; print('diagnostic', file=sys.stderr); sys.exit(%d)" % status
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("route.c", "test_route.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_route.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "route.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "route.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("n != 12", "n < 12", 43),
        ("sense != 4", "sense != 8", 41),
        ("a || b > 987", "b > 987", 42),
        ("b > 987", "b > 988", 42),
        ("b + 32", "b + 16", 41),
        ("a > 65535", "a > 65536", 42),
        ("b > 65535", "b > 65536", 42),
        ("a << 16", "a << 15", 41),
        ("id == 0xffffffffu", "id == 0", 41),
        ("id == 0xffffffffu", "0", 42),
        ("domain << 40", "domain << 39", 41),
    ]:
        with mutant(work/"route.c", old, new):
            test(code)
    check((work/"route.c").read_bytes() == boot.read(DIR, "route.c"), "source")
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "route.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_route\n" in info
          and "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if args.private:
            private(*args.private)
        examples(work)
        exercise(work)
