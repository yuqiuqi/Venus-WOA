"""Detached Venus XM thermal evidence. No transport, telemetry or policy."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import re
from struct import pack
import sys
from tempfile import TemporaryDirectory

from tools import boot
from tools.reverse_review import ROOT, mutant, run, require as check
from tools.platform_probe import architecture

DIR = ROOT/"validation/xm"


def cases(work):
    second = 10**9
    limit = 2**63-1
    rows = []

    def add(times):
        expected = -1
        if times == sorted(times) and max(times) <= limit:
            # Compare adjacent intervals, then independently consume blocks
            # ending at the first call at least five seconds past the anchor.
            expected = sum(1 << i for i, (a, b) in enumerate(zip([0]+times, times))
                           if (b-a)//10**6 >= 5000)
            anchor = 0
            for i, stamp in enumerate(times):
                if stamp >= anchor+5*second:
                    expected |= 1 << (32+i)
                    anchor = stamp
        rows.append((times, expected))

    add([4*second, 8*second, 12*second, 16*second])
    check(rows[0][1] == 10 << 32, "cache example")
    for gaps in product((0, 1, 5*second-1, 5*second, 5*second+1), repeat=4):
        add([sum(gaps[:i]) for i in range(1, 5)])
    for n in range(1, 32):
        add([i*5*second for i in range(1, n+1)])
    for times in ([0], [limit], [limit+1], [0, 2**64-1], [limit, limit-1],
                  [1, 0], [limit-5*second, limit], [limit-5*second+1, limit]):
        add(times)
    data = "static const struct { uint64_t time[31]; size_t n; int64_t expected; } rows[] = {\n"
    packed = bytearray()
    for times, expected in rows:
        packed.extend(pack("<Bq"+"Q"*len(times), len(times), expected, *times))
        data += "{{" + ",".join(str(t)+"ULL" for t in times) + "},%d,%dLL},\n" % (len(times), expected)
    (work/"cases.inc").write_text(data+"};\n", encoding="ascii")
    print("Histories", len(rows), "SHA256", sha256(packed).hexdigest())


def sources(root):
    pins = {
        "micode": "16e939dba2310b14fba38198887c2e743c359d54da3cd549a117a4d5370f7aa3",
        "community": "8bdf8ccbbccdaa3bdf66cac54172a1d60d17d24fca66ee953452bc82691c5ac6",
        "lineage": "703050400054431da7b069b5a19b656e638865066c7ba6c4c5e83194b29658f7",
        "header": "d0630c836dc4505f99112facd834c77fef499c2ad695994bf066ed851bd6cf1a",
    }
    files = {}
    for name, digest in pins.items():
        raw = boot.read(root, name)
        check(sha256(raw).hexdigest() == digest, name)
        files[name] = raw.decode().splitlines()
    for name, prop, start, delta in (("micode", 59, 1667, 9), ("community", 60, 1672, 9),
                                     ("lineage", None, 1176, 7)):
        lines = files[name]
        check("ktime_ms_delta" in lines[start-1] and "delta < 5000" in lines[start]
              and "XM_PROP_THERMAL_TEMP" in lines[start+3]
              and "last_read_time = time_now;" in lines[start+delta-1], name+" clock")
        if prop:
            check(lines[158].strip() == "enum xm_property_id {", name+" enum")
            items = [s.strip() for s in lines[159:lines.index("};", 159)]
                     if not s.strip().startswith("/*")]
            check(all(re.fullmatch(r"XM_PROP_\w+,", s) for s in items), name+" shape")
            check(items[prop-1:prop+2] == ["XM_PROP_FB_BLANK_STATE,", "XM_PROP_THERMAL_TEMP,",
                                          "XM_PROP_TYPEC_MODE,"], name+" ID")
            print(name, "XM thermal index", prop)
    # Only the pinned prefix with VENUS defined and REDWOOD absent.
    for dual, bq, expected in ((0, 0, 60), (0, 1, 70), (1, 0, 84), (1, 1, 94)):
        fields = []
        for n in range(158, 280):
            if (163 <= n <= 188 and not dual) or (195 <= n <= 206 and not bq):
                continue
            if any(a <= n <= b for a, b in ((207, 212), (227, 229), (237, 239), (252, 254), (261, 264))):
                continue
            field = files["header"][n-1].strip()
            if re.fullmatch(r"XM_PROP_\w+,", field):
                fields.append(field)
        check(fields.index("XM_PROP_THERMAL_TEMP,") == expected, "conditional ID")
        print("lineage conditional", dual, bq, expected)


def silent(cmd, work, rc):
    check(rc in (0, 41, 42, 43, 44), "reserved status")
    check(run(cmd, work, rc=rc) == "", "unexpected test diagnostic")


def exercise(work):
    for status in (0, 1, 2, 41, 42, 43, 44):
        reason = "reserved status" if status in (1, 2) else "unexpected test diagnostic"
        probe = f"import sys; print('diagnostic', file=sys.stderr); sys.exit({status})"
        try:
            silent([sys.executable, "-c", probe], work, status)
        except RuntimeError as exc:
            check(str(exc) == reason, "wrong probe rejection")
        else:
            raise RuntimeError("diagnostic accepted")
    for name in ("xm.c", "test_xm.c"):
        (work/name).write_bytes(boot.read(DIR, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    arm = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (arm, "arm.o")):
        run(cc + flags + ["-c", "test_xm.c", "-o", obj], work)

    def test(rc):
        run(host + flags + ["host.o", "xm.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        silent(["./host"], work, rc=rc)
        run(arm + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                           "arm.o", "xm.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        silent(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("bytes != 24", "bytes < 24", 41),
        ("profile != 1 && profile != 2", "(uint8_t)profile != 1 && profile != 2", 41),
        ("59 : 60", "60 : 59", 42),
        ("== 32778", "== 32779", 42),
        ("== 0x50", "== 0x30", 42),
        ("word(p+20) == 0", "1", 42),
        ("word(p+4) == 1", "1", 42),
        ("count > 31", "count > 32", 43),
        ("now > INT64_MAX", "now >= INT64_MAX", 44),
        ("now < previous", "now <= previous", 44),
        ("now - previous >= gap", "now - previous > gap", 44),
        ("now - attempt >= gap", "now - attempt > gap", 44),
        ("previous = now;", "previous = attempt;", 44),
        ("attempt = now;", "attempt = previous;", 44),
    ]:
        with mutant(work/"xm.c", old, new):
            test(code)
    check(test(0) == baseline, "restored")
    print("ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Zl", "/clang:-ffreestanding",
         "/c", "xm.c", "/Foxm.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--symbols", "xm.obj"], work)
    check("IMAGE_FILE_MACHINE_ARM64" in info and "Name: venus_xm_attempts" in info and
          "Name: venus_xm_shape" in info and "IMAGE_SYM_UNDEFINED" not in info, "COFF symbols")
    print("ARM64 COFF", sha256(boot.read(work, "xm.obj")).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--sources", type=Path)
    args = parser.parse_args()
    if args.sources:
        sources(args.sources)
    with TemporaryDirectory() as tmp:
        cases(Path(tmp))
        exercise(Path(tmp))
