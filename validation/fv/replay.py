"""Offline FV text test. No firmware input or execution."""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
import argparse
import sys

from tools import boot
from tools.ufs import check
from tools.reverse_review import ROOT, mutant, run
from validation.preboot.audit import inventory
from validation.fv.check import inspect

DIR = ROOT/"validation/fv"
PIN = "a92eee7e648026e1278d968ee689120ab43daa97ccc71d113dbb048398830c5d"
# Independent fixture order from FvMain declarations, not a placement prediction.
GUIDS = ["6442bcc0bfdf43fa95647e8389af7b5b", "06e491224ef445fe9766e2eaf2f9472f",
         "cbd2e4d570684ff5b4629822b4ad8d60"]


def exercise(work=None):
    header = b"EFI_FV_TOTAL_SIZE = 0x1000\nEFI_FV_TAKEN_SIZE = 0xa00\n"
    ids = [str(UUID(g)).upper().encode() for g in GUIDS]
    rows = [b"0x%08X %s\n" % (i*256, guid) for i, guid in enumerate(ids, 1)]
    sample = header + b"".join(rows)
    expected = (4096, 2560, 3, (256, 512, 768))
    for order in permutations(rows):
        for nl in (b"\n", b"\r\n"):
            if inspect((header+b"".join(order)).replace(b"\n", nl)) != expected:
                return 41
    unknown = sample.replace(ids[0], b"AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA")
    if inspect(unknown) != (4096, 2560, 3, (None, 512, 768)):
        return 42
    # A whole missing row leaves syntactically valid text. Never infer completeness.
    if inspect(sample[:-len(rows[2])]) != (4096, 2560, 2, (256, 512, None)):
        return 42
    large = header.replace(b"0x1000", b"0x10000").replace(b"0xa00", b"0xabcd")
    large += b"".join(b"0x%08X %s\n" % (i*8, str(UUID(int=i)).upper().encode())
                      for i in range(1, 4097))
    if inspect(large) != (65536, 43981, 4096, (None, None, None)):
        return 42
    bad = [sample[:i] for i in range(len(sample)) if not (i > len(header) and sample[i-1] == 10)]
    bad += [sample.replace(a, b, 1) for a, b in [
        (b"0xa00", b"0x1001"), (b"0xa00", b"0x0"), (b"0x1000", b"0x100000000"),
        (b"00000100", b"00001000"), (b"00000200", b"00000300"),
        (b"00000100", b"00000000"), (b"00000200", b"00000201"),
        (ids[0], ids[1]), (ids[1], ids[1].lower()), (ids[2], ids[2][1:]),
        (b"\n", b"\r\n"), (b" ", b"\x00"), (b"0x1000", b"0x01000")]]
    bad += [sample+b"\n", sample+b"X"*1048576, large+rows[0].replace(b"00000100", b"00008008")]
    for data in bad:
        try:
            inspect(data)
        except ValueError:
            continue
        return 43
    if work:
        (work/"FVMAIN.Fv.txt").write_bytes(sample)
        output = run([sys.executable, "-B", "-m", "validation.fv.check", str(work)])
        check(output.splitlines() == [
            "Unbound text SHA256 "+sha256(sample).hexdigest(),
            "Declared bytes 4096 occupied 2560 file rows 3",
            "SecureBootProvisioningDxe listed at FV offset 0x100",
            "AdvancedFileLogger listed at FV offset 0x200",
            "VariableRuntimeDxe listed at FV offset 0x300",
            "Build identity, completeness, dispatch and effects UNKNOWN. Diagnostic boot BLOCKED.",
        ], "CLI")
    print("FV fixtures", sha256(sample).hexdigest(), "15 positive", len(bad), "rejected")
    return 0

def private(src, preboot):
    index = boot.read(DIR, "sources.tsv")
    check(sha256(index).hexdigest() == PIN, "source index")
    pins = {k: blob for k, _, _, blob, _ in
            (line.split("\t") for line in index.decode().splitlines()[1:])}
    sources = {}
    for folder, names in [(src, pins), (preboot, {k: inventory()[k] for k in
                           ("pkg", "dsc", "fdf", "inf", "cfg", "post")})]:
        for k, blob in names.items():
            data = boot.read(folder, k)
            key = "logger" if folder == preboot and k == "inf" else k
            sources[key] = boot.source(data, blob).splitlines()
            try:
                boot.source(data[:-1], blob)
            except ValueError as error:
                check("Git blob mismatch" in str(error), "wrong failure")
            else:
                raise ValueError("truncated source")
    s = sources
    check(len(s) == 20, "source count")
    for k, line, g in zip(("inf", "logger", "var"), (4, 13, 22), GUIDS):
        field, equals, value = s[k][line-1].split()
        check((field, equals) == ("FILE_GUID", "=") and UUID(value).hex == g, "INF identity")
    for a, b, lines in [("pkg", "ns", [32]), ("build0", "build1", [147, 246])]:
        check(len(s[a]) == len(s[b]) and
              [i for i, (x, y) in enumerate(zip(s[a], s[b]), 1) if x != y] == lines, a)
    for key, terms in {
        "pkg": {27: "Build/$(PLATFORM_NAME)Pkg", 32: "= 1", 87: "Andromeda.dsc.inc"},
        "ns": {32: "= 0"}, "cfg": {3: "SurfaceDuo2Pkg"},
        "build0": {249: "CLANGPDB", 256: "BUILDREPORTING", 257: "FIXED_ADDRESS HASH"},
        "pip": {16: "~=0.31.4"}, "pyt": {366: "BUILDREPORT_FILE", 594: "BUILD_REPORT.TXT"},
        "post": {51: "_EFI.fd"}, "uefi": {179: "os.system", 189: "os.system",
                                           226: "shutil.move", 229: "shutil.move"},
        "ci": {35: "ci_artifacts"},
        "dsc": {70: "PcdEmuVariableNvModeEnable|TRUE", 610: "SecureBootProvisioningDxe.inf",
                660: "-DSECURE_BOOT="},
        "fdf": {85: "SecureBootProvisioningDxe.inf", 128: "AdvancedFileLogger.inf",
                161: "VariableRuntimeDxe.inf", 215: "FVMAIN"},
        "inf": {42: "VariableWriteArch", 43: "SimpleTextOut", 44: "DevicePath", 45: "SimpleFileSystem"},
        "provision": {122: "bootmgfw.efi", 146: "EFI_FILE_MODE_WRITE", 157: "->Delete",
                      190: "->Delete", 202: "EFI_FILE_MODE_CREATE", 213: "->Write",
                      276: "TryWritePlatformSiPolicy", 333: "OnFileSystemNotification"},
        "gen": {1315: "0x%08X", 1360: "0x%08X", 2796: "0x%x", 2797: "0x%x"},
        "gh": {75: "EFI_FV_TOTAL_SIZE", 76: "EFI_FV_TAKEN_SIZE"},
        "ch": {436: "%08X-"}, "br": {646: "--rebase", 665: "sha1", 1992: "gOffsetGuidPattern"},
    }.items():
        for i, token in terms.items():
            check(token in s[key][i-1], f"{key} line {i}")
    print("Private source identities and truncations", len(s), "variant deltas and three GUIDs checked")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", nargs=2, type=Path)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        check(exercise(work) == 0, "fixtures")
        target = work/"candidate.py"
        target.write_bytes(boot.read(DIR, "check.py"))
        cmd = [sys.executable, "-B", "-c",
               "import sys; sys.path.insert(0, sys.argv[1]); import candidate as c; "
               "import validation.fv.replay as r; r.inspect=c.inspect; sys.exit(r.exercise())", tmp]
        baseline = run(cmd)
        for old, new, status in [
            ("taken <= total", "True", 43), ("offset < total", "offset <= total", 43),
            ("0 < offset", "0 <= offset", 43), ("offset % 8", "offset % 1", 43),
            ("offset not in offsets and ", "", 43), (" and guid not in files", "", 43),
            ("<= 4098", "<= 4099", 43), ("files.get(g)", "files.get(g, 0)", 42),
            ("WATCH.values()", "reversed(WATCH.values())", 41),
        ]:
            with mutant(target, old, new):
                check(not run(cmd, rc=status), "unexpected diagnostic")
        check(run(cmd) == baseline, "restore")
    print("No real report, build, Windows run or physical acceptance")


if __name__ == "__main__":
    main()
