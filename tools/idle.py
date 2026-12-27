"""Read only the pinned P08 local idle declarations. No power-state requests."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from . import boot, cpu, ufs
from .ufs import cells, check, verify

NUMBER = r"(?:Zero|One|0x[0-9A-F]{1,8})"
EMPTY = "ResourceTemplate () { Register (SystemMemory, 0x00, 0x00, 0x0000000000000000, ,) }, "
STATE = re.compile(
    r"Package \(0x0A\) \{ " + (f"({NUMBER}), " * 6) +
    r"ResourceTemplate \(\) \{ Register \(FFixedHW, 0x20, 0x00, 0x([0-9A-F]{16}), 0x03, \) \}, " +
    re.escape(EMPTY * 2) + r'"(Kryo(?:Gold|Prime)[0-3]\.C[1-4])" \}')
HEADER = "Name (_LPI, Package (0x07) { Zero, Zero, 0x04, "


def local_states(text):
    cpu.namespace(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    result = []
    for i in range(8):
        block = clean.split(f"Device (CPU{i}) ", 1)[1].split("Device (", 1)[0]
        check(block.count(HEADER) == 1, "local package")
        tail = block.split(HEADER)[1]
        prefix = ("KryoGold" if i < 4 else "KryoPrime") + str(i % 4)
        for level in range(1, 5):
            match = STATE.match(tail)
            check(match and match[8] == f"{prefix}.C{level}", "local state shape")
            tail = tail[match.end():]
            if level < 4:
                check(tail.startswith(", "), "separator")
                tail = tail[2:]
                continue
            check(tail.startswith(" })"), "package end")
            fields = [int({"One": "1", "Zero": "0"}.get(s, s), 0)
                      for s in match.groups()[:6]]
            expected = [3950, 910] if i < 4 else [4490, 1500]
            check(fields == expected + [1, 1, 0, 2], "C4 fields")
            check(int(match[7], 16) == 0x40000004, "C4 FFH")
            result.append(fields[:2])
    return result


def rail(tree):
    refs = ufs.index(tree)
    result = []
    targets = []
    paths = [f"/cpus/cpu@{i*256:x}" for i in range(8)]
    check({k for k in tree if k.startswith("/cpus/cpu@") and k.count("/") == 2} ==
          set(paths), "CPU inventory")
    for i, path in enumerate(paths):
        props = tree[path]
        check(cells(props.get("reg", b"")) == (0, i*256), "CPU affinity")
        handle, = cells(props.get("cpu-idle-states", b""))
        check(handle in refs, "idle target")
        targets.append(refs[handle])
        state = tree[refs[handle]]
        check(state.get("compatible") == b"arm,idle-state\0" and
              state.get("idle-state-name") == b"rail-pc\0" and
              state.get("local-timer-stop") == b"" and "wakeup-latency-us" not in state and
              cells(state.get("arm,psci-suspend-param", b"")) == (0x40000004,), "rail profile")
        values = []
        for key in ("min-residency-us", "entry-latency-us", "exit-latency-us"):
            value, = cells(state.get(key, b""))
            values.append(value)
        check(values == ([3934, 360, 531] if i < 4 else [4488, 702, 1061]), "DT timing")
        residency, entry, leave = values
        result.append([residency, entry + leave])
    check(targets == [targets[0]]*4 + [targets[4]]*4 and targets[0] != targets[4], "idle grouping")
    return result


def compare(acpi, dt):
    check(len(acpi) == len(dt) == 8, "CPU count")
    return [dict(uid=i, acpi_us=a, dt_us=b, delta_us=[a[0] - b[0], a[1] - b[1]])
            for i, (a, b) in enumerate(zip(acpi, dt))]


def audit(root, merged):
    aml = verify(boot.read(root, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "table.aml").write_bytes(aml)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=work, timeout=30, check=True,
                       stdout=subprocess.DEVNULL)
        acpi = local_states(boot.read(work, "table.dsl").decode())
    reports = []
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(root, "venus-android.dtb")
        tree, = ufs.forest(verify(raw, digest))
        reports.append(compare(acpi, rail(tree)))
    check(len(reports) == 4 and reports == [reports[0]]*4, "DT disagreement")
    return dict(trees=4, local=reports[0], resume="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.merged), sort_keys=True))
