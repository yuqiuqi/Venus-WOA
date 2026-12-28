"""Detached pocket-status projection. No contact filtering or device access."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify

PINS = {
    "fts.c": "7c663641656452300a3d153f7a502536c3038754",
    "fts.h": "8db64283a0d91436a0fce64f73b3e94056c09f69",
    "ftsSoftware.h": "66d6b40ba7830284d701f66d2bc96779cf3daa33",
    "ftsHardware.h": "2df10f7190d01cd948932b002ac2d673f450612c",
    "xiaomi_touch.c": "4608438f17400e780f44bf0fbf9f4fa642f6c573"
}
KINDS = (b"\x43\x0a\x00", b"\x43\x0a\x01", b"\x53\x02\x18", bytes(3))


def private(samples, merged, sources):
    src = {n: boot.source(boot.read(sources, n), pin) for n, pin in PINS.items()}
    fts = " ".join(src["fts.c"].split())
    boot.sequence(fts, "fts_status_event_handler(", "switch (event[1])",
                  "case EVT_TYPE_STATUS_POCKET:", "event[0] == 0x43 && event[2] == 0x01",
                  "update_palm_sensor_value(1);", "event[0] == 0x43 && event[2] == 0x00",
                  "update_palm_sensor_value(0);", "install_handler(info, STATUS_UPDATE, status);")
    for start in ("static void fts_ts_sleep_work(struct work_struct *work) {",
                  "static irqreturn_t fts_event_handler(int irq, void *ts_info) {"):
        check(fts.count(start) == 1, "handler definition")
        body, call, rest = fts.split(start)[1].partition("event_handler(info, (evt_data));")
        check(call and body.count("static char pre_id[3]") == 1 and
              rest.startswith(" pre_id[0] = evt_data[0]; pre_id[1] = evt_data[1]; pre_id[2] = evt_data[2];"),
              "dispatch history")
        boot.sequence(body, "EVENTS_REMAINING_POS = 7", "EVENTS_REMAINING_MASK = 0x1F",
                      "static char pre_id[3]", "pre_id[0] == EVT_ID_USER_REPORT",
                      "pre_id[1] == 0x02", "pre_id[2] == 0x18", "pre_id[2] = 0; continue;",
                      "evt_data[0] == EVT_ID_NOEVENT", "eventId = evt_data[0] >> 4")
    boot.sequence(src["xiaomi_touch.c"], "int update_palm_sensor_value(", "if (!touch_pdata)",
                  "if (value != touch_pdata->palm_value)", "palm_changed = true;",
                  "sysfs_notify(", "palm_sensor_show(", "palm_changed = false;")
    for name, tokens in [
        ("ftsSoftware.h", ["EVT_ID_NOEVENT 0x00", "EVT_ID_STATUS_UPDATE 0x43",
                           "EVT_ID_USER_REPORT 0x53", "EVT_TYPE_STATUS_POCKET 0x0A"]),
        ("ftsHardware.h", ["FIFO_EVENT_SIZE 8", "FIFO_DEPTH 32"]),
        ("fts.h", ["#define FTS_XIAOMI_TOUCHFEATURE", "GRIP_RECT_NUM 12", "GRIP_PARAMETER_NUM 8"]),
    ]:
        boot.sequence(" ".join(src[name].split()), *tokens)
    for i, pin in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, pin))
        props = tree["/soc/spi@a8c000/fts@0"]
        keys = sorted(k for k in props if "zone-filter" in k)
        check(len(keys) == 7 and props["compatible"] == b"st,spi\0", "board profile")
        for key in keys:
            cells = ufs.cells(props[key])
            check(key in fts and len(cells) == 32 and cells[1::8] == (0, 1, 2, 3) and
                  len(set(cells[::8])) == 1, "rectangle slots")
        verify(b"".join(props[k] for k in keys),
               "0b055a492175ed886eadd28ccf6fc27b540ba306b0d2650991955ff4d2be27a4")
    print("Two source paths. Four SPI declarations, seven filter arrays each.")


def oracle(state, path, data):
    count, rem = divmod(len(data), 8)
    if not 1 <= count <= 32 or rem or data[7] % 32 != count-1:
        return -1
    events = [data[i:i+3] for i in range(0, len(data), 8)]
    bit = (4, 8)[path]
    index = int(bool(state & bit))
    skipped = bool(index)
    stopped = False
    values = [state % 2]
    while index < count:
        code = events[index]
        if code == KINDS[2]:
            index += 2
            skipped |= index <= count
        elif not code[0]:
            stopped = True
            break
        elif code in KINDS[:2]:
            values.append(KINDS.index(code))
            index += 1
        else:
            return -1
    changes = sum(a != b for a, b in zip(values, values[1:]))
    pending = bool(changes or state & 2)
    return (values[-1] + 2*pending + (state & (12-bit)) + bit*(index > count) +
            16*changes + 1024*stopped + 2048*skipped)


def cases():
    rng = Random(154)

    def pack(seq):
        data = bytearray(b"".join(KINDS[n]+rng.randbytes(5) for n in seq))
        data[7] = (data[7] & 224) + len(seq)-1
        return bytes(data)

    for length in range(1, 5):
        for seq in product(range(4), repeat=length):
            data = pack(seq)
            for state, path in product(range(16), range(2)):
                yield state, path, data
    for k in range(4):
        payload = pack([k, 1])
        for pos in (0, 1, 2, 7):
            for value in range(256):
                yield 0, 1, payload[:pos]+bytes([value])+payload[pos+1:]
    for n in range(1, 33):
        payload = pack([i % 2 for i in range(n)])
        yield 1, 0, payload
        yield 1, 0, payload[:-1]
        yield 1, 0, payload+b"\0" if n < 32 else b""
    for _ in range(512):
        data = pack(rng.choices(range(4), k=rng.randint(1, 32)))
        yield rng.randrange(16), rng.randrange(2), data


def windows(work):
    for src, obj, pin in [
        ("palm.c", "palm.obj", "75d85b477b8c60fc78cf74e29c6c358e5dfad40b807fac495245d534fc63f171"),
        ("../../integration/fifo.c", "fifo.obj", "3ba74b0910059e8569faa54d762a08706fd9e7493a3c548ff8505e1c3e19710a"),
    ]:
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
             "/std:c11", "/W4", "/WX", "/O2", "/Gy-", "/Zl", "/clang:-ffreestanding",
             "/c", src, "/Fo"+obj], work)
        verify(boot.read(work, obj), pin)
        print(obj, pin)
    run(["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
         "/timestamp:0", "/wx", "/noimplib", "/export:venus_palm_batch", "/export:venus_fifo",
         "/out:check.dll", "palm.obj", "fifo.obj"], work)
    image = verify(boot.read(work, "check.dll"),
                   "0b6f17f501422a7071e9e7f13a26862b3413b5430a8db270fbf80c8a2578d885")
    from validation.links.replay import exports
    exports(run(["llvm-readobj", "--file-headers", "--coff-exports", "--coff-imports",
                 "check.dll"], work), ["venus_fifo", "venus_palm_batch"])
    print("ARM64 no-entry PE", sha256(image).hexdigest())


def exercise(tmp):
    work = tmp/"validation/palm"
    work.mkdir(parents=True)
    (tmp/"integration").mkdir()
    for path in ("integration/fifo.h", "integration/fifo.c", "validation/palm/palm.c",
                 "validation/palm/palm.h", "validation/palm/test_palm.c"):
        (tmp/path).write_bytes(boot.read(ROOT/Path(path).parent, Path(path).name))
    (work/"start.S").write_bytes(boot.read(ROOT/"tests", "linux_start.S"))
    rows = []
    for state, path, data in cases():
        rows.append("{%d,%d,%d,%d,{%s}},\n" % (state, path, len(data), oracle(state, path, data),
                                              ",".join(map(str, data)) or "0"))
    data = "".join(rows).encode("ascii")
    (work/"frames.inc").write_bytes(data)
    print("cases", len(rows), sha256(data).hexdigest())
    flags = ["-std=c11", "-O2", "-Werror", "-Wall", "-Wextra"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for cc, obj in ((host, "host.o"), (guest, "guest.o")):
        run(cc + flags + ["-c", "test_palm.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["host.o", "palm.c", "../../integration/fifo.c", "-o", "host"], work)
        architecture(boot.read(work, "host"), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-static", "-nostdlib", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "palm.c", "../../integration/fifo.c", "start.S", "-o", "guest"], work)
        elf = boot.read(work, "guest")
        architecture(elf, 183)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    baseline = test(0)
    for old, new, code in [
        ("state > 15", "state > 16", 1),
        ("path > 1", "path > 2", 1),
        ("bytes > 256", "bytes >= 256", 2),
        ("data[7] & 31u", "data[7] & 15u", 2),
        ("4u << path", "4u << (1u-path)", 2),
        ("state &= ~skip", "state &= 3u", 2),
        ("flags |= 2048", "flags += 2048", 2),
        ("event[0] == 0x43", "(event[0] >> 4) == 4", 2),
        ("event[2] <= 1", "event[2] <= 2", 2),
        ("state |= 2", "state ^= 2", 2),
        ("flags += 16", "flags |= 16", 2),
        ("event[2] == 24", "event[2] == 25", 2),
        ("break;", "continue;", 2),
    ]:
        with mutant(work/"palm.c", old, new):
            test(code)
    check(test(0) == baseline, "restoration")
    print("Linux ARM64 ELF", baseline)
    windows(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
