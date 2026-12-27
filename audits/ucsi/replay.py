"""Passive partner notification classification. No USB or GLINK access."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

from audits.accessory.replay import resources
from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

GLINK = "/soc/qcom,pmic_glink"
UCSI = GLINK + "/qcom,ucsi"
USB = "/soc/ssusb@a600000"
PORT = "/port/endpoint"
BLOBS = {
    "ucsi_glink.h": "891ba957bb7b07eb9a57fe1edc2b9ce0f0e63f16",
    "ucsi_glink.c": "13a1b73dd156295bc02048a550531af81e6c4db4",
    "ucsi.h": "b391496072e40f428e22242dff91170a3db6b02c",
    "fsa4480-i2c.c": "8de987b2f0872d687503a8823d1ca0e4015eb9cc",
    "scripts_gki_generate_defconfig.sh": "04f4dff18e6e372beed9f3d967180b7fad33281e",
    "scripts_gki_fragment_allyesconfig.sh": "27dc067bf9a68bf08943aa59f83b29b164352f34",
    "arch_arm64_configs_vendor_lahaina_GKI.config": "64855bd6a2cfd0aec7e265c5097ba0950c256e6c",
    "arch_arm64_configs_vendor_lahaina_QGKI.config": "30c58111354df151cb9487a4d88290e2d710f209",
    "drivers_soc_qcom_Kconfig": "5697641d9bc4fc7316dfe098fb768cbedcd79f88",
    "drivers_usb_typec_ucsi_Kconfig": "b7209769068f937a302e39058fc7d8c38c0795c9",
}


def topology(tree):
    refs = ufs.index(tree)
    for node, expected in [(GLINK, b"qcom,pmic-glink"), (UCSI, b"qcom,ucsi-glink"),
                           (USB, b"qcom,dwc-usb3-msm")]:
        check(tree[node]["compatible"] == expected + b"\0", "type")
    for local, remote in [(USB, UCSI), (UCSI, USB)]:
        endpoint = local + PORT
        handle, = ufs.cells(tree[endpoint]["remote-endpoint"])
        check(refs.get(handle) == remote + PORT, "endpoint")
        while endpoint:
            check(tree[endpoint].get("status") in (None, b"okay\0", b"ok\0"), "status")
            endpoint = endpoint.rpartition("/")[0]


def private(samples, merged, sources):
    for name, blob in BLOBS.items():
        boot.source(boot.read(sources, name), blob)
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        resources(tree)
        topology(tree)
        for path, key, value, reason in [
            (GLINK, "status", b"disabled\0", "status"),
            (UCSI, "compatible", b"mock\0", "type"),
            (USB + PORT, "remote-endpoint", tree[USB + PORT]["phandle"], "endpoint"),
            (UCSI + PORT, "remote-endpoint", tree[UCSI + PORT]["phandle"], "endpoint"),
        ]:
            try:
                topology({**tree, path: {**tree[path], key: value}})
            except ValueError as error:
                check(str(error) == reason, "wrong failure")
            else:
                raise ValueError("missed topology fault")
    print("ten source pins, four reciprocal endpoint pairs, sixteen tree faults rejected")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("ucsi.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/ucsi", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["ucsi.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "ucsi.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("len != 9", "len < 9", 2),
        ("pending > 1", "pending > 2", 2),
        ("prior_audio > 1", "prior_audio > 2", 2),
        ("!pending || ", "", 3),
        ("offset != 16", "offset != 17", 3),
        ("offset > 39", "offset > 40", 3),
        ("data[1] & 8", "data[1] & 0x40", 3),
        ("data[1] & 8", "data[1] & 9", 4),
        ("data[3] >> 5", "data[3] >> 4", 3),
        ("kind <= 4", "kind < 4", 5),
        ("summary |= 64", "summary |= 0", 5),
        ("0x20", "0x40", 5),
        ("0x40)", "0x80)", 5),
        ("kind != 5 && ", "", 5),
        ("!= prior_audio", "== prior_audio", 3),
    ]:
        with mutant(work / "ucsi.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "daf9b1ad51dea91ccec24987a4102af56f07fb4fde6b57c0ed29959b5d5f9a41")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "ucsi.c", "/Foucsi.obj"], work)
    obj = (work / "ucsi.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "ucsi.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "ucsi.obj"], work)
    check(symbols.split() == ["venus_ucsi_classify"], "exports")
    verify(obj, "a4aad41c0c6922d6750969f0ff474fabbccd1f6a827a32c8d79b19b4a598f673")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
