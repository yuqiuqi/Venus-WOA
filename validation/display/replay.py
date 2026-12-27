"""Compare detached display extents. No firmware, device or pixel operations."""
import argparse
from hashlib import sha256
from itertools import combinations_with_replacement
from pathlib import Path
from random import Random
import re
from tempfile import TemporaryDirectory

from tools import boot, reservation, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify
from validation.coverage.replay import PINS

MORE = {
    "DXE.inc": "b3952ea6a64b5ba0665b8d48d0766944f03480e1",
    "SiliciumPkg.dec": "465be4c1dd6246cf688db4c3d60bbfe9c0fe3c95",
    "FrameBufferSerialPortLib.inf": "66f5fa7c06ebc5c2383551dd0ea3d75ad6ce4087",
    "FrameBufferSerialPortLib.c": "d2844e0a7f59635e06f2cd190321ea6e0ad568bb",
    "FrameBuffer.h": "115a1e90046ce37af5c0c4690ebd263270e4b69c",
    "MemoryMapHelperLib.inf": "1aa7576b1369539b6d20b3851a85054388bfa877",
    "MemoryMapHelper.c": "6e09b1c33a52cdbf359d825f3d4039c8a3ade49c",
    "SimpleFbDxe.inf": "5f4255436a486300395271d085d8b515b7cb0087",
    "SimpleFb.c": "7264cf3e6bb0bca65f75b5c16d25f8b74ecd5c88"
}
MODE = (1440, 3200, 1440, 1, 18432000, 0xe2a00000)
LIMIT = 1 << 64


def private(samples, merged, sec, fb):
    src = {n: boot.source(boot.read(sec, n), pin) for n, pin in PINS.items()}
    src.update({n: boot.source(boot.read(fb, n), pin) for n, pin in MORE.items()})
    boot.sequence(src["venus.fdf"], "Include/DXE.inc", "SiliciumPkg/Sec/Sec.inf")
    boot.sequence(src["DXE.inc"], "!if $(USE_CUSTOM_DISPLAY_DRIVER) == 1",
                  "DisplayDxe/DisplayDxe.inf", "!else", "SimpleFbDxe/SimpleFbDxe.inf", "!endif")
    boot.sequence(src["SiliciumPkg.dsc.inc"], "RELEASE_CLANGPDB_*_CC_FLAGS = -D MDEPKG_NDEBUG",
                  "!if $(TARGET) == DEBUG", "SerialPortLib|SiliciumPkg/Library/FrameBufferSerialPortLib",
                  "!else", "BaseSerialPortLibNull", "MemoryMapHelperLib|SiliciumPkg/",
                  "!if $(USE_CUSTOM_DISPLAY_DRIVER) == 0", "SimpleFbDxe/SimpleFbDxe.inf")
    boot.sequence(src["MemoryMapHelperLib.inf"], "MemoryMapHelper.c", "MemoryMapLib")
    boot.sequence(src["MemoryMapHelper.c"], "AsciiStriCmp (RegionName, MemoryDescriptor[i].Name)",
                  "continue;", "*MemoryRegionDescriptor = MemoryDescriptor[i];",
                  "return EFI_SUCCESS;", "return EFI_NOT_FOUND;")
    boot.sequence(src["Sec.c"], "#ifndef MDEPKG_NDEBUG", "ClearFrameBuffer (VOID)",
                  '"Display Reserved"', '"Display_Reserved"', "FrameBufferRegion.Length != 0",
                  "ZeroMem ((VOID *)FrameBufferRegion.Address, FrameBufferRegion.Length)",
                  "PrintFirmwareVersion (VOID)", "ClearFrameBuffer ();", "#endif",
                  "SecMain (VOID)", "#ifndef MDEPKG_NDEBUG", "SerialPortInitialize ();",
                  "PrintFirmwareVersion ();", "#endif", "InitializeMemory ();")
    boot.sequence(src["SimpleFbDxe.inf"], "RegisterFrameBuffer", "SimpleFb.c")
    boot.sequence(src["SimpleFb.c"], '"Display Reserved"', '"Display_Reserved"',
                  "FixedPcdGet32 (PcdFrameBufferColorDepth)", "*BaseAddress = FrameBufferRegion.Address;",
                  "MaxMode = 1;", "FrameBufferSize = Width * Height * (ColorDepth / 8);",
                  "PixelsPerScanLine    = Width;", "case 32:", "PixelBlueGreenRedReserved8BitPerColor")
    boot.sequence(src["SiliciumPkg.dec"], "PcdFrameBufferColorDepth|0|UINT8|")
    boot.sequence(src["FrameBufferSerialPortLib.inf"], "FrameBufferSerialPortLib.c")
    boot.sequence(src["FrameBuffer.h"], "FixedPcdGet8  (PcdFrameBufferColorDepth)",
                  "UINT32 XPos;", "UINT32 YPos;", "} EFI_FRAME_BUFFER_POSITION;")
    boot.sequence(src["FrameBufferSerialPortLib.c"], "FB_WIDTH * FB_HEIGHT * FB_BPP",
                  "FbBase + FbLength - sizeof (EFI_FRAME_BUFFER_POSITION)",
                  "GetFbPositions (FbBase, FbLength", "CurrentPosition->XPos++;",
                  '"Display Reserved"', '"Display_Reserved"', "*Length = FbRegion.Length;",
                  "GetFrameBufferMemory (&FbBase, &FbLength)", "WriteFrameBuffer (FbBase, FbLength",
                  "WriteBackInvalidateDataCacheRange ((VOID *)FbBase, FbLength)")
    table = src["MemoryMapLib.c"]
    check(table.lower().count('"display reserved"') == 1 and '"display_reserved"' not in table.lower(),
          "lookup profile")
    reg, = re.findall(r'"Display Reserved",\s+(0x\w+),\s+(0x\w+),', table)
    whole = tuple(int(x, 16) for x in reg)
    dsc = src["venus.dsc"]
    check(re.search(r"USE_CUSTOM_DISPLAY_DRIVER\s+= 0\s", dsc), "simple framebuffer")
    width, height, depth = [int(re.findall(r"PcdFrameBuffer"+key+r"\|(\d+)", dsc)[0])
                            for key in ("Width", "Height", "ColorDepth")]
    frame = width * height * (depth // 8)
    check(depth == 32 and (width, height, width, 1, frame, whole[0]) == MODE, "PCDs")
    for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        splash, tail = reservation.compare(verify(data, pin), whole)
        check((splash, tail) == ((0xe2a00000, 35 << 20), (0xe4d00000, 1 << 20)), "DT split")
    probes = [(whole[0], frame), whole, (sum(whole)-8, 8)]
    check([oracle(MODE, *q) for q in probes] == [1, 7, 4], "frame, reservation, cursor")
    print("Four DT comparisons. Projected frame 1, reservation 7, cursor 4.")
    return probes


def oracle(mode, start, length):
    end = start + length
    if mode != MODE or length == 0 or end > LIMIT:
        return -1
    cuts = [0, 0xe2a00000, 0xe3b94000, 0xe4d00000, 0xe4e00000, LIMIT]
    result = 0
    for bit, lo, hi in zip((8, 1, 2, 4, 8), cuts, cuts[1:]):
        if start < hi and end > lo:
            result |= bit
    return result


def cases():
    yield MODE, MODE[-1], MODE[-2]
    for i, field in enumerate(MODE):
        for bit in range(32 if i < 4 else 64):
            m = list(MODE)
            m[i] = field ^ (1 << bit)
            yield tuple(m), MODE[-1], 1
    yield (1440, 3200, 1441, 1, 1441*3200*4, MODE[-1]), MODE[-1], 1
    edges = [0xe2a00000, 0xe3b94000, 0xe4d00000, 0xe4d00000+163840, 0xe4e00000]
    points = [v+d for v in edges for d in (-8, -1, 0, 1, 8)]
    for start, end in combinations_with_replacement(points, 2):
        yield MODE, start, end-start
    for start in [0, 1, 2, LIMIT-1]:
        for size in [1, 2, LIMIT-1]:
            yield MODE, start, size
    rng = Random(151)
    for _ in range(1024):
        yield MODE, rng.randrange(0xe1000000, 0xe5000000), rng.getrandbits(25)


def windows(work):
    for name, pin in [
        ("extent", "49cce4f8c4e1c395336fc2a6d8a60ae8e700cd66987d7f138053ba49e69642bb"),
        ("coverage", "92fe0574ab94df19b2643ea7b0236f152ab866afb985a0587ebeaf9c09e72a82"),
    ]:
        source = "extent.c" if name == "extent" else "../coverage/coverage.c"
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
             "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
             "/c", source, "/Fo"+name+".obj"], work)
        data = verify(boot.read(work, name+".obj"), pin)
        check(data[:2] == b"\x64\xaa", "ARM64 COFF")
        print(name, pin)
    msg = run(["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
               "/timestamp:0", "/wx", "/noimplib", "/export:venus_display_extent",
               "/out:check.dll", "extent.obj", "coverage.obj"], work, rc=1)
    ref = "\n>>> referenced by extent.obj:(venus_display_extent)"
    expected = ["lld-link: error: undefined symbol: "+s+ref*count
                for s, count in [("__security_cookie", 2), ("__security_check_cookie", 1)]]
    check(sorted(msg.rstrip().split("\n\n")) == sorted(expected) and not (work/"check.dll").exists(),
          "unexpected link result")
    print("Link BLOCKED by __security_cookie and __security_check_cookie")


def exercise(tmp, extra):
    work = tmp/"validation/display"
    work.mkdir(parents=True)
    for path in ["tools/layout.h", "validation/coverage/coverage.h", "validation/coverage/coverage.c",
                 "validation/display/extent.c", "validation/display/extent.h",
                 "validation/display/test_extent.c"]:
        (tmp/path).parent.mkdir(exist_ok=True)
        (tmp/path).write_bytes(boot.read(ROOT/Path(path).parent, Path(path).name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    rows = []
    for mode, start, length in [*cases(), *((MODE, a, n) for a, n in extra)]:
        rows.append("{{%du,%du,%du,%du,%dULL},%dULL,{%dULL,%dULL},%d},\n" %
                    (*mode, start, length, oracle(mode, start, length)))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    print("cases", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_extent.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "extent.c", "../coverage/coverage.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "extent.c", "../coverage/coverage.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new in [
        ("base != 0xe2a00000", "base == 0"),
        ("mode->scanline != 1440", "mode->scanline < 1440"),
        ("layout.red != 2", "layout.red > 2"),
        ("mode->capacity !=", "mode->capacity <"),
        ("36u << 20", "35u << 20"),
        ("base, layout.span", "base, layout.span - 1"),
        ("base + layout.span", "base + layout.span + 1"),
        ("1u << 20", "1u << 19"),
        ("coverage & 1", "coverage == 1"),
        ("mask |= 4", "mask = 4"),
    ]:
        with mutant(work/"extent.c", old, new):
            test(2)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    windows(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), private(*args.private) if args.private else [])
