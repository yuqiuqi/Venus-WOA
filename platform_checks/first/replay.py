"""A11. Compare first interrupt assertion observations from isolated fixtures."""
import argparse
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, buttons, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import check, verify


def cases():
    # Role order: power, volume up, volume down. Independent of resource order.
    usages = [(1, 129), (12, 233), (12, 234)]
    pins = [(7, 1), (198, 0), (6, 0)]
    for roles, order, package in product(permutations(range(3)), permutations(range(3)),
                                         ((7, 6), (6, 7))):
        v = [0, 1, 0, 1, 13]
        for role in roles:
            v.extend((1, order.index(role), 1, *usages[role]))
        for role in order:
            v.extend(pins[role])
        v.extend((0x504d3031, 0, 3, *package))
        for power, up, down in product((0, 1), repeat=3):
            levels = (power, up, down)
            result = (1-power) + 2*up + 4*(1-down)
            yield v + [levels[j] for j in order], result


def emit():
    base = next(cases())[0]
    for row, result in cases():
        yield "{{" + ",".join(map(str, row)) + f"}},{result}}},\n"
    for index in range(len(base)):
        for value in (2**64-1, base[index] ^ (1 << 32)):
            row = base.copy()
            row[index] = value
            yield "{{" + ",".join(str(v)+"ULL" for v in row) + "},-1},\n"
    for index, value in [(20, 8), (21, 0), (26, 0x47494f30), (27, 1), (28, 1),
                         (29, 6), (30, 7), (29, 198), (30, 320), (31, 2), (32, 2), (33, 2)]:
        row = base.copy()
        row[index] = value
        yield "{{" + ",".join(map(str, row)) + "},-1},\n"


def projection(text):
    buttons.projection(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    provider = interfaces.block(clean, "Device", "PM01")
    method = interfaces.block(provider, "Method", "_DSM, 4, NotSerialized")
    boot.sequence(method, "ToBuffer (Arg0)", 'ToUUID ("4f248f40-d5e2-499f-834c-27758ea1cd3f")',
                  "ToInteger (Arg2)", "_T_1 == Zero", "Return (Buffer (One) { 0x03 })",
                  "_T_1 == One", "Return (Package (0x02) { 0x07, 0x06 })")
    device = interfaces.block(clean, "Device", "BTNS")
    verify(provider.encode(), "ec3e4af01b7ecc51da686a0bdd6e3d70c037523372303d99be21275c89af0ff7")
    verify(device.encode(), "d36e3c5e6d35a170854368745cf706853a5e771159c739b43ec45e8b476b859a")
    return clean


def private(samples):
    data = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], p)
        text = (p / "ref.dsl").read_text()
    clean = projection(text)
    for marker in ("4f248f40-d5e2", "ToInteger (Arg2)", "Return (Buffer (One) { 0x03 })",
                   "0x07, 0x06", "fa6bd625-9ce8", "0x00C6", "QCOM1A2D", "ACPI0011"):
        reject(projection, clean.replace(marker, "changed"))
    print("PM01 and BTNS, eight altered disassemblies rejected")


PINS = {
    "first.c": "a2571d27eb477fddbfcc29bad2805a38bc7c61f7883960b7775cfb1c53fdd28b",
    "matrix.c": "f70e25aee4b7000c997d157b8ba38543350c54a6c16e80e6e03749f1e00ebf09",
    "oracle.inc": "0115ee7ffc5d6eddf44453f48cda0af08b3777080a9d4b79548a2aafbb173a73",
    "guest": "ad01f16e99d03ef14eec7d3f89b0de251958adf57633d7ef27d47024c97116b1",
    "buttons.obj": "3d35cde9b32e80c25e2642ff8ff154553f0c1bcdeacef495b783add38f22ffe8",
    "first.obj": "ecaa753abb2b5ad80cb717128fd3a873fc5bdc358ffd3131e1c214d9899f7dcf",
    "polarity.obj": "17284e9a52503b927dcd42e739e61dba57c74a01bc1bad20079295c01ef7957d",
    "trio.dll": "5215d8a07ba08ba0f654ac462465e43ad8ce80e28ae702e6ad1043a4c4c70b43"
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
    for folder, name, digest in [
        ("tools", "buttons.c", "426a03d673f0f262a117e9ef752ebe3e9b8371308165477d45686ef08fdd47bc"),
        ("tools", "buttons.h", "0d3f7a7fd3e1e56cef4c138dc52835cccd895c7e14c0577ca49992ed2d1f71df"),
        ("contracts/polarity", "polarity.c",
         "9c55df2d720e9346c7eb7937de68efd25aa6b63d7b4e0fe6348eea90646d67b0"),
    ]:
        (work / name).write_bytes(verify(boot.read(ROOT / folder, name), digest))
    for name in ("first.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/first", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("first.c", (work / "first.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 656, "oracle count")
    lines.reverse()
    print("Oracle", pinned("oracle.inc", vectors))
    reject(lambda data: pinned("oracle.inc", data), b"".join(lines))
    (work / "oracle.inc").write_bytes(vectors)
    flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-std=c11"]
    host = ["gcc", "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all"]
    guest = ["clang", "--target=aarch64-linux-gnu", "-ffreestanding"]
    for compiler, obj in [(host, "host.o"), (guest, "guest.o")]:
        run(compiler + flags + ["-c", "matrix.c", "-o", obj], work)

    def test(code):
        run(host + flags + ["first.c", "buttons.c", "polarity.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "first.c", "buttons.c", "polarity.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("guest", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("n != 34", "n != 36", 2),
        ("v, 26) != 0", "v, 26) < 0", 3),
        ("v, 26) != 0", "v, 26) > 0", 3),
        ("v[26] != 0x504d3031", "v[26] == 0", 3),
        ("v[27] != 0", "v[27] > UINT64_C(4294967296)", 3),
        ("v[28] != 3", "(unsigned)v[28] != 3", 3),
        ("v[29] == 7", "v[29] != 6", 3),
        ("v[30] == 6", "v[30] != 7", 3),
        ("v[29] == 6", "v[29] == 8", 3),
        ("v[30] == 7", "v[30] == 8", 3),
        ("i<3", "i<2", 3),
        ("v[31+i] > 1", "v[31+i] > 2", 3),
        ("20+2*i", "20+i", 2),
        ("v+29, 2", "v+29, 1", 2),
        ("v[31+i] !=", "v[31+i] ==", 2),
        ("7 ? 1", "7 ? 2", 3),
        ("198 ? 2", "198 ? 1", 3),
        (": 4;", ": 2;", 3),
        ("diff |=", "diff =", 3),
    ]:
        with mutant(work / "first.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    for name in ("first", "buttons", "polarity"):
        run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
             "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
             "/clang:-ffreestanding", "/c", name+".c", "/Fo"+name+".obj"], work)
        obj = name+".obj"
        data = (work / obj).read_bytes()
        check(data[:2] == b"\x64\xaa", "ARM64 COFF")
        refs = ["venus_active_both", "venus_button_diff"] if name == "first" else []
        check(run(["llvm-nm", "--undefined-only", "--just-symbol-name", obj], work).split()
              == refs, "dependency")
        print(obj, pinned(obj, data))
    link = ["lld-link", "/machine:arm64", "/dll", "/noentry", "/nodefaultlib",
            "/timestamp:0", "/wx", "/noimplib", "/out:trio.dll", "/export:venus_first_irq",
            "first.obj"]
    for obj, missing in [("buttons.obj", "venus_active_both"), ("polarity.obj", "venus_button_diff")]:
        diag = run(link + [obj], work, rc=1)
        header = "lld-link: error: undefined symbol: " + missing + "\n"
        refs = ">>> referenced by first.obj:(venus_first_irq)\n" * (3 if obj == "buttons.obj" else 1)

        def exact(output):
            check(output == header + refs, "omission diagnostic")

        exact(diag)
        check(not (work/"trio.dll").exists(), "unexpected image")
        for fault in (diag.replace(missing, missing + "_extra"),
                      diag + "lld-link: error: unrelated\n",
                      diag.replace("venus_first_irq", "unrelated"), header):
            reject(exact, fault)
    run(link + ["buttons.obj", "polarity.obj"], work)
    info = run(["llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports",
                "trio.dll"], work)
    check("Machine: IMAGE_FILE_MACHINE_ARM64 " in info and "AddressOfEntryPoint: 0x0\n" in info
          and "Import {" not in info and info.count("Export {") == 1 and
          "Name: venus_first_irq\n" in info, "PE")
    print("Diagnostic PE", pinned("trio.dll", (work/"trio.dll").read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, metavar="SAMPLES")
    args = parser.parse_args()
    if args.private:
        private(args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
