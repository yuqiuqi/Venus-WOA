"""Passive source comparison and synthetic memory-accounting model."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from itertools import product

from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run, require as check
from validation.map_windows.replay import silent

from validation.preboot.audit import inventory

DIR = ROOT/"validation/bootreturn"
PIN = "60cf5a92a37454f072419da8947a98845d98894266f15e97a5b8570f641ab425"
MARKERS = {
    "pkg": {87: "Andromeda.dsc.inc", 88: "Frontpage.dsc.inc"},
    "dsc": {27: "PcdPrePiProduceMemoryTypeInformationHob|TRUE",
            65: "PcdResetOnMemoryTypeInformationChange|FALSE",
            70: "PcdEmuVariableNvModeEnable|TRUE", 269: "UefiBootManagerLib|",
            282: "PlatformBootManagerLib|", 554: "VariableRuntimeDxe.inf"},
    "front": {98: "DeviceBootManagerLib|", 127: "MsNVBootReasonLib|"},
    "fdf": {146: "BdsDxe.inf", 161: "VariableRuntimeDxe.inf"},
    "bds": {418: "EfiBootManagerBoot (", 420: "PlatformBootManagerProcessBootCompletion",
            1102: "EFI_BOOT_NEXT_VARIABLE_NAME", 1117: "EfiBootManagerVariableToLoadOption",
            1119: "EfiBootManagerBoot (", 1120: "PlatformBootManagerProcessBootCompletion"},
    "bmInf": {33: "BmMisc.c", 35: "BmBoot.c"},
    "boot": {1950: "BootCurrent", 1952: "EFI_VARIABLE_RUNTIME_ACCESS",
             1978: "BmRepairAllControllers", 1988: "BmSetMemoryTypeInformationVariable",
             2032: "LoadImage", 2050: "EFI_ERROR", 2088: "return;",
             2160: "StartImage", 2202: "BootCurrent"},
    "misc": {218: "BOOT_IN_RECOVERY_MODE", 227: "BOOT_WITH_DEFAULT_SETTINGS",
             236: "EFI_BUFFER_TOO_SMALL", 258: "GetFirstGuidHob", 306: "Current >> 1",
             308: "Current >> 2", 310: "Current > Previous", 314: "Next < 4",
             320: "GetMinimumAllocation", 350: "!MemoryTypeInformationVariableExists",
             354: "EFI_VARIABLE_NON_VOLATILE", 367: "PcdResetOnMemoryTypeInformationChange"},
    "pinf": {30: "MsPlatform.c", 43: "DeviceBootManagerLib"},
    "ms": {118: "DeviceBootManagerProcessBootCompletion", 160: "EfiBootManagerBoot"},
    "devinf": {20: "DeviceBootManagerLib.c", 52: "MsNVBootReasonLib"},
    "device": {831: "SetVariable", 843: "ResetSystem", 864: "MsBootNext",
               886: "SetRebootReason", 887: "RebootToFrontPage", 890: "SetRebootReason"},
    "oinf": {24: "MsNVBootReasonLib.c"},
    "reason": {83: "SetVariable", 86: "EFI_VARIABLE_NON_VOLATILE"},
    "volinf": {38: "VariableDxe.c", 40: "VariableNonVolatile.c"},
    "nv": {62: "PcdEmuVariableNvStoreReserved", 63: "AllocateRuntimePool",
           87: "FullyInitializeStore", 304: "PcdEmuVariableNvModeEnable"},
    "dx": {586: "PcdEmuVariableNvModeEnable", 601: "VariableWriteServiceInitializeDxe"},
}


def private(src, preboot):
    index = boot.read(DIR, "sources.tsv")
    check(sha256(index).hexdigest() == PIN, "source index")
    pins = {key: blob for key, _, _, blob, _ in
            (line.split("\t") for line in index.decode().splitlines()[1:])}
    common = {k: inventory()[k] for k in ("dsc", "front", "fdf", "pkg")}
    check(len(pins) == 13 and set(pins) | set(common) == set(MARKERS), "coverage")
    for name, anchors in MARKERS.items():
        directory, blob = (src, pins[name]) if name in pins else (preboot, common[name])
        data = boot.read(directory, name)
        lines = boot.source(data, blob).splitlines()
        try:
            boot.source(data[:-1], blob)
        except ValueError as error:
            check("Git blob mismatch" in str(error), "wrong failure")
        else:
            raise RuntimeError("truncation accepted")
        for i, token in anchors.items():
            check(token in lines[i-1], f"{name} line {i}")
    print("Private source blobs", len(MARKERS), "anchors", sum(map(len, MARKERS.values())))


def expected(old, used, floor, mode):
    if max(old, used, floor) > 2**24 or mode > 4:
        return 0
    if mode == 4:
        return 16 << 32
    scale = used > old or (mode == 3 and 2*old > 3*used)
    pages = 5*used//4 if scale else old
    pages = max(floor, 4 if pages else 0, pages)
    changed = pages != old
    request = mode in (1, 2, 3) or changed
    flags = 1 + 2*changed + 4*request + 8*(mode == 2)
    return flags*2**32 + pages


def examples(work):
    limits = (0, 1, 3, 4, 11, 2**24, 2**24+1, 2**32-1)
    inputs = set(product(range(16), range(16), (0, 1, 3, 4, 9), range(5)))
    inputs.update(product(limits, limits, limits, (0, 1, 2, 3, 4, 5, 2**32-1)))
    rows = ["{%du,%du,%du,%du,%dULL},\n" % (*v, expected(*v)) for v in sorted(inputs)]
    data = ("static const struct sample { unsigned previous, current, minimum, scenario; "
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
    for name in ("pages.c", "test_pages.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_pages.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "pages.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "pages.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("mode > 4", "mode > 5", 42),
        ("mode == 4", "mode == 3", 41),
        ("old > limit", "old >= limit", 41),
        ("used > limit", "used > limit + 1", 42),
        ("floor > limit", "floor > limit + 1", 42),
        ("old > used + used / 2", "old >= used + used / 2", 41),
        ("used > old", "used >= old", 41),
        ("used / 4", "used / 3", 41),
        ("next && next < 4", "next < 4", 41),
        ("next < floor", "next > floor", 41),
        ("mode || changed", "mode && changed", 41),
        ("mode == 2", "mode == 1", 41),
    ]:
        with mutant(work/"pages.c", old, new):
            test(code)
    check((work/"pages.c").read_bytes() == boot.read(DIR, "pages.c"), "source")
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "pages.c", "/Founit.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "unit.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_page_effect\n" in info
          and "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "unit.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=2)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if args.private:
            private(*args.private)
        examples(work)
        exercise(work)
