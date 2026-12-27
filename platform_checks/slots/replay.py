"""N07. Detached MBIM slot response projection for one or two slots."""
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import platform
from struct import pack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check


def legal():
    records = {}
    for slots in (1, 2):
        for count in range(1, slots+1):
            for mapping in permutations(range(slots), count):
                for order in permutations(range(count)):
                    # Assign the two possible physical orders independently
                    # of the executor order used for the output bit mask.
                    start = 4 + 8*count
                    words = [count]
                    for i in range(count):
                        words.extend((start + order.index(i)*4, 4))
                    words.extend(mapping[i] for i in order)
                    raw = pack("<" + "I"*len(words), *words)
                    for concurrency in range(1, count+1):
                        key = slots, count, concurrency, raw
                        records[key] = sum(x << i for i, x in enumerate(mapping))
    check(len(records) == 11, "valid profile count")
    return records


def emit():
    truth = legal()
    trials = set(truth)
    bounds = (0, 1, 2, 3, 2**32-1)
    for _, _, _, raw in truth:
        for caps in product(bounds, repeat=3):
            trials.add((*caps, raw))
    for slots, count, concurrency, raw in truth:
        for i in range(len(raw)):
            for delta in (1, 2, 4, 8, 16, 32, 64, 128, 255):
                changed = raw[:i] + bytes([raw[i] ^ delta]) + raw[i+1:]
                trials.add((slots, count, concurrency, changed))
        for i in range(0, len(raw), 4):
            changed = raw[:i] + b"\xff"*4 + raw[i+4:]
            trials.add((slots, count, concurrency, changed))
        for length in range(30):
            trials.add((slots, count, concurrency, raw.ljust(29, b"\0")[:length]))
    for key in sorted(trials):
        slots, count, concurrency, raw = key
        data = ",".join(str(x) for x in raw) or "0"
        yield (f"{{{slots}u,{count}u,{concurrency}u,{len(raw)},"
               f"{{{data}}},{truth.get(key, -1)}}},\n")


PINS = {
    "slots.c": "ef78b44103830fad32789f91e562bd05843ac6b6287586ca33ee335f15fffac6",
    "matrix.c": "b51df05809d9b91b6e343a490eccadb2afe52d81f470fc42851ef2a3882eb73b",
    "oracle": "8d75095d14cb7b52587f85aa8dd58fc4e6ceb740254ef1fd811de54402b5d8ac",
    "ELF": "7640b4ee3a4274c5d2dc9427eab50e95c11b222538e1f455403499a2132b75b8",
    "COFF": "2d4cfe509cb50e59d70d5ecdcd0936599517b49d40cfb9c74ced5776e1f47ad9",
}


def pinned(name, data):
    def compare(candidate):
        digest = sha256(candidate).hexdigest()
        check(digest == PINS[name], f"{name} drift: {digest}")
        return digest

    result = compare(data)
    reject(compare, data[:-1] + bytes([data[-1] ^ 1]))
    return result


def matrix(work):
    check(platform.system() == "Linux" and platform.machine() == "x86_64", "host")
    for name in ("slots.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/slots", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("slots.c", (work / "slots.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 3466, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle", vectors))
    reject(lambda data: pinned("oracle", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["slots.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "slots.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("slots > 2", "slots > 3", 1),
        ("executors > slots", "executors >= slots", 1),
        ("!concurrency ||", "0 ||", 1),
        ("concurrency > executors", "concurrency >= executors", 1),
        ("length !=", "length <", 3),
        ("word(data) !=", "word(data) <", 1),
        ("data + 8) != 4", "data + 8) == 4", 1),
        ("first == 12", "first == 16", 1),
        ("slot < slots", "slot <= slots", 1),
        ("data + 16) != 4", "data + 16) == 4", 1),
        ("second == 24", "second == 20", 1),
        ("second == 20", "second == 24", 1),
        ("low >= slots", "low > slots", 1),
        ("high >= slots", "high > slots", 1),
        ("low == high", "low != high", 1),
        ("first == 20 ?", "first == 24 ?", 1),
        ("p[3] << 24", "p[3] << 31", 1),
    ]:
        with mutant(work / "slots.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "slots.c", "/Foslots.obj"], work)
    obj = (work / "slots.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "slots.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "slots.obj"], work)
    check(symbols.split() == ["venus_slot_map"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
