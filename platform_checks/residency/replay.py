"""P08/P09. Synthetic sleep statistics without live memory or power controls."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
from struct import pack
from itertools import product
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def emit():
    for rate, index, field in product((1, 3, 19200000, 2**32-1), range(3), range(4)):
        for value in (0, 1, rate-1, rate, rate+1, 2**32-1, 2**32, 2**63, 2**64-1):
            records = [(tag, 101+i, 10+2*i, 11+2*i, 50+i) for i, tag in
                       enumerate((0x30303041, 0x31313142, 0x32323243))]
            row = list(records[index])
            row[field+1] = value % (2**32 if field == 0 else 2**64)
            records[index] = tuple(row)
            payload = b"".join(pack("<IIQQQ", *record) for record in records)
            result = row[field+1] // (rate if field else 1)
            yield "{{" + ",".join(map(str,payload)) + f"}},{rate}u,{index},{field},{result}ULL}},\n"


def resource(tree):
    match = b"qcom,rpmh-sleep-stats"
    nodes = [k for k, v in tree.items() if match in v.get("compatible", b"").split(b"\0")]
    check(nodes == ["/soc/soc-sleep-stats@c3f0000"], "sleep node")
    node = tree[nodes[0]]
    check(node == {"compatible": match+b"\0", "reg": bytes.fromhex("0c3f000000000400")},
          "resource declaration")
    return nodes[0]


def private(samples, merged):
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(raw, digest))
        key = resource(tree)
        p = tree[key]
        reject(resource, {**tree, key+"2": p})
        for delta in [{"status": b"disabled\0"}, {"compatible": b"qcom,rpm-sleep-stats\0"},
                      {"compatible": b"qcom,rpmh-stats\0"}, {"reg": p["reg"][:-1]},
                      {"reg": p["reg"][::-1]}, {"reg": p["reg"] + p["reg"]}]:
            reject(resource, {**tree, key: {**p, **delta}})
    print("Four trees, 28 negatives")


PINS = {
    "residency.c": "5d3852b542a008e45d441291b66874eef1e35ca677e29cba29d467130f66f75f",
    "matrix.c": "e4db074b8611efb17700d06661b73f2b1db70e5d636e5427f4bae94f3f87e2ec",
    "oracle": "473e1739640bd5dc1abf2220b897f4b62304e80822e70d90f4a7373cdf5f02fc",
    "ELF": "165b9078678e032db10fe3dfa892972fcc4423315537cc34330612c6aa304f03",
    "COFF": "cb8ea2e236567c95ea2148d678ae70947ca65e6fe6b19e128a991a77f9c6cb13",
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
    for name in ("residency.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/residency", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("residency.c", (work / "residency.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 432, "oracle count")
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
        run(host + flags + ["residency.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "residency.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("n != 96", "n != 98", 4),
        ("profile != 1", "profile > 1", 1),
        ("profile != 1", "profile < 1", 1),
        ("!hz", "hz <= 1", 4),
        ("row >= 3", "row >= 2", 4),
        ("field >= 4", "field >= 3", 4),
        ("i<3", "i<2", 3),
        ("little(p+32*i,4) != tags[i]", "(i<2 && little(p+32*i,4) != tags[i])", 2),
        ("!tags[i]", "tags[i] == UINT32_MAX", 3),
        ("j<i", "j+1<i", 3),
        ("32*i", "31*i", 4),
        ("32*row", "31*row", 4),
        ("record+4,4", "record+3,4", 4),
        ("record+8*field,8", "record+8*field,4", 4),
        ("record+8*field", "record+7*field", 4),
        (" / hz", " / ((uint64_t)hz+1)", 4),
        ("8*i", "7*i", 4),
        ("<< (8*i)", ">> (8*i)", 4),
        ("return 1;", "return 0;", 4),
    ]:
        with mutant(work / "residency.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "residency.c", "/Foresidency.obj"], work)
    obj = (work / "residency.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "residency.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "residency.obj"], work)
    check(symbols.split() == ["venus_sleep_stat"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
