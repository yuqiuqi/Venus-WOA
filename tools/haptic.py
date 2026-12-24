"""Compare pinned S07 child declarations without exporting their contents."""
import argparse
from hashlib import sha256
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from . import boot, ufs
from .reverse_review import ROOT, mutant, run
from .ufs import check

KEYS = [(p, i) for p, limit in enumerate((6, 10)) for i in range(limit)]
PROFILES = [
    ("/fragment@8/__overlay__/qcom,pm8350b@3", "/soc/qcom,spmi@c440000/qcom,pm8350b@3",
     "/qcom,hv-haptics@f000", b"qcom,hv-haptics\0", (0xf000, 0xf100, 0xf200)),
    ("/fragment@114/__overlay__", "/soc/i2c@998000",
     "/aw8697_haptic@5A", b"awinic,aw8697_haptic\0", (0x5a,)),
]


def inventory(tree, raw, labels):
    result = []
    for p, profile in enumerate(PROFILES):
        overlay, full, node, compat, registers = profile
        path = (overlay if raw else full) + node
        parent = tree.get(path, {})
        check(parent.get("compatible") == compat and parent.get("status") == b"ok\0"
              and ufs.cells(parent.get("reg", b"")) == registers, "provider")
        for name, props in tree.items():
            prefix, _, leaf = name.rpartition("/")
            if prefix != path:
                continue
            if p == 0 and leaf == "qcom,hap-swr-slave-reg":
                check("qcom,effect-id" not in props, "unexpected ID")
                continue
            check("status" not in props and len(props.get("qcom,effect-id", b"")) == 4,
                  "child format")
            identity = tuple(sorted(props.items()))
            label = labels.setdefault(identity, len(labels))
            result.append((p, ufs.cells(props["qcom,effect-id"])[0], label))
    check(sorted(r[:2] for r in result) == KEYS, "effect inventory")
    return result


def oracle(pair):
    maps = []
    for group in pair:
        mapped = {(p, i): token for p, i, token in group}
        if len(group) != 16 or sorted(mapped) != KEYS:
            return -1
        maps.append(mapped)
    return sum(1 << j for j, k in enumerate(KEYS) if maps[0][k] != maps[1][k])


def private(samples, merged):
    raw = ufs.overlay(ufs.verify(boot.read(samples / "stock-selective", "dtbo.img"),
                                 ufs.PINS["stock-selective/dtbo.img"]))
    ref = ufs.verify(boot.read(samples, "venus-android.dtb"), ufs.PINS["venus-android.dtb"])
    labels = {}
    views = []
    for n, data in enumerate([raw, ref, *(ufs.verify(boot.read(merged, f"m{i}.dtb"), d)
                                         for i, d in enumerate(boot.MERGED))]):
        tree, = ufs.forest(data)
        rows = inventory(tree, n == 0, labels)
        for p, limit in enumerate((6, 10)):
            ids = [i for provider, i, _ in rows if provider == p]
            check(ids == list(range(limit))[::1 if n < 2 else -1], "order")
        views.append(rows)
    pairs = [(views[0], view) for view in views[1:]]
    check(len(pairs) == 4 and all(oracle(pair) == 0 for pair in pairs), "child differences")
    print("S07 five pinned views agree by provider and ID. Three merged views reverse both lists.")
    return pairs


def synthetic():
    rng = Random(8697)
    base = [(p, i, j) for j, (p, i) in enumerate(KEYS)]
    yield base, base[::-1]
    # Invalid keys that still occupy the same dense slot in a lax implementation.
    for invalid in [(2, 0, 6), (0, 6, 6)]:
        changed = base.copy()
        changed[6] = invalid
        yield changed, base
        yield base, changed
    for _ in range(256):
        left = rng.sample(base, 16)
        right = rng.sample(base, 16)
        yield left, [(p, i, t if rng.randrange(2) else 0xffffffff) for p, i, t in right]
    for j in range(16):
        for k in range(16):
            changed = base.copy()
            changed[j] = base[k]
            yield changed, base
            yield base, changed
        for field in range(3):
            for bit in range(32):
                row = list(base[j])
                row[field] ^= 1 << bit
                changed = base.copy()
                changed[j] = tuple(row)
                yield changed, base
                yield base, changed



def extraction_tests():
    tree = {}
    for p, limit in enumerate((6, 10)):
        _, full, node, compat, regs = PROFILES[p]
        path = full + node
        tree[path] = {"compatible": compat, "reg": b"".join(x.to_bytes(4, "big") for x in regs),
                      "status": b"ok\0"}
        for i in range(limit):
            tree[f"{path}/{i}"] = {"qcom,effect-id": i.to_bytes(4, "big"), "test": bytes([p])}
    labels = {}
    left = inventory(tree, False, labels)
    child = path + "/0"
    changed = {**tree, child: {**tree[child], "test": b"other"}}
    check(oracle((left, inventory(changed, False, labels))) == 64, "changed child")
    for key, prop, value in [(path, "status", b"disabled\0"), (path, "reg", bytes(4)),
                             (path, "compatible", b"other\0"), (child, "status", b"disabled\0"),
                             (child, "qcom,effect-id", bytes(3)), (child, "qcom,effect-id", bytes(8)),
                             (child, "qcom,effect-id", (1).to_bytes(4, "big")),
                             (child, "qcom,effect-id", bytes([255]) * 4),
                             (child, None, None)]:
        bad = tree.copy()
        if prop is None:
            del bad[key]
        else:
            bad[key] = {**tree[key], prop: value}
        try:
            inventory(bad, False, {})
        except ValueError:
            continue
        raise ValueError("accepted malformed declaration")


def generate(work, pairs):
    lines = []
    for pair in [*synthetic(), *pairs]:
        data = ",".join(f"{x}u" for table in pair for row in table for x in row)
        lines.append("{{" + data + "}," + str(oracle(pair)) + "}")
    content = ("static const struct { uint32_t values[96]; int expected; } rows[] = {\n"
               + ",\n".join(lines) + "\n};\n").encode()
    (work / "haptic.inc").write_bytes(content)
    print(len(lines), "cases", sha256(content).hexdigest())



def matrix(work, pairs):
    extraction_tests()
    generate(work, pairs)
    sources = ["tools/haptic.c", "tests/haptic_matrix.c"]
    for name in [*sources, "tools/haptic.h", "tests/linux_start.S"]:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())

    run(["gcc", "-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-fsanitize=undefined,bounds-strict,object-size", "-fno-sanitize-recover=all",
         "-c", sources[1], "-o", "matrix.o"], work)

    def test(rc):
        flags = ["-I.", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
        run(["gcc", *flags, "-fsanitize=undefined,bounds-strict,object-size",
             "-fno-sanitize-recover=all", sources[0], "matrix.o", "-o", "host"], work)
        run(["./host"], work, rc=rc)
        for i, source in enumerate(sources + ["tests/linux_start.S"]):
            if i and (work / f"{i}.o").exists():
                continue
            opts = flags + ["-ffreestanding"] if i < 2 else []
            run(["clang", "--target=aarch64-linux-gnu", *opts, "-c", source, "-o", f"{i}.o"], work)
        run(["ld.lld", "-static", "-e", "_start", "0.o", "1.o", "2.o", "-o", "guest"], work)
        run(["qemu-aarch64", "guest"], work, rc=rc)
        return sha256((work / "guest").read_bytes()).hexdigest()

    restored = test(0)
    for before, after, rc in [
            ("count != 96", "count < 96", 3), ("count != 96", "count > 96", 3),
            ("provider > 1", "provider > 2", 4), ("id >= 6", "id > 6", 4),
            ("id >= 10", "id >= 9", 5), ("seen & bit", "seen & 0u", 4),
            ("index = 6 + id", "index = 5 + id", 5),
            ("diff |=", "diff =", 5), ("!= r[2]", "== r[2]", 5)]:
        with mutant(work / sources[0], before, after):
            test(rc)
    check(test(0) == restored, "restore mismatch")
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc", "/Brepro",
         "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX", "/clang:-ffreestanding",
         "/c", sources[0], "/Fohaptic.obj"], work)
    expected = ("31c9488d5a709689ca3ad2351e33abfcbaf38ee82eefce5288bff3caf97c93fd" if pairs else
                "b9feb6897f05ce91410f827acdd53c8b1bc8f207d5f918e1a8aa0488242ecc55")
    check(restored == expected, "guest drift")
    ufs.verify(boot.read(work, "haptic.obj"),
               "0d8edd59c023ba7f2a4ce8b9a6b86cc758ba5450d7424fda33396319cc6c2116")
    check("Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)" in
          run(["llvm-readobj", "--file-headers", "haptic.obj"], work), "machine")
    print("COFF", sha256(boot.read(work, "haptic.obj")).hexdigest(), "ELF", restored)
    symbols = run(["llvm-nm", "--extern-only", "haptic.obj"], work).split()
    check(symbols == ["U", "__security_check_cookie", "U", "__security_cookie",
                      "00000000", "T", "venus_haptic_diff"], "symbols")
    print("Two unresolved security symbols. Link blocked. Windows NOT_RUN, physical NOT_TESTED.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp), private(*args.private) if args.private else [])
