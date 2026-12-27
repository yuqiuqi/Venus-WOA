"""Pinned pre-PI source audit and synthetic handoff predicates only."""
import argparse
import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory

from audits.ddr.replay import firmware, intersect, span
from tools import boot, reservation
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

PINS = {
    "MemoryInitPeiLib.inf": "0ae9e2d43974518bdafe2b90b210af228aa64ab4",
    "MemoryInitPeiLib.c": "ca5dfe33d373d1d47b9e97a6b33136c91dac0664",
    "PeiUniCore.inf": "3263752d302dc8d24cd76947c1b7f10bf290640f",
    "PrePi.c": "bbade5ed18180625618c77d6079426a9ff32da46",
    "ModuleEntryPoint.S": "568b07e68ef33f494f4fd6003b3cf3cae7d8defb",
    "MemoryMapHelperSecLib.inf": "04d10a3da11f7dc80ad000ef08dfb70139681d01",
    "MemoryMapHelperSecLib.c": "194a509799d2b6fd7194fe2211bb6b90f06217ab",
    "PlatformMemoryMapLib.h": "135c538804e816b8aab722f45f7fe4d85711ab12",
}


def number(text, name):
    value, = re.findall(r"^\s*\w+\." + name + r"\|(0x[0-9a-fA-F]+)\b", text, re.M)
    return int(value, 16)


def trace(source, board, extra):
    table = verify(boot.read(ROOT / "docs/research", "boot-sources.tsv"), boot.MANIFEST)
    inputs = csv.DictReader(table.decode().splitlines(), delimiter="\t")
    s = {r["key"]: boot.source(boot.read(source, r["key"]), r["blob"])
         for r in inputs if r["key"] in {"qc", "and", "fdf", "dsc"}}
    reservation.firmware(board)
    path = "PlatformMemoryMapLib.c"
    text = boot.source(boot.read(board, path), reservation.BLOBS[path])
    x = {k: boot.source(boot.read(extra, k), v) for k, v in PINS.items()}
    seq = boot.sequence
    seq(s["dsc"], "QcomPkg.dsc.inc", "Andromeda.dsc.inc")
    seq(s["fdf"], "AndromedaPkg/PrePi/PeiUniCore.inf")
    seq(s["and"], "MemoryInitPeiLib|AndromedaPkg/MemoryInitPei/MemoryInitPeiLib.inf",
        "MemoryMapHelperLib|AndromedaPkg/Library/MemoryMapHelperSecLib/MemoryMapHelperSecLib.inf",
        "AndromedaPkg/PrePi/PeiUniCore.inf")
    seq(x["PeiUniCore.inf"], "PrePi.c", "[Sources.AArch64]", "ModuleEntryPoint.S",
        "GCC", "MemoryInitPeiLib", "MemoryMapHelperLib")
    for lib in ("MemoryInitPeiLib", "MemoryMapHelperSecLib"):
        seq(x[lib + ".inf"], "[Sources]", lib + ".c", "PlatformMemoryMapLib")
    seq(x["ModuleEntryPoint.S"], "_SetupPrimaryCoreStack:", "PcdPrePiStackBase",
        "PcdPrePiStackSize", "add x2, x0, x1", "add sp, x2, xzr", "CEntryPoint", "blr")
    seq(x["MemoryMapHelperSecLib.c"], "LocateMemoryMapAreaByName", "GetPlatformMemoryMap",
        "Length != 0", "AsciiStriCmp", "EFI_SUCCESS")
    seq(x["PrePi.c"], "PrePiMain (", '"DXE Heap"', '"UEFI Stack"', '"UEFI FD"',
        "UefiMemoryBase = DxeHeap.Address", "UefiMemorySize = DxeHeap.Length",
        "StacksBase     = UefiStack.Address", "StacksSize     = UefiStack.Length",
        "StacksBase     = UefiMemoryBase + UefiMemorySize - StacksSize",
        "HobConstructor (", "(VOID *)StacksBase", "MemoryPeim (", "BuildStackHob (",
        "CEntryPoint ()", "PrePiMain (StartTimeStamp)")
    seq(x["MemoryInitPeiLib.c"], "Desc->HobOption != AllocOnly", "BuildResourceDescriptorHob(",
        "EFI_RESOURCE_SYSTEM_MEMORY", "EfiRuntimeServicesData", "BuildMemoryAllocationHob(",
        "MemoryPeim (", "GetPlatformMemoryMap()", "Length != 0", "case AddMem:",
        "case AddDev:", "case HobOnlyNoCacheSetting:", "case AllocOnly:", "AddHob(",
        "case NoHob:", "goto update", "== HobOnlyNoCacheSetting", "continue;",
        "MemoryTable[Index].PhysicalBase", "Index++", "MemoryTable[Index].Length       = 0",
        "InitMmu (MemoryTable)")
    seq(x["PlatformMemoryMapLib.h"], "MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT 128",
        "NoHob, AddMem, AddDev, HobOnlyNoCacheSetting, AllocOnly", "SYS_MEM EFI_RESOURCE_SYSTEM_MEMORY",
        "Conv EfiConventionalMemory", "RtData EfiRuntimeServicesData")
    stack = span(number(s["qc"], "PcdPrePiStackBase"), number(s["qc"], "PcdPrePiStackSize"))
    check(number(s["dsc"], "PcdSystemMemorySize") == 12 << 30, "common PCD")
    return text, stack


def rows(text, serial):
    result = firmware(text, serial)
    tail = text.split("/* DDR Bank 1 End */")[1]
    rest, end = tail.split("/* Terminator for MMU */")
    check(end.strip().startswith('{"Terminator", 0, 0, 0, 0, 0, 0, 0}};'), "terminator")
    for line in re.sub(r"/\*.*?\*/", "", rest, flags=re.S).splitlines():
        if line.strip():
            check(line.strip().startswith('{"') and line.strip().endswith("},"), "initializer")
            name, base, size, option, resource, _, kind, _ = (
                item.strip() for item in line.strip()[1:-2].split(","))
            result.append((name[1:-1], span(int(base, 16), int(size, 16)), option, resource, kind))
    check(len(result) == 60 + 2*serial, "row count")
    return result


def analyze(entries, stack):
    def one(name):
        found = [r[1] for r in entries if r[0].casefold() == name.casefold()]
        check(len(found) == 1, "ambiguous area")
        return found[0]

    heap, named = one("DXE Heap"), one("UEFI Stack")
    one("UEFI FD")
    length = named[1] - named[0]
    check(0 < length <= heap[1] - heap[0], "stack fit")
    derived = (heap[1] - length, heap[1])
    check(named == stack == (0x9ff90000, 0x9ffd0000), "entry")
    check(derived == (0x9f3c0000, 0x9f400000) and not intersect(named, derived), "handoff")
    paths = {"resource": [], "allocation": [], "mmu": []}
    for name, region, option, resource, kind in entries:
        check(option in {"AddMem", "AddDev", "HobOnlyNoCacheSetting", "AllocOnly", "NoHob"},
              "unknown option")
        if option not in {"NoHob", "AllocOnly"}:
            paths["resource"].append(region)
        if option != "NoHob" and (resource == "SYS_MEM" or kind == "RtData"):
            paths["allocation"].append(region)
        if option != "HobOnlyNoCacheSetting":
            paths["mmu"].append(region)
    check(len(paths["mmu"]) < 128, "no terminator slot")
    overlaps = {key: sorted(hit for a, b in combinations(values, 2) if (hit := intersect(a, b)))
                for key, values in paths.items()}
    return dict(entry=stack, handoff=derived, overlap=overlaps, count={k: len(v) for k, v in paths.items()})


def private(source, board, extra):
    text, stack = trace(source, board, extra)
    common = [(0x80600000, 0x80700000), (0x140000000, 0x141a00000)]
    for serial in (False, True):
        entries = rows(text, serial)
        result = analyze(entries, stack)
        check(result["count"] == dict(resource=58+2*serial, allocation=29+serial, mmu=58+2*serial),
              "path counts")
        check(result["overlap"] == dict(resource=common, allocation=common,
                                        mmu=[(0x146bf000, 0x146c0000), *common]), "paths")
        named = next(r for r in entries if r[0] == "UEFI Stack")
        dummy = ("probe", (0, 1), "NoHob", "", "")
        full = entries + [dummy] * (127 - result["count"]["mmu"])
        check(analyze(full, stack)["count"]["mmu"] == 127, "last slot")
        for data, addr, reason in [
            (entries + [named], stack, "ambiguous area"),
            ([r for r in entries if r[0] != "UEFI FD"], stack, "ambiguous area"),
            (entries, (0, 1), "entry"),
            (entries + [("probe", (0, 1), "other", "", "")], stack, "unknown option"),
            ([r if r != named else (r[0], (0, 1 << 30), *r[2:]) for r in entries],
             stack, "stack fit"),
            (full + [dummy], stack, "no terminator slot"),
        ]:
            try:
                analyze(data, addr)
            except ValueError as exc:
                check(str(exc) == reason, "wrong rejection")
            else:
                raise ValueError("accepted " + reason)
        print(json.dumps(dict(result, serial=serial, runtime="UNKNOWN"), sort_keys=True))


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("handoff.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "audits/handoff", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["handoff.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "handoff.c", "guest.o", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("option > 4", "option > 5", 2),
        ("used >= 128", "used > 128", 1),
        ("used == 127", "used == 126", 1),
        ("option == 3", "option == 2", 1),
        ("option != 4", "option != 3", 1),
        ("system || runtime", "system && runtime", 1),
        ("size > bytes", "size >= bytes", 3),
        ("bytes - size", "bytes - size + 1", 3),
        ("length == size", "length <= size", 4),
        ("entry == named", "(uint32_t)entry == (uint32_t)named", 4),
        ("size <= UINT64_MAX", "size < UINT64_MAX", 5),
    ]:
        with mutant(work / "handoff.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    verify((work / "guest").read_bytes(),
           "28abedc3b5ce75a4fd594c34ae96ac48e29926a7d2db53a66e9c6dd74e0ec7bf")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "handoff.c", "/Fohandoff.obj"], work)
    obj = (work / "handoff.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "handoff.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "handoff.obj"], work)
    check(symbols.split() == ["venus_handoff_paths", "venus_stack_evidence"], "exports")
    verify(obj, "cae505f3d8ed6854d31a0cebc9a2daa63cd29c5748a1694acdbca10f79b716f8")
    print("Windows-target ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", nargs=3, type=Path, metavar=("BOOT", "BOARD", "EXTRA"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
