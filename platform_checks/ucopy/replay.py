"""UCSI field-copy consistency only. Never read device memory or execute AML."""
import argparse
from hashlib import sha256
from pathlib import Path
from random import Random
import re
from struct import Struct
from tempfile import TemporaryDirectory

from audits.ucsi import replay as prior
from tools import boot, interfaces, ufs, usb
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "platform_checks/ucopy/"
LAYOUT = Struct("<HHIQ16s16s")


def private(samples, merged, sources):
    prior.private(samples, merged, sources)
    header = boot.source(boot.read(sources, "ucsi.h"), prior.BLOBS["ucsi.h"])
    for name, offset in zip(("VERSION", "CCI", "CONTROL", "MESSAGE_IN", "MESSAGE_OUT"),
                            (0, 4, 8, 16, 32)):
        check(re.search(r"(?m)^#define\s+UCSI_"+name+r"\s+"+str(offset)+r"\s*$", header),
              "MiCode offset")
    name = "venus-dsdt.aml"
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"table.aml").write_bytes(verify(boot.read(samples, name), ufs.PINS[name]))
        run(["iasl", "-d", "table.aml"], work)
        text = boot.read(work, "table.dsl").decode()
    usb.asl(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    dev = interfaces.block(clean, "Device", "UCSI")
    pm = interfaces.block(clean, "Device", "PMGK")
    verify(dev.encode(), "f40b456e813a31af72d89fe53a755c272e439b26daa1a90eab7e9078948dc9fc")
    verify(pm.encode(), "84593941a9d1b307df32e23852bd58e8aec354401b99dee625f7acd67110f3c1")
    boot.sequence(dev, "0x808A0000, 0x30", "VERS, 16, RESV, 16, CCI, 32, CTRL, 64, MSGI, 128, MSGO, 128",
                  "Method (OPMR,", r"BUFF = \_SB.PMGK.UCSI", "VERS = BVER CCI = BCCI MSGI = BMGI",
                  "Method (_DSM,", "6f8398c2-7ca4-11e4-ad36-631042b5008f",
                  "_T_0 = ToInteger (Arg2)", "Return (Buffer (One) { 0x0F })")
    check(re.findall(r"_T_0 == (\w+)", dev) == ["Zero", "One", "0x02", "0x03", "0x04"],
          "dispatch")
    boot.sequence(pm, "Method (USBN,", r"VERS = BVER \_SB.UCSI.MSGI = BMGI \_SB.UCSI.CCI = BCCI",
                  r"Notify (\_SB.UCSI, Arg0)", "AttribRawBytes (0x30)", "UCSI, 384")
    for body, buffer in ((pm, "UBUF"), (dev, "BUFF")):
        check("Name ("+buffer+", Buffer (0x32)" in body, "envelope")
        fields = re.findall(r"CreateField \("+buffer+r", (\w+), (\w+), (\w+)\)", body)
        check([(name, int(start.replace("Zero", "0"), 0), int(size, 0))
               for start, size, name in fields] ==
              [("BSTA", 0, 8), ("BSIZ", 8, 8), ("BVER", 16, 16), ("BCCI", 48, 32),
               ("BCTL", 80, 64), ("BMGI", 144, 128), ("BMGO", 272, 128)], "offsets")
    print("48-byte window, 50-byte envelopes, function mask 0x0f, branches 0..4")
    print("installed version UNKNOWN, Windows NOT_RUN, physical NOT_TESTED")


def oracle(initial, envelope, final):
    if envelope[:2] != bytes([0, 48]):
        return -1
    _, reserved, _, control, _, outgoing = LAYOUT.unpack(initial)
    version, _, cci, _, incoming, _ = LAYOUT.unpack(envelope[2:])
    expected = (version, reserved, cci, control, incoming, outgoing)
    return sum(2**i for i, pair in enumerate(zip(expected, LAYOUT.unpack(final))) if pair[0] != pair[1])


def cases():
    rng = Random(144)
    a = rng.randbytes(48)
    b = bytes([0, 48])+rng.randbytes(48)
    c = b[2:4]+a[2:4]+b[6:10]+a[8:16]+b[18:34]+a[32:]
    yield a, b, c
    for part, span in enumerate((a, b, c)):
        for i in range(len(span)*8):
            row = [a, b, c]
            changed = bytearray(span)
            changed[i//8] ^= 1 << (i%8)
            row[part] = bytes(changed)
            yield row
    for mask in range(64):
        changed = bytearray(c)
        for field, pos in enumerate((1, 3, 7, 15, 31, 47)):
            if mask & (1 << field):
                changed[pos] ^= 255
        yield a, b, bytes(changed)
    for i in range(256):
        yield a, bytes([i, 48])+b[2:], c
        yield a, bytes([0, i])+b[2:], c
        yield rng.randbytes(48), b[:2]+rng.randbytes(48), rng.randbytes(48)


def exercise(work):
    for name in ("test_diff.c", "diff.h", "diff.c"):
        (work/name).write_bytes(boot.read(ROOT/BASE, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    rows = []
    for record in cases():
        spans = ["{"+",".join(map(str, span))+"}" for span in record]
        rows.append("{"+",".join(spans)+",%d},\n" % oracle(*record))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    print("cases", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_diff.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "diff.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "diff.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("initial_size != 48", "initial_size < 48", 2),
        ("reply_size != 50", "reply_size > 50", 2),
        ("final_size != 48", "final_size < 48", 2),
        ("reply[0] != 0", "reply[0] == 255", 3),
        ("reply[1] != 48", "reply[1] < 48", 3),
        ("2, 4, 8", "3, 4, 8", 3),
        ("4, 8, 16", "4, 7, 16", 3),
        ("16, 32, 48", "16, 31, 48", 3),
        ("field < 6", "field < 5", 3),
        ("field & 1u", "field & 2u", 3),
        ("reply + 2", "reply + 1", 3),
        ("mask |=", "mask =", 3),
    ]:
        with mutant(work/"diff.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", "diff.c", "/Fodiff.obj"], work)
    obj = boot.read(work, "diff.obj")
    verify(obj, "b60c05e16eece2dfdf2f4e094510ae7bf36f517e358a6f33906a45e60cd4e592")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "diff.obj"], work).split() == ["venus_ucsi_diff"] and
          not run(nm+["--undefined-only", "diff.obj"], work).split(), "symbols")
    print("ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    else:
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp))
