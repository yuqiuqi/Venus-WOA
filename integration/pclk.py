"""Two arithmetic observations for three fixed K2 profiles. No clock programming."""
import argparse
from hashlib import sha256
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from platform_checks import variants as v
from tools import boot, panel, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

# Frozen expectations for the non-dynamic, no-split, D-PHY calculation.
# Profile, Hz, transfer us, mode kHz, controller Hz.
EXPECTED = {(profile, hz, 6842, 181340 if hz == 90 else 181335, 226666666)
            for profile in (1, 2, 3) for hz in (60, 90, 120) if (profile, hz) != (1, 90)}


def matrix():
    rng = Random(139)
    for good in sorted(EXPECTED):
        yield good
        for i in range(5):
            for val in [0, 2**32-1, good[i]-1, good[i]+1, *[1 << j ^ good[i] for j in range(32)]]:
                yield good[:i]+(val,)+good[i+1:]
        for _ in range(64):
            yield tuple(x if rng.randrange(2) else rng.getrandbits(32) for x in good)
        for incorrect in (226669292, 226676092, 181333333, 226666, 226666667):
            yield good[:4]+(incorrect,)


def private(samples, merged):
    for name, entry in v.audit(samples, merged)["trees"].items():
        folder = samples if name == "venus-android.dtb" else merged
        tree, = ufs.forest(verify(boot.read(folder, name), entry["sha256"]))
        rows = set()
        for profile, path in enumerate(v.PATHS, 1):
            parent = tree[path]
            flags = {panel.DSI+f"lane-{i}-state" for i in range(4)}
            check(parent[panel.DSI+"bpp"] == panel.word(30)
                  and all(parent[k] == b"" for k in flags)
                  and not {"qcom,panel-cphy-mode", "qcom,dsi-dyn-clk-enable",
                           "qcom,split-link-enabled"}.intersection(parent), "host")
            for child in v.children(tree, path+v.TIMES):
                mode = tree[child]
                check(mode["qcom,compression-mode"] == b"dsc\0"
                      and mode[panel.DSI+"cmd-mode"] == b""
                      and mode[panel.DSC+"bit-per-component"] == panel.word(10), "mode")
                keys = [panel.DSI+"panel-"+k for k in ("width", "height", "framerate", "clockrate")]
                keys += [panel.DSC+k for k in ("slice-width", "slice-height", "slice-per-pkt", "bit-per-pixel")]
                w, h, hz, clock, sw, sh, group, bits = (int.from_bytes(mode[k], "big") for k in keys)
                check(all(len(mode[k]) == 4 for k in keys)
                      and (w, h, clock, sw, sh, group, bits) == (1440, 3200, 1360000000, 720, 50, 2, 8),
                      "profile")
                us = panel.expected((w, h, sw, sh, group, bits, 4, hz, clock))
                minimum = (sw*bits+56)*(w//sw)//4*h*hz
                lane = minimum*(1000000//hz)//us
                rows.add((profile, hz, us, lane*4//30000, clock*4//24))
        check(rows == EXPECTED, "clock signature")
        print(name, entry["sha256"], sorted(rows))


def exercise(work):
    for name in ("integration/pclk.c", "integration/pclk.h", "integration/test_pclk.c",
                 "tools/panel.c", "tools/panel.h", "tests/linux_start.S"):
        dest = work/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(boot.read(ROOT/dest.parent.relative_to(work), dest.name))
    rows = ["{{%s},%d},\n" % (",".join(map(str, x)), 1 if x in EXPECTED else -1) for x in matrix()]
    data = "".join(rows).encode("ascii")
    verify(data, "86fee1ef94b043c113d9b20ae776b734a431a447f372075e3863ceda289ac804")
    (work/"integration/pclk.inc").write_bytes(data)
    print(len(rows), "cases", sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    source = "integration/pclk.c"
    for cc, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(cc + flags + ["-c", "integration/test_pclk.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", source, "tools/panel.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", source, "tools/panel.c", "tests/linux_start.S",
                             "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count != 5", "count < 5", 2),
        ("count != 5", "count > 5", 1),
        ("profile > 3", "profile > 4", 3),
        ("profile < 1", "profile > 100", 3),
        ("profile == 1", "profile == 0", 3),
        ("hz != 90", "hz != 91", 3),
        ("us != row[2]", "us < row[2]", 3),
        ("1000000 / hz", "1000001 / hz + 1", 3),
        (" / 30", " / 24", 3),
        (" / 24", " / 30", 3),
        ("override_hz = fields[8]", "override_hz = lane", 3),
        ("mode == row[3]", "mode <= row[3]", 3),
        ("ctrl == row[4]", "ctrl >= row[4]", 3),
    ]:
        with mutant(work/source, old, new):
            test(code)
    check(test(0) == baseline, "guest digest mismatch after restoration")
    print("Linux ARM64 ELF", baseline)
    name = "pclk.obj"
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", source, "/Fo"+name], work)
    obj = boot.read(work, name)
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    verify(obj, "46d14035321df8d4933c77a6a5fc72a302b501a184d75bde23424bcaf5a2d208")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    defined = run(nm+["--defined-only", name], work).split()
    needed = run(nm+["--undefined-only", name], work).split()
    check(defined == ["__real@0000000800000002", "__xmm@00000032000002d000000c80000005a0",
                      "venus_pclk"], "definitions")
    check(needed == ["__security_check_cookie", "__security_cookie", "venus_panel_us"], "dependencies")
    print(name, sha256(obj).hexdigest(), defined, needed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trees", nargs=2, type=Path)
    args = parser.parse_args()
    if args.trees:
        private(*args.trees)
    else:
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp))
