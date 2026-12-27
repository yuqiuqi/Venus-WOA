"""P08. Project idle hierarchy timing only. No firmware calls or power controls."""
import argparse
from hashlib import sha256
from pathlib import Path
import platform
import re
from itertools import product
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from tools import boot, idle, interfaces, ufs
from tools.platform_probe import architecture
from tools.reverse_review import ROOT, mutant, run
from tools.ufs import cells, check, verify



# Local timing projection in microseconds. Rows omit hardware entry values.
LEAVES = [
    [(0, 0, 1, 0), (400, 100, 0, 1), (3850, 860, 1, 1), (3950, 910, 1, 2)],
    [(0, 0, 1, 0), (400, 100, 0, 1), (3990, 1000, 1, 1), (4490, 1500, 1, 2)],
]
CLUSTER = [(5900, 3000, 0, 0), (6000, 3300, 1, 1)]
SYSTEM = (9500, 6000, 1, 0)
MAX = 2**32 - 1


def expected(rows, ordinal):
    caps = [2, 1, 0]
    if ordinal not in (1, 2) or any(r[2] > 1 or r[3] > caps[i] for i, r in enumerate(rows)):
        return (-1, -1)
    if any(not r[2] for r in rows) or rows[0][3] < ordinal or (len(rows) == 3 and not rows[1][3]):
        return (-2, -2)
    wake = sum(r[1] for r in rows)
    if wake > MAX:
        return (-1, -1)
    return max(r[0] for r in rows), wake


def cases():
    for leaves, (ordinal, cluster), include in product(LEAVES, enumerate(CLUSTER, 1), (False, True)):
        for leaf in leaves:
            rows = [leaf, cluster] + ([SYSTEM] if include else [])
            yield rows, ordinal
            for i, row in enumerate(rows):
                for j in range(4):
                    for v in (0, 1, 2, 3, MAX):
                        altered = rows.copy()
                        altered[i] = row[:j] + (v,) + row[j+1:]
                        yield altered, ordinal
    for flags in product((0, 1), repeat=3):
        for parent, limit, next_limit in product((1, 2), (0, 1, 2), (0, 1)):
            yield [(1, 2, flags[0], limit), (3, 4, flags[1], next_limit),
                   (5, 6, flags[2], 0)], parent
    for a, b, c in product((0, 1, MAX-1, MAX), repeat=3):
        rows = [(7, a, 1, 2), (6, b, 1, 1), (5, c, 1, 0)]
        yield rows[:2], 2
        yield rows, 2


def emit():
    for rows, ordinal in cases():
        fields = [str(value)+"u" for row in rows for value in row]
        minimum, wake = expected(rows, ordinal)
        yield "{{" + ",".join(fields) + f"}},{len(fields)},{ordinal},{minimum}LL,{wake}LL}},\n"


def number(s):
    return int({"Zero": "0", "One": "1"}.get(s, s), 0)


def hierarchy(clean):
    system = interfaces.block(clean, "Device", "SYSM")
    cluster = interfaces.block(system, "Device", "CLUS")
    check(clean.count("Name (_LPI,") == 10 and system.count("Name (_LPI,") == 10
          and cluster.count("Name (_LPI,") == 9, "nesting")
    pattern = re.compile(r"Package \(0x0A\) \{ " + (f"({idle.NUMBER}), " * 7)
                         + re.escape(idle.EMPTY * 2) + r'"([^"]+)" \}')
    for scope, uid, shape, states, names, values, flags in [
        (system, "0x00100000", "0x04) { Zero, 0x01000000, One", [SYSTEM],
         ["platform.DRIPS"], [0xc300], [32]),
        (cluster, "0x10", "0x05) { Zero, 0x01000000, 0x02", CLUSTER,
         ["L3Cluster.D2", "L3Cluster.D4"], [0x20, 0x40], [0, 0])
    ]:
        prefix = scope.split("Device (", 1)[0].rstrip()
        check('Name (_HID, "ACPI0010" )' in prefix and f"Name (_UID, {uid})" in prefix,
              "container")
        parts = prefix.split("Name (_LPI, Package (" + shape + ", ")
        check(len(parts) == 2, "parent shape")
        tail = parts[1]
        for j, (minimum, wake, enabled, limit) in enumerate(states):
            m = pattern.match(tail)
            check(m and m[8] == names[j] and [number(v) for v in m.groups()[:7]] ==
                  [minimum, wake, enabled, flags[j], 0, limit, values[j]], "parent fields")
            tail = tail[m.end():]
            if j+1 < len(states):
                check(tail.startswith(", "), "parent separator")
                tail = tail[2:]
        check(tail == " })", "parent extent")
    for uid in range(8):
        body = interfaces.block(cluster, "Device", f"CPU{uid}")
        entries = list(idle.STATE.finditer(body))
        check(len(entries) == 4, "local count")
        for i, m in enumerate(entries):
            cells = tuple(number(v) for v in m.groups()[:6])
            check(cells[:3] + cells[5:] == LEAVES[uid//4][i], "local fields")


def board(tree):
    idle.rail(tree)
    node = "/soc/qcom,lpm-levels/qcom,pm-cluster@0"
    prop = tree[node]
    check(cells(prop["qcom,psci-mode-shift"]) == (4,) and
          cells(prop["qcom,psci-mode-mask"]) == (4095,), "cluster shape")
    keys = [node + f"/qcom,pm-cluster-level@{j}" for j in range(3)]
    check([k for k in tree if k.startswith(node + "/qcom,pm-cluster-level@")] == keys,
          "level order")
    for i, (name, minimum, entry, leave, mode) in enumerate([
            ("l3-wfi", 99, 48, 51, 1), ("l3-pc", 6118, 2752, 3048, 4),
            ("llcc-off", 9987, 3263, 6562, 3124)]):
        p = tree[keys[i]]
        check(p["idle-state-name"] == name.encode()+b"\0" and
              p["compatible"] == b"arm,idle-state\0", "name")
        for key, value in [("reg", i), ("min-residency-us", minimum),
                           ("entry-latency-us", entry), ("exit-latency-us", leave),
                           ("qcom,psci-mode", mode), ("arm,psci-suspend-param", mode << 4)]:
            check(cells(p[key]) == (value,), key)
        check(p.get("qcom,is-reset") == (b"" if i else None)
              and p.get("qcom,notify-rpm") == (b"" if i == 2 else None)
              and p.get("qcom,min-child-idx") == (b"\0\0\0\1" if i else None), "constraints")
    return keys


def private(samples, merged):
    data = verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], p)
        text = (p / "ref.dsl").read_text()
    idle.local_states(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    hierarchy(clean)
    for marker in ("0xC300", "L3Cluster.D2", "0x0CE4", "0x251C", "KryoPrime3.C3", "0x0F0A"):
        reject(hierarchy, clean.replace(marker, "changed"))
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(raw, digest))
        keys = board(tree)
        for key in keys:
            for field in ("reg", "min-residency-us", "entry-latency-us", "exit-latency-us",
                          "qcom,psci-mode", "arm,psci-suspend-param"):
                reject(board, {**tree, key: {**tree[key], field: b""}})
        reject(board, {**tree, keys[0]: {**tree[keys[0]], "qcom,notify-rpm": b""}})
    print("Four trees and DSDT, 82 negatives")


PINS = {
    "parent.c": "80373cc50d726eaeeb25dd41b37a73057226eea57870395044837f576b11dc09",
    "matrix.c": "4c5001cfceafccf01000e6413dd1d65538d6d4471fbbe58d59e37f1c8f2a2b99",
    "oracle": "ec7522ed3993fe7cd71afba0dffddeb74ba8d1fdb4fd8d6d220cbd2eba270b52",
    "ELF": "5ec25e602d34b812aedc8f30589242f5dd9ef38f5d63f6e87ee0807c94b4e5de",
    "COFF": "c81a5e5e1684e1513fbe695efec67cca3d9078f1cd09847ff513c6d8e035c9e2",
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
    for name in ("parent.c", "matrix.c"):
        (work / name).write_bytes(boot.read(ROOT / "platform_checks/parent", name))
    (work / "linux_start.S").write_bytes(boot.read(ROOT / "tests", "linux_start.S"))
    pinned("matrix.c", (work / "matrix.c").read_bytes())
    pinned("parent.c", (work / "parent.c").read_bytes())
    vectors = "".join(emit()).encode("ascii")
    lines = vectors.splitlines(keepends=True)
    check(len(lines) == 1856, "oracle count")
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
        run(host + flags + ["parent.c", "host.o", "-o", "host"], work)
        architecture((work / "host").read_bytes(), 62)
        run(["./host"], work, rc=code)
        run(guest + flags + ["-nostdlib", "-static", "-fuse-ld=lld", "-Wl,-e,_start",
                             "guest.o", "parent.c", "linux_start.S", "-o", "guest"], work)
        elf = (work / "guest").read_bytes()
        architecture(elf, 183)
        if code == 0:
            pinned("ELF", elf)
        run(["qemu-aarch64", "guest"], work, rc=code)
        return sha256(elf).hexdigest()

    before = test(0)
    for old, new, code in [
        ("count != 8", "count != 12", 2),
        ("count != 12", "count != 8", 2),
        ("cluster < 1", "cluster > 10", 1),
        ("cluster > 2", "cluster > 3", 1),
        ("metric > 1", "metric > 2", 1),
        ("p[2] > 1", "p[2] > 2", 4),
        ("p[3] > 2", "p[3] > 3", 4),
        ("p[6] > 1", "p[6] > 2", 4),
        ("p[7] > 1", "p[7] > 2", 4),
        ("p[10] > 1", "p[10] > 2", 4),
        ("|| p[11]", "|| p[11] > 1", 4),
        ("!p[2]", "p[2] == 2", 4),
        ("!p[6]", "p[6] == 2", 4),
        ("!p[7]", "p[7] == 2", 4),
        ("!p[10]", "p[10] == 2", 4),
        ("p[3] < cluster", "p[3] <= cluster", 2),
        ("p[3] < cluster", "p[3] < 1", 3),
        ("p[i] > minimum", "p[i] < minimum", 2),
        ("wake += p[i+1]", "wake = p[i+1]", 2),
        ("wake > UINT32_MAX", "wake >= UINT32_MAX", 4),
        ("wake > UINT32_MAX", "wake > UINT64_C(0x100000000)", 4),
        ("return metric ?", "return !metric ?", 2),
    ]:
        with mutant(work / "parent.c", old, new):
            test(code)
    check(test(0) == before, "restoration")
    print("Linux ARM64 ELF", before)
    run(["clang", "--driver-mode=cl", "--target=aarch64-pc-windows-msvc",
         "/Brepro", "/O2", "/Gy-", "/Zl", "/std:c11", "/W4", "/WX",
         "/clang:-ffreestanding", "/c", "parent.c", "/Foparent.obj"], work)
    obj = (work / "parent.obj").read_bytes()
    check(obj[:2] == b"\x64\xaa", "ARM64 COFF")
    check(not run(["llvm-nm", "--undefined-only", "parent.obj"], work).strip(), "undefined")
    symbols = run(["llvm-nm", "--extern-only", "--defined-only", "--just-symbol-name",
                   "parent.obj"], work)
    check(symbols.split() == ["venus_idle_us"], "exports")
    print("Windows-target ARM64 COFF", pinned("COFF", obj))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--private", type=Path, nargs=2, metavar=("SAMPLES", "MERGED"))
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp).resolve())
