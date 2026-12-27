"""Offline event predicate comparison, detached test data only."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from audits.ucsi.replay import BLOBS
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

BASE = "validation/status/"


def private(root):
    pins = {"mi.h": BLOBS["ucsi.h"], "glink.c": BLOBS["ucsi_glink.c"],
            "mi.c": "b75a416d1ef2edee068d5bdfc92aae54400a5594",
            "linux.c": "e0f3925e401b3d6acf794754a0255c32fe8f01b9",
            "linux.h": "1cf5aad4c23a9e70230449774a89573636fed164"}
    files = {p: boot.source(boot.read(root, p), h) for p, h in pins.items()}
    for name in ("mi.h", "linux.h"):
        header = files[name]
        for key, bit in [("ENABLE_NTFY_CAP_CHANGE", 21), ("ENABLE_NTFY_PWR_LEVEL_CHANGE", 22),
                         ("CONSTAT_PDOS_CHANGE", 5), ("CONSTAT_POWER_LEVEL_CHANGE", 6),
                         ("CONSTAT_POWER_OPMODE_CHANGE", 2), ("CONSTAT_PARTNER_CHANGE", 11),
                         ("CCI_COMMAND_COMPLETE", 31)]:
            check(re.search(r"(?m)^#define UCSI_"+key+r"\s+BIT(?:_ULL)?\("+str(bit)+r"\)$",
                            header), key)
        check(re.search(r"(?m)^#define UCSI_ENABLE_NTFY_ALL\s+0xdbe70000$", header), name)
    names = re.findall(r"(?m)^#define UCSI_CONSTAT_\w+\s+BIT\((\d+)\)$", files["mi.h"])
    check(list(map(int, names))[:11] == [1,2,5,6,7,8,9,11,12,14,15], "legacy bits")
    for name, extra in (("mi.c", ""), ("linux.c", " || con->status.change & UCSI_CONSTAT_POWER_LEVEL_CHANGE")):
        body = " ".join(files[name].split()).split("static void ucsi_handle_connector_change(")[1]
        check("if (con->status.change & UCSI_CONSTAT_POWER_OPMODE_CHANGE"+extra+
              ") ucsi_pwr_opmode_change(con)" in body.split("out_unlock:")[0], name)
    boot.sequence(files["mi.c"], "length = ret;", "UCSI_MESSAGE_IN, data, size", "return length;",
                  "ucsi->ntfy = UCSI_ENABLE_NTFY_ALL;")
    boot.sequence(files["glink.c"], "len != sizeof(*status)", "UCSI_CONSTAT_PARTNER_CHANGE",
                  "ucsi_qti_notify(udev, offset, val, val_len)")
    print("five verified blobs, legacy bits and handler branches")


def exercise(work):
    for name in ("test_events.c", "events.h", "events.c"):
        (work/name).write_bytes(boot.read(ROOT/BASE, name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    (work/"ucsi.c").write_bytes(verify(boot.read(ROOT/"audits/ucsi", "ucsi.c"),
        "52fe5f95c2e71a1708408167051db62dd7459379edf93349b5bfa25b414f7eff"))
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_events.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "events.c", "ucsi.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "events.c", "ucsi.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("count != 9", "count < 9", 1),
        ("cci != 0x80000900u", "(cci & 0xffff00ffu) != 0x80000000u", 2),
        ("cci != 0x80000900u", "(cci & ~2u) != 0x80000900u", 3),
        ("0x19u", "0x18u", 4),
        ("0x24u", "0x20u", 4),
        ("0x20u", "0x40u", 4),
        ("0x40u", "0x04u", 4),
        ("0x04u", "0x44u", 4),
        ("0x44u", "0x04u", 4),
        ("0x08u", "0x80u", 4),
        ("result |= 16", "result = 16", 4),
    ]:
        with mutant(work/"events.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
         "/c", "events.c", "/Foevents.obj"], work)
    obj = boot.read(work, "events.obj")
    verify(obj, "af26b388994d38a29603b3637392293508cd150b411c219bc2333519019e403b")
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    nm = ["llvm-nm", "--extern-only", "--just-symbol-name"]
    check(run(nm+["--defined-only", "events.obj"], work).split() == ["venus_status_events"] and
          not run(nm+["--undefined-only", "events.obj"], work).split(), "symbols")
    print("ARM64 COFF", sha256(obj).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=1)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    else:
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp))
