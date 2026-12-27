"""Compare detached UCS0 event projections. No transport or live memory."""
import argparse
from hashlib import sha256
from pathlib import Path
from random import Random
import re
from struct import pack, unpack_from
from tempfile import TemporaryDirectory

from tools import boot, interfaces, reservation, ufs, usb
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "validation/ports/"


def private(samples, aloha, silicium):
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
    port = interfaces.block(clean, "Device", "UCS0")
    verify(port.encode(), "e025e377c573610d8fdfef3638fd4f2d95a784ef64a6d0c81003913aec194827")
    check(clean.count("UPAN") == 1, "other UPAN references")
    boot.sequence(pm, "Method (UPAN, 1,", "PBUF = Arg0", "EINF = 0x02",
                  "EUPD |= One", "ECC0 = BORI", "USBR ()",
                  "EUPD |= 0x02", "ECC1 = BORI", "USBR ()")
    boot.sequence(port, "Method (USBR,", "RES0 = Zero", "RES1 = Zero",
                  "Notify (UCS0, 0xA0)", r"\_SB.CCS2 = ECC0", r"Notify (\_SB.CFSA, \_SB.CCS2)")
    for block, pair in [(dev, "0x808A0000, 0x30"), (port, "0x808A0040, 0x20")]:
        check("OperationRegion (USBC, SystemMemory, "+pair+")" in block, "USBC")
    name = "PlatformMemoryMapLib.c"
    table = boot.source(boot.read(aloha, name), reservation.BLOBS[name])
    check('"USB HLOS Shared", 0x808A0000, 0x00010000, AddMem, SYS_MEM, SYS_MEM_CAP, '
          'Reserv, UNCACHED_UNBUFFERED_XN' in " ".join(table.split()), "Aloha reservation")
    other = boot.source(boot.read(silicium, "MemoryMapLib.c"),
                        "ee626b81deaa659cecdc8f919554cea594e5fccb")
    rows = re.findall(r'^  \{"[^"]+",\s+(0[xX]\w+),\s+(0[xX]\w+),', other, re.M)
    check(len(rows) == 52, "Silicium descriptors")
    for addr, size in rows:
        check(int(addr, 16) + int(size, 16) <= 0x808A0000 or int(addr, 16) >= 0x808A0060,
              "Silicium overlap")
    print("UPAN and USBR pinned, shared page, Aloha reserved, no Silicium literal overlap")


def project(prior, event):
    index, orientation, mux, vid, sid = unpack_from("<BBBxHH", event)
    first, second = prior[2:9], prior[17:24]
    incoming = pack("<BBxHH", orientation, mux, vid, sid)
    if index == 0:
        first = incoming
    elif index == 1:
        second = incoming
    else:
        return None
    return (2, prior[1] | (1, 2)[index], first[:2]+b"\0"+first[3:],
            second[:2]+b"\0"+second[3:], 160, first[0])


def oracle(prior, event, after, ucs, cfsa):
    expected = project(prior, event)
    if expected is None:
        return -1
    actual = unpack_from("<BB7s8x7s8x", after) + (ucs, cfsa)
    return sum(1 << i for i in range(6) if expected[i] != actual[i])


def cases():
    rng = Random(149)
    for bank in range(2):
        for flags in range(256):
            p = bytes([0, flags])+rng.randbytes(30)
            e = bytes([bank])+rng.randbytes(15)
            info, upd, a, b, u, c = project(p, e)
            w = pack("<BB7s8s7s8s", info, upd, a, rng.randbytes(8), b, rng.randbytes(8))
            yield p, e, w, u, c
            yield p, e, rng.randbytes(32), rng.getrandbits(32), rng.getrandbits(32)
        for index in range(256):
            yield p, bytes([index])+e[1:], w, u, c
        for part, span in enumerate((p, e, w)):
            for bit in range(len(span)*8):
                row = [p, e, w, u, c]
                buf = bytearray(span)
                buf[bit//8] ^= 1 << (bit % 8)
                row[part] = bytes(buf)
                yield row
        for i in range(32):
            yield p, e, w, u ^ (1 << i), c
            yield p, e, w, u, c ^ (1 << i)
        for mask in range(64):
            buf = bytearray(w)
            for i, offset in enumerate((0, 1, 7, 23)):
                if mask & (1 << i):
                    buf[offset] ^= 1
            yield p, e, bytes(buf), u ^ (mask & 16), c ^ (mask & 32)


def exercise(work):
    for name in ("test_ports.c", "ports.h", "ports.c"):
        (work/name).write_bytes(boot.read(ROOT/BASE, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    rows = []
    for record in cases():
        spans = ["{"+",".join(map(str, span))+"}" for span in record[:3]]
        rows.append("{"+",".join(spans)+",%du,%du,%d},\n" % (*record[3:], oracle(*record)))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    print("cases", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_ports.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "ports.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "ports.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("prior_n != 32", "prior_n < 32", 2),
        ("event_n != 16", "event_n > 16", 2),
        ("after_n != 32", "after_n < 32", 2),
        ("event[0] > 1", "event[0] > 2", 3),
        ("after[0] != 2", "after[0] != 1", 3),
        ("prior[1] |", "prior[1] ^", 3),
        ("bank * 15", "bank * 14", 3),
        ("j < 7", "j < 6", 3),
        ("j == 2", "j == 3", 3),
        ("event[j + 1]", "event[j]", 3),
        ("mask |= 4", "mask = 4", 3),
        ("ucs !=", "(uint8_t)ucs !=", 3),
        ("selected ? prior[2] : event[1]", "event[1]", 3),
        ("cfsa !=", "(uint8_t)cfsa !=", 3),
    ]:
        with mutant(work/"ports.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", "ports.c", "/Foports.obj"], work)
    obj = boot.read(work, "ports.obj")
    verify(obj, "b908128607ffe0e314f8ca392c273a7d957ee8fedc892a9d0d39656103ee8a56")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "ports.obj"], work).split() == ["venus_port_diff"] and
          not run(nm+["--undefined-only", "ports.obj"], work).split(), "symbols")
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
