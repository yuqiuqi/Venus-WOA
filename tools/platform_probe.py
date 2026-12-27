"""Offline integration only. No installation, PE execution or persistent images."""
from contextlib import redirect_stdout
import sys
import platform
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import evidence, link_check
from .reverse_review import ROOT, mutant, run
from .ufs import check, verify

BUNDLE = "472ae189c2de0905baac49bb77a4da58b47b1a9478dd014fb8a714dc87f4daf4"
# Additional C helpers beyond the original eight.
EXTRA = {
    "nfc": ("venus_nfc_matches", ["N09"], "d715c2550547d3e020ba7822c4893644a287a0dbc4b1f40424a66b158ffb1206"),
    "buttons": ("venus_button_diff", ["A11"], "3d35cde9b32e80c25e2642ff8ff154553f0c1bcdeacef495b783add38f22ffe8"),
    "haptic": ("venus_haptic_diff", ["S07"], "0d8edd59c023ba7f2a4ce8b9a6b86cc758ba5450d7424fda33396319cc6c2116"),
    "gpi": ("venus_gpi_pair", ["A07", "A08", "V04", "S07", "S08"],
            "02a49bb9e2c6a29795d524c6d14b52dafa5d3891c2eb0f9e26f5c6f5f5cdcb1e"),
    "tm7": ("venus_tm7_slot", ["P06"], "8a5daec037563d5e748eaa3c458e0e3c3381e15d7c7d9fd36a6da92e704b751e"),
    "rtc": ("venus_efi_calendar", ["A10"], "4316ef17de8f6a1a1601bb7ab1c8e72e881963074723547d3d770aa3631c2dd5"),
    "pci_intx": ("venus_pci_intx", ["A05", "N01"],
                 "ea16d067dd58ff15118b717d63ba6f07ed695a64ad51900cf4e50b246d6aeb94"),
    "h4": ("venus_h4_prefix", ["N02"], "1a180a4661aa07f2e3f5b6e55f451d669a24787068c45cb53fc1845155d19af9"),
    "camera": ("venus_camera_diff", ["C01", "C02", "C03", "C04", "C05", "C06"],
               "d55afd0b39bffb7cf875dabb45346db55f7906b824d574755559b2d98d5f488d"),
    "gamut": ("venus_white_inside", ["V07"], "08b9a6552678c182ef167edf85e5eddbf6de8800dee2a1b4f47b67c2c13895d5"),
}


def scope():
    rows = {r["ID"]: dict(optional=r["ID"] == "P04", physical=r["Physical"], helpers=r["helpers"])
            for r in evidence.report()["features"]}
    for name, (_, features, _) in EXTRA.items():
        for key in features:
            rows[key]["helpers"].append(name)
    return rows


def bundle():
    digest = sha256()
    files = [*ROOT.glob("tools/*.c"), *ROOT.glob("tools/*.h"),
             ROOT / "tests/linux_start.S", ROOT / "tests/platform_client.c"]
    for path in sorted(files):
        name = path.relative_to(ROOT).as_posix()
        digest.update(name.encode() + b"\0" + bytes.fromhex(evidence.source_hash(name)))
    return digest.hexdigest()


def blocked(result, image):
    refs = (b"\n>>> referenced by usb_irq.obj:(venus_usb_irq_diff)" * 2 +
            b"\n>>> referenced by haptic.obj:(venus_haptic_diff)\n>>> referenced 1 more times")
    wanted = [b"lld-link: error: undefined symbol: " + name + refs for name in link_check.COOKIES]
    check(result.returncode == 1 and not image and not result.stdout and
          sorted(result.stderr.rstrip(b"\n").split(b"\n\n")) == sorted(wanted),
          "unexpected combined link outcome")
    return (b"\n\n".join(sorted(wanted, reverse=True)) + b"\n").decode("ascii")


def windows(work, pins):
    objects = []
    for name, digest in pins.items():
        obj = name + ".obj"
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", f"tools/{name}.c", "/Fo" + str(work / obj)])
        verify((work / obj).read_bytes(), digest)
        symbols = link_check.run(work, "llvm-nm", "--undefined-only", "--just-symbol-name", obj)
        expected = link_check.COOKIES if name in ("usb_irq", "haptic") else set()
        check(set(symbols.split()) == expected, "runtime symbols")
        objects.append(obj)
    exports = sorted(link_check.EXPORTS + [entry[0] for entry in EXTRA.values()])
    cmd = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
           "/timestamp:0", "/wx", "/noimplib", "/out:full.dll"]
    result = subprocess.run(cmd + ["/export:" + n for n in exports] + objects, cwd=work,
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    return blocked(result, (work / "full.dll").exists())


def architecture(data, machine):
    """Require the expected little-endian ELF64 executable target before launch."""
    check(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01" and
          int.from_bytes(data[16:18], "little") in (2, 3) and
          int.from_bytes(data[18:20], "little") == machine, "ELF architecture")


def linux(work, names):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x64 host")
    sources = [f"tools/{name}.c" for name in names]
    for path in sources + ["tests/platform_client.c", "tests/linux_start.S"]:
        target = work / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((ROOT / path).read_bytes())
    for name in names:
        path = f"tools/{name}.h"
        (work / path).write_bytes((ROOT / path).read_bytes())
    client = "tests/platform_client.c"

    def execute(rc):
        flags = ["-O2", "-std=c11", "-Wall", "-Wextra", "-Werror"]
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", *sources, client, "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=rc)
        run(["clang", "--target=aarch64-linux-gnu", *flags, "-ffreestanding", "-nostdlib",
             "-static", "-fuse-ld=lld", "-Wl,-e,_start", *sources, client, "tests/linux_start.S",
             "-o", "guest"], work)
        architecture((work / "guest").read_bytes(), 183)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256((work / "guest").read_bytes()).hexdigest()

    before = execute(0)
    for old, new, code in [("out.red != 2", "out.red != 0", 1),
                           ("--m.capacity", "++m.capacity", 2),
                           ("4294967295LL", "2147483647LL", 3),
                           ("4, 75) != 7", "4, 75) != 0", 4),
                           ("venus_finger(NULL, 8) != -1", "venus_finger(NULL, 8) != 0", 5),
                           ("stamp[3] = 1", "stamp[3] = 0", 6),
                           ("160, 1, 0) != -1", "160, 1, 0) != 0", 7),
                           ("event + 3, 1) != -2", "event + 3, 1) != -1", 8),
                           ("!= 536", "!= 0", 9),
                           ("triangle, 32) != 1", "triangle, 32) != 0", 10)]:
        with mutant(work / client, old, new):
            execute(code)
    check(before == execute(0), "restored guest")
    check(before == "3f790f8a0021a15c961dff935dc095321f4cc717f271cb1e6eeac309b9abf1d5", "guest drift")
    return before


def inventory():
    pins = {r["helper"]: r["arm64_coff"] for r in evidence.report()["helpers"]}
    pins.update({name: entry[2] for name, entry in EXTRA.items()})
    check(len(pins) == 18 and set(pins) == {p.stem for p in ROOT.glob("tools/*.c")}, "coverage")
    return pins


def main():
    check(bundle() == BUNDLE, "source inventory")
    rows = scope()
    pins = inventory()
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        diagnostic = windows(work, pins)
        with redirect_stdout(sys.stderr):
            guest = linux(work, pins)
    check(bundle() == BUNDLE, "source drift")
    print(json.dumps(dict(features=rows, bundle_sha256=BUNDLE, arm64_coff=pins, linux_arm64_elf=guest,
                          linux_x64="PASS", qemu_user="PASS", pe_link="BLOCKED",
                          diagnostic=diagnostic, wdk="NOT_ATTEMPTED", windows="NOT_RUN"),
                     sort_keys=True))


if __name__ == "__main__":
    main()
