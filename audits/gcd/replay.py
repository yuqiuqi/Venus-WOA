"""Source-pinned DXE add-space evidence. No UEFI execution."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import platform
import re
from tempfile import TemporaryDirectory

from audits.handoff import replay as pre
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

PINS = {
    "PrePiLib.inf": "090bfe888f521729b0977fb8e41344894f749cae",
    "PrePiLib.c": "f50efc738c6503573bad7570f5c3d5a7654de182",
    "DxeMain.inf": "d3358e864b7c20487a95270465807b3f9239c2e0",
    "DxeMain.c": "f2ef03669657fc47b38f4d137a38720c9e37b8e9",
    "Gcd.c": "00545bef3f0dc09fdac9a8845dc4a68fd98b1e29",
    "PiHob.h": "52382658aaf59898969d4749ae295f5e32e8ae88"
}


def attributes(header, pi, gcd):
    values = {k: int(v, 16) for k, v in re.findall(
        r"^#define (EFI_RESOURCE_ATTRIBUTE_\w+)\s+(0x[\da-fA-F]+)", pi, re.M)}

    def combine(text, name):
        flat = re.sub(r"\\\r?\n", " ", text)
        expr, = re.findall("^#define " + name + r"\s+(.+)$", flat, re.M)
        result = 0
        for term in expr.strip().strip("()").split("|"):
            result |= values[term.strip()]
        return result

    caps = combine(header, "SYSTEM_MEMORY_RESOURCE_ATTR_CAPABILITIES")
    mask = combine(gcd, "MEMORY_ATTRIBUTE_MASK")
    tested = combine(gcd, "TESTED_MEMORY_ATTRIBUTES")
    check(caps == 0x703c07 and caps & mask == tested == 7, "tested memory")
    return caps


def pairs(entries):
    rows = [region for _, region, mode, resource, kind in entries
            if (mode, resource, kind) == ("AddMem", "SYS_MEM", "Conv")]
    hits = []
    for index, first in enumerate(rows):
        for second in rows[index+1:]:
            if pre.intersect(first, second):
                hits.append((first, second))
    check(hits == [((0x80600000, 0x80700000), (0x80600000, 0x80760000)),
                   ((0xe4e00000, 0x141a00000), (0x140000000, 0x280000000))], "order")
    return [(a[1], b[1]) for a, b in hits]


def private(source, board, extra, core):
    text, stack = pre.trace(source, board, extra)
    x = {k: boot.source(boot.read(core, k), v) for k, v in PINS.items()}
    header, main = (boot.source(boot.read(extra, k), pre.PINS[k])
                    for k in ("PlatformMemoryMapLib.h", "PrePi.c"))
    seq = boot.sequence
    # pre.trace verified the boot manifest and inputs. Verify these reads again.
    seq(boot.source(boot.read(source, "and"), "0e8e222947b46f1f2205aef66aa020ba0a9e9021"),
        "PrePiLib|EmbeddedPkg/Library/PrePiLib/PrePiLib.inf", "MdeModulePkg/Core/Dxe/DxeMain.inf")
    seq(boot.source(boot.read(source, "fdf"), "476569dd5244e11464b21d220220a30950d298dc"),
        "MdeModulePkg/Core/Dxe/DxeMain.inf")
    seq(main, "BuildCpuHob (ArmGetPhysicalAddressBits ()", "LoadDxeCoreFromFv (NULL, 0)")
    seq(x["PrePiLib.inf"], "[Sources.common]", "PrePiLib.c")
    seq(x["PrePiLib.c"], "LoadDxeCoreFromFfsFile (", "if (StackSize == 0)",
        "EntryPoint)(Hob)", "} else {", "UpdateStackHob (", "SwitchStack (",
        "LoadDxeCoreFromFv (", "return LoadDxeCoreFromFfsFile (FileHandle, StackSize)")
    seq(x["DxeMain.inf"], "Gcd/Gcd.c", "DxeMain/DxeMain.c")
    seq(x["DxeMain.c"], "CoreInitializeMemoryServices (", "CoreInitializeGcdServices (")
    gcd = x["Gcd.c"]
    seq(gcd, "CoreSearchGcdMapEntry (BaseAddress", "case GCD_ADD_MEMORY_OPERATION:",
        "Entry->GcdMemoryType != EfiGcdMemoryTypeNonExistent", "Entry->ImageHandle   != NULL",
        "Status = EFI_ACCESS_DENIED", "goto Done", "CoreAllocateGcdMapEntry (",
        "CoreInsertGcdMapEntry (", "Entry->GcdMemoryType = GcdMemoryType",
        "CoreInternalAddMemorySpace (", "CoreConvertSpace (GCD_ADD_MEMORY_OPERATION",
        "CoreInitializeGcdServices (", "CpuHob->SizeOfMemorySpace",
        "case EFI_RESOURCE_SYSTEM_MEMORY:", "MEMORY_ATTRIBUTE_MASK) == TESTED_MEMORY_ATTRIBUTES",
        "EfiGcdMemoryTypeSystemMemory", "Status = CoreInternalAddMemorySpace (",
        "ResourceHob->PhysicalStart", "ResourceHob->ResourceLength")
    seq(header, "#define SYS_MEM_CAP SYSTEM_MEMORY_RESOURCE_ATTR_CAPABILITIES")
    caps = attributes(header, x["PiHob.h"], gcd)
    for addr in (0x80600000, 0xe4e00000, 0x140000000):
        lines = [line for line in text.lower().splitlines() if f"{addr:#x}," in line]
        matching = [line for line in lines if re.search(
            r',\s*' + hex(addr) + r',\s*0x[0-9a-f]+,\s*addmem,\s*sys_mem,\s*sys_mem_cap,', line)]
        check(len(matching) == (2 if addr == 0x80600000 else 1), "pair attributes")
    for serial in (False, True):
        entries = pre.rows(text, serial)
        pre.analyze(entries, stack)
        tails = pairs(entries)
        for bad in (entries[::-1], entries + entries[:2]):
            try:
                pairs(bad)
            except ValueError as exc:
                check(str(exc) == "order", "unexpected rejection")
            else:
                raise ValueError("accepted changed order or duplicate")
        print(json.dumps(dict(serial=serial, caps=caps, conditional_tails=tails,
                              installed_map="UNKNOWN"), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("gcd.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/gcd", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["gcd.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "gcd.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("typed || owned", "typed && owned", 1),
        ("size <= next", "size < next", 1),
        ("length <= base", "length < base", 1),
        ("next < base", "next <= base", 1),
        ("length > base", "length >= base", 1),
        ("size > limit", "size >= limit", 2),
        ("length > limit", "length >= limit", 2),
        ("next >= limit", "next >= UINT64_MAX", 2),
        ("bits > 63", "bits > 62", 3),
        ("!length", "length == UINT64_MAX", 3),
        ("owned > 1", "owned > 2", 3),
        ("size <= next", "size <= (uint32_t)next", 1),
    ]:
        with mutant(work / "gcd.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "d32f03023a1ac61f3d936fef42b83a92658b41a00097065d083bd74ba77b6659")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "gcd.c", "/Fogcd.obj"], work)
    obj = (work / "gcd.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "gcd.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "gcd.obj"], work)
    check(symbols.split() == ["venus_gcd_pair"], "exports")
    verify(obj, "d758af1e87348f4bdff5f23957198b9fbecbd1f89badea2855ec05c9f3472a35")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=4, type=Path, metavar=("BOOT", "BOARD", "EXTRA", "CORE"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
