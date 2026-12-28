"""Check a narrow thermal namespace profile without evaluating firmware AML."""
import argparse
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from platform_checks.zones import replay as zones
from tools import boot, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

DIR = ROOT/"validation/targets"
PINS = {
    "MSKN": "6e25fe8f17aece5808020dd39ad52e04c4f67488d8cf5296ab25c9e8b5573ccd",
    "MBS2": "7e162ac655ac3d126576ae10b89010ab32ab16c7c00823bfaa7aecd5e706602b",
    "WLTM": "7e3294a116006ae0d3c572989e294ba146132ea4c6facc867b2b479d74f96498",
    "PCI6": "d1d1f4dcad3d3415543ebd0d9a57db5e1d42ff7a0b4a833b6949f89a45e6d9d8",
    "SBTD": "99b32cb067df35e6dc2f3427f3c595dc1c72692a89d79252bd2dc11b5a018165",
    "IPC0": "3c008121bf2897103744a4248fd32a7786e0e4de6f3ca1120db1b3606cc003c9",
}


def models(path, pin, pairs):
    raw = boot.read(path.parent, path.name)
    check(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == pin, "INF identity")
    text = " ".join(raw.decode("utf-16").split())
    boot.sequence(text, "[Standard.NTARM64.10.0...16299]",
                  *(model + ", ACPI\\" + hid for model, hid in pairs))


def private(samples, sources, mdm, manager):
    zones.private(samples, sources)
    lib = boot.source(boot.read(sources, "lib"), "1c35cb5f33b599592a1e23e788e0735bdcc96192")
    check("'P', 'R', 'P', '6'" not in lib, "direct PRP6 signature")
    raw = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    check(raw[410:420] == b"\x08PRP6\x0c" + b"\xff"*4, "initial PRP6")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        asl = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", asl, flags=re.S).split())
    devices = {}
    for name, pin in PINS.items():
        body = interfaces.block(clean, "Device", name)
        verify(body.encode(), pin)
        devices[name] = body
    for name, hid in (("MBS2", "QCOM05BC"), ("MSKN", "QCOM05BE")):
        boot.sequence(devices[name], hid, "Method (_STA", '"MTP08350"', "PLST == One",
                      '"QRD08350"', "PLST == One", '"CDP08350"', "PLST == Zero",
                      "Return (Zero)", "Return (0x0F)")
    boot.sequence(devices["WLTM"], "QCOM1AD5", "QCOMFFE0", "_DEP", "PCI6", "SBTD", "IPC0")
    boot.sequence(devices["PCI6"], "Method (_STA", "PRP6 == One", "Return (0x0F)", "Return (Zero)")
    check("QCOM1AE5" in devices["SBTD"] and "GLNK" in devices["IPC0"], "secondary links")
    models(mdm, "4f45703c3c062382394c50bbfade0249634471bd",
           [("ThermalMDM_MBS2", "QCOM05BC"), ("ThermalMDM_MSKN", "QCOM05BE")])
    models(manager, "8f9285a0c77c2d463b1d8eb84509c026a27a2b5c",
           [("SUBSYSTHERMALMGR_Device", k) for k in ("QCOMFFE0", "QCOM1AE5")])
    print("Six device blocks and four INF model references")


def cases(work):
    source = verify(boot.read(DIR, "targets.asl"),
                    "a6da537563be4be4b2944c9dd5e8b183f757e93e306d9a43128f88b3792aa2a8")
    (work/"targets.asl").write_bytes(source)
    run(["iasl", "targets.asl"], work)
    verify(boot.read(work, "targets.aml"),
           "7ca6b867e23c45eb23d2d23dcaa37ebb6e9921d7002c3fa92daf8d18d910cb06")
    flags = {2: 6, 18: 2, 13: 0, 29: 0, 14: 4, 30: 0, 15: 5, 31: 1}
    types = (0, 1, 2, 3, 4, 257, 258, 260, 0xffffffff)
    names = {"MTP08350": [14, 2, 14, 14, 14, 14, 14, 14, 14],
             "QRD08350": [14, 2, 15, 14, 13, 14, 14, 14, 14]}
    rows = []
    for name, port in product(names, (0, 1, 257, 0xffffffff)):
        cmd = ";".join(f'execute BITS "{name}" 0x{v:X} 0x{port:X}' for v in types)
        report = run(["acpiexec", "-b", cmd, "targets.aml"], work)
        masks = [int(v, 16) for v in re.findall(r"\[Integer\] = ([0-9A-Fa-f]+)", report)]
        check(masks == [v + 16*(port == 1) for v in names[name]] and
              "ACPI: No outstanding allocations" in report, "synthetic status")
        for value, mask in zip(types, masks, strict=True):
            valid = tuple(15*((mask >> i) & 1) for i in range(5))
            tests = list(product((0, 15), repeat=5))
            for i, fault in product(range(5), (1, 7, 14, 16, 256, 271, 0xffffffff)):
                tests.append(valid[:i] + (fault,) + valid[i+1:])
            for row in tests:
                rows.append('{"%s",%du,%du,{%s},%d},\n' % (name, value, port,
                            ",".join(map(str, row)), flags[mask] if row == valid else -1))
    data = ("static const struct { char name[9]; uint32_t type,port,status[5]; "
            "int expected; } rows[] = {\n" + "".join(rows) + "};\n").encode()
    (work/"cases.inc").write_bytes(data)
    verify(data, "9ffb307cd0109f016dfbe458e55eaddfd902b7596f4194283e1eb9a441d317e8")
    print("rows", len(rows), sha256(data).hexdigest())


def exercise(work):
    for name in ("targets.c", "test_targets.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"zones.c").write_bytes(boot.read(ROOT/"platform_checks/zones", "zones.c"))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_targets.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "targets.c", "zones.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "targets.c", "zones.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count != 5", "count > 5", 1),
        ("count != 5", "count < 5", 1),
        ("plst == 1", "(uint8_t)plst == 1", 2),
        ("prp6 == 1", "(uint8_t)prp6 == 1", 2),
        ("status[2] !=", "status[3] !=", 2),
        ("status[3] !=", "status[2] !=", 2),
        ("status[4] !=", "(uint8_t)status[4] !=", 2),
        ("zone == -2", "zone == 59", 2),
        ("if (status[1])", "if (1)", 2),
        ("flags |= 2", "flags = 0", 2),
        ("flags |= 4", "flags = 4", 2),
    ]:
        with mutant(work/"targets.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "targets.c", "/Fotargets.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "targets.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_thermal_targets" in info and
          info.count("IMAGE_SYM_UNDEFINED") == 1 and "Name: venus_zone_pair" in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "targets.obj")).hexdigest())
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "zones.c", "/Fozones.obj"], work)
    run(["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
         "/timestamp:0", "/wx", "/noimplib", "/export:venus_zone_pair",
         "/export:venus_thermal_targets", "/out:check.dll", "targets.obj", "zones.obj"], work)
    from validation.links.replay import exports
    exports(run(["llvm-readobj", "--file-headers", "--coff-exports", "--coff-imports",
                 "check.dll"], work), ["venus_zone_pair", "venus_thermal_targets"])
    print("ARM64 no-entry PE", sha256(boot.read(work, "check.dll")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        cases(Path(tmp))
        if args.private:
            private(*args.private)
        exercise(Path(tmp))
