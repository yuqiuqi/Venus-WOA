"""A06 and audio. Read-only ActiveBoth exception comparison."""
import argparse
from hashlib import sha256
import json
import platform
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import ufs, boot, interfaces
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify, cells
from contracts.gpio.replay import classify


GUID = "4f248f40-d5e2-499f-834c-27758ea1cd3f"
ROOT_PIN = "/soc/pinctrl@f000000/"
PCIE = "/soc/qcom,pcie@1c08000"
CAM = "/soc/qcom,cci1/qcom,cam-sensor3"
EEP = "/soc/qcom,cci1/qcom,eeprom3"


def consumers(tree):
    refs = ufs.index(tree)
    expected = {
        ROOT_PIN + "pcie1/pcie1_perst_default": (97, "gpio", {PCIE}),
        ROOT_PIN + "pcie1/pcie1_clkreq_default": (98, "pcie1_clkreqn", {PCIE}),
        ROOT_PIN + "cam_sensor_active_rst2": (106, "gpio", {CAM, EEP}),
        ROOT_PIN + "cam_sensor_suspend_rst2": (106, "gpio", {CAM, EEP}),
    }
    for path, (pin, function, users) in expected.items():
        mux = tree[path + "/mux"]
        check(mux["pins"] == f"gpio{pin}\0".encode() and
              mux["function"] == function.encode() + b"\0", "mux")
        state = "pinctrl-1" if "suspend" in path else "pinctrl-0"
        for user in users:
            check(tree[user]["status"] == (b"disabled\0" if user == PCIE else b"ok\0"), "status")
            handles = cells(tree[user][state])
            check(sum(refs.get(h) == path for h in handles) == 1, "consumer")


def declarations(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    controller = interfaces.block(clean, "Device", "GIO0")
    boot.sequence(controller, "Method (_DSM, 4,", f'ToUUID ("{GUID}")',
                  "_T_0 = Arg2", "_T_0 == Zero", "Return (Buffer (One) { 0x03 })",
                  "_T_0 == One", "Return (Package (0x01) { 0x0140 })")
    node = clean
    for name in ("ADSP", "ADCM", "AUCD"):
        node = interfaces.block(node, "Device", name)
    method = node.split("Method (CHLD,")[0]
    boot.sequence(method, "Method (_STA,", "Return (0x0F)", "Method (_CRS,",
                  "GpioInt (Edge, ActiveBoth, ExclusiveAndWake, PullDown, 0x0000,",
                  r'"\\_SB.GIO0", 0x00, ResourceConsumer, , ) { 0x0140 }', "Return (RBUF)")
    check(method.count("GpioIo (") == 5 and method.count("GpioInt (") == 1, "descriptor count")
    pins = re.findall(r'GpioIo \([^)]*?"\\\\_SB\.GIO0", 0x00, ResourceConsumer, , \) '
                      r'\{ (0x[0-9A-F]+) \}', method)
    check([int(pin, 16) for pin in pins] == [106, 178, 179, 97, 98], "audio list")
    active = re.findall(r'GpioInt \(Edge, ActiveBoth, [^)]*?"\\\\_SB\.GIO0", 0x00, '
                        r'ResourceConsumer, , \) \{ (0x[0-9A-F]+) \}', clean)
    check(sorted(int(pin, 16) for pin in active) == [92, 112, 320], "active set")


def reject(function, value):
    try:
        function(value)
    except ValueError:
        return
    raise ValueError("accepted mutation")


def private(samples, merged, docs):
    spec = boot.source(boot.read(docs, "gpio-controller-device-specific-method---dsm-.md"),
                       "87f63713b74c3d1ff6a46122590e4785172190bd")
    boot.sequence(spec, "assumes that ActiveBoth pins are asserted logic low", GUID.upper(),
                  "## Function 1", "_DSM_REVISION_ID     0", "POLARITY_FUNCTION_INDEX  1",
                  "controller-relative pin number", "logic high", "0xffff is ignored")
    aml = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    raw = classify(aml)
    check(len(raw) == 63 and raw.count((0, 0, 320, 0)) == 1, "pin count")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    declarations(text)
    gio = interfaces.block(text, "Device", "GIO0")
    mutated = text.replace(gio, gio.replace("0x0140", "0x0040", 1), 1)
    reject(declarations, mutated)
    for before, after in [(GUID, GUID[::-1]), ("0x0140", "0x0040"),
                          ("ExclusiveAndWake", "Shared"), ("ActiveBoth", "ActiveHigh"),
                          ("0x006A", "0x006B")]:
        reject(declarations, text.replace(before, after))
    for i in range(4):
        name = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        blob = verify(boot.read(samples if not i else merged, name),
                      ufs.PINS[name] if not i else boot.MERGED[i-1])
        tree, = ufs.forest(blob)
        consumers(tree)
        for user, key, value in [(PCIE, "status", b"okay\0"), (CAM, "pinctrl-0", b""),
                                 (EEP, "pinctrl-1", b""),
                                 (ROOT_PIN + "cam_sensor_active_rst2/mux", "pins", b"gpio97\0")]:
            reject(consumers, {**tree, user: {**tree[user], key: value}})
    print(json.dumps(dict(audio_io=[106, 178, 179, 97, 98], active_both=[92, 112, 320],
                          exception=320, physical_mapping="UNKNOWN", rejected=22), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("polarity.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "contracts/polarity", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["polarity.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "polarity.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("mask != 3", "(mask & 3) != 3", 4),
        ("mask != 3", "(uint8_t)mask != 3", 5),
        ("revision != 0", "revision > 1", 5),
        ("pin >= 65535", "pin > 65535", 2),
        ("count > 255", "count > 256", 6),
        ("count > 255", "count >= 255", 3),
        ("package[i] > 65535", "package[i] >= 65535", 1),
        ("package[i] > 65535", "(uint32_t)package[i] > 65535", 2),
        ("package[i] == pin", "(uint8_t)package[i] == pin", 1),
        ("listed = 1;", "return 1;", 2),
        ("i = 0", "i = 1", 3),
        ("i < count", "i + 1 < count", 1),
        ("int listed = 0", "int listed = 1", 1),
    ]:
        with mutant(work / "polarity.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "843a729582ca1baa0c02fbbfa89dc8ef06c74652af97f409e2f9aeee15b3aca6")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "polarity.c", "/Fopolarity.obj"], work)
    obj = (work / "polarity.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "polarity.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "polarity.obj"], work)
    check(symbols.split() == ["venus_active_both"], "exports")
    verify(obj, "17284e9a52503b927dcd42e739e61dba57c74a01bc1bad20079295c01ef7957d")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "DOCS"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
