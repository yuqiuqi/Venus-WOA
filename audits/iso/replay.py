"""Passive USB audio interval and packet-count evidence. Never prepares transfers."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify

AUDIO = "/soc/usb_audio_qmi_dev"
SMMU = "/soc/apps-smmu@15000000"
CORE = "/soc/ssusb@a600000/dwc3@a600000"
BLOBS = {
    "usb_audio_qmi_svc.c": "b7ff300b9f96881a8e637ef3bb4366657a26c4b4",
    "pcm.c": "ced652699deb0c62c25d9b61f21403f7e16cfacb",
    "helper.c": "3ecf459bd3e938f8e8b944deb9335320fee52afe",
    "stream.c": "f40961c7c673c063093af26a1b832fe2bf6ccdd4",
    "transfer-data-to-isochronous-endpoints.md": "601d40eab61ca083759522a9a34845ba2a7cefca",
    "LICENSE": "e056e7c3ec54533985dfb3a4c6ef70dab8ca2e42",
    "LICENSE-CODE": "b17b032a43088ac7f3d2f3e34a2431c778a95e6f",
}


def profile(tree):
    refs = ufs.index(tree)
    for path in ("/", "/soc", CORE.rpartition("/")[0], CORE, SMMU, AUDIO):
        check(tree[path].get("status") in (None, b"okay\0", b"ok\0"), "status")
    core = tree[CORE]
    check(core["compatible"] == b"snps,dwc3\0" and core["dr_mode"] == b"otg\0"
          and core["maximum-speed"] == b"high-speed\0", "primary")
    audio = tree[AUDIO]
    check(audio["compatible"] == b"qcom,usb-audio-qmi-dev\0"
          and audio["qcom,iommu-dma"] == b"disabled\0", "audio")
    check(cells(audio["qcom,usb-audio-stream-id"]) == (15,), "stream")
    check(cells(audio["qcom,usb-audio-intr-num"]) == (2,), "interrupter")
    provider, sid, flags = cells(audio["iommus"])
    check(refs.get(provider) == SMMU and tree[SMMU]["compatible"] == b"qcom,qsmmu-v500\0"
          and cells(tree[SMMU]["#iommu-cells"]) == (2,) and (sid, flags) == (0x180f, 0), "IOMMU")


def private(samples, merged, sources):
    for name, blob in BLOBS.items():
        boot.source(boot.read(sources, name), blob)
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        profile(tree)
        for path, key, value, reason in [
            (AUDIO, "status", b"disabled\0", "status"),
            (CORE, "maximum-speed", b"super-speed\0", "primary"),
            (AUDIO, "qcom,iommu-dma", b"okay\0", "audio"),
            (AUDIO, "qcom,usb-audio-stream-id", pack(">I", 0x180f), "stream"),
            (AUDIO, "qcom,usb-audio-intr-num", pack(">I", 165), "interrupter"),
            (AUDIO, "iommus", tree[SMMU]["phandle"] + pack(">II", 15, 0), "IOMMU"),
        ]:
            try:
                profile({**tree, path: {**tree[path], key: value}})
            except ValueError as exc:
                check(str(exc) == reason, "unexpected fault")
            else:
                raise ValueError("missed fault")
    print("seven source pins, four DT profiles, 24 tree faults rejected")


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("iso.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/iso", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["iso.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "iso.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("high > 1", "high > 2", 1),
        ("raw > 16", "raw > 17", 1),
        ("pipe > 16", "pipe > 17", 1),
        ("us % base || ", "", 3),
        ("!multiple || ", "", 7),
        ("multiple > 32768", "multiple >= 32768", 3),
        ("(multiple & (multiple - 1))", "(multiple & 0U)", 2),
        ("high ? raw - 1 : 0", "raw - 1", 2),
        ("4U : 1U", "3U : 1U", 3),
        ("pipe - 1", "pipe", 2),
        ("packets && ", "", 4),
        ("1024U", "1021U", 4),
        ("255U", "256U", 4),
        ("4 - pipe", "5 - pipe", 2),
    ]:
        with mutant(work / "iso.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "81a14e0ad5acd2760fb046d3b7ed4d4e5b81c48429b64e9c9a1d137ce3a85f3e")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "iso.c", "/Foiso.obj"], work)
    obj = (work / "iso.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "iso.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "iso.obj"], work)
    check(symbols.split() == ["venus_iso_evidence"], "exports")
    verify(obj, "5c9d94d6e224073f8a0a3ffd7d3650a2889c315c4e8aa9235ebb0a69818d5cbe")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("SAMPLES", "MERGED", "SOURCES"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
