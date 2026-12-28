"""Detached root visibility. No bus discovery, device calls or firmware execution."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import boot, interfaces, pci_intx, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

DIR = ROOT/"validation/roots"


def declarations(clean):
    check(clean.count('EisaId ("PNP0A08")') == 7, "root count")
    for i, value in enumerate(("Zero", "One", "0x02", "0x03", "0x04", "0x05", "0x06")):
        dev = interfaces.block(clean, "Device", f"PCI{i}")
        check(clean.count(f"Name (PRP{i}, 0xFFFFFFFF)") == 1, "initializer")
        boot.sequence(dev, r"\_SB.PEP0", r"\_SB.QPPX", 'EisaId ("PNP0A08")',
                      f"Name (_UID, {value})", f"Name (_SEG, {value})", "Name (_BBN, Zero)",
                      "Method (_STA, 0, NotSerialized)",
                      f"If ((PRP{i} == One)) {{ Return (0x0F) }} Else {{ Return (Zero) }}")
        check((r"\_SB.WWAN" in dev.split("Name (_HID")[0]) == (i == 4), "WWAN dependency")
    qppx = interfaces.block(clean, "Device", "QPPX")
    check(qppx.count("Method (_HPE,") == 1, "notification method")
    body = qppx.split("Method (_HPE,")[1].split(" Name (GWLE,")[0]
    verify(body.encode(), "d4f946c672927e18bf7c7ea1169d326420901696c50b6b99b3abe1ab5d713641")


def private(samples, merged, sources, extra):
    routes = pci_intx.private(samples, merged, sources)
    check(all(pci_intx.oracle(d, parent, pin) == result for d, parent, pin, result in routes),
          "legacy interrupt comparison")
    for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, pin))
        check(sorted(k for k, p in tree.items() if b"qcom,pci-msm" in
                     p.get("compatible", b"").split(b"\0")) ==
              ["/soc/qcom,pcie@1c00000", "/soc/qcom,pcie@1c08000"], "DT profile")
    raw = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    declarations(clean)
    for marker in [*(f"PRP{i} == One" for i in range(7)), "PRP0 = One", "PRP1 = One"]:
        try:
            declarations(clean.replace(marker, "unknown"))
        except ValueError:
            continue
        raise AssertionError(marker)
    pins = {"DXE.inc": "c5ca2366612be3f302ce60b4939935037f8a7614",
            "DXE.dsc.inc": "0a55b183adda42ec5ad0be518b5a74a70fd89ec5",
            "APRIORI.inc": "fcc37907a5a8ff82c60c897c13bb32a83deda6e9",
            "FDT.inc": "fa983683d9fecaa73b87d88eb424ada2b1f75a17"}
    for file, blob in pins.items():
        src = boot.source(boot.read(extra, file), blob)
        if file == "FDT.inc":
            check("/DeviceTreeBlob/Linux/linux-$(FDT)" in src, "Linux tree selector")
        else:
            check("XhciPciEmulationDxe.inf" in src and "PciHostBridgeDxe" not in src, file)
    check("PciBusDxe.inf" in boot.read(sources, "fdf").decode("utf-8-sig"), "bus driver")
    print("7 reference roots, 2 Android comparison domains, 9 rejected changes, firmware UNKNOWN")


def cases(work):
    source = verify(boot.read(DIR, "roots.asl"),
                    "6fb7e95f28cd0736fab2723909dd9a1b33d47dbec929ce002dafd1c3cee11372")
    (work/"roots.asl").write_bytes(source)
    run(["iasl", "roots.asl"], work)
    verify(boot.read(work, "roots.aml"),
           "9eb28862f7448a1050768ffa494c76ac04e50b5525941f83e356d0ac1992a207")
    values = (0, 1, 2, 15, 257, 0xffffffff)
    result = run(["acpiexec", "-b", ";".join(f"execute SHOW 0x{x:X}" for x in values),
                  "roots.aml"], work)
    observed = [int(v, 16) for v in re.findall(r"\[Integer\] = ([0-9A-Fa-f]+)", result)]
    check(observed == [0, 15, 0, 0, 0, 0] and "ACPI: No outstanding allocations" in result, "AML")
    probes = ["{%du,%du,%d}," % (prp, status, status == answer)
              for prp, answer in zip(values, observed, strict=True)
              for status in (0, 1, 7, 14, 15, 16, 256, 271, 0xffffffff)]
    views = []
    for states in product(range(3), repeat=7):
        missing, present = [sum(1 << i for i, s in enumerate(states) if s == n) for n in (0, 2)]
        views.append("{{%s},%d,%d}," % (",".join(map(str, states)), missing, present))
    data = ("static const struct { uint32_t prp,status; int valid; } probes[] = {\n" +
            "\n".join(probes) + "};\nstatic const int expected_dt[] = {" +
            ",".join(str(mask ^ 1) for mask in range(128)) + "};\n"
            "static const struct { unsigned states[7],missing,present; } views[] = {\n" +
            "\n".join(views) + "};\n").encode()
    (work/"cases.inc").write_bytes(data)
    print("views", len(views)*128, sha256(data).hexdigest())



def exercise(work):
    for name in ("roots.h", "roots.c", "test_roots.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_roots.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "roots.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "roots.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count != 7", "count != 7 || count == 7", 1),
        ("segment >= 7", "segment > 7", 2),
        ("r->firmware > 2", "(uint8_t)r->firmware > 2", 2),
        ("if (seen & bit)", "if (0 && (seen & bit))", 2),
        ("r->prp == 1", "(uint8_t)r->prp == 1", 3),
        ("r->status !=", "(uint8_t)r->status !=", 3),
        ("r->firmware == 2", "r->firmware == 1", 4),
        ("<< 8", "<< 9", 4),
        ("<< 16", "<< 15", 1),
        ("r->segment == 0", "r->segment == 1", 1),
    ]:
        with mutant(work/"roots.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "roots.c", "/Foroots.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "roots.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_root_view" in info and
          "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "roots.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        cases(Path(tmp))
        if args.private:
            private(*args.private)
        exercise(Path(tmp))
