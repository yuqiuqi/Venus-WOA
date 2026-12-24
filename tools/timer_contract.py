"""Compare timer declarations only. No firmware calls or register access."""
import argparse
import json
from pathlib import Path
import struct

from . import boot, cpu, touch, ufs
from .ufs import cells, check, string


def flags(word, frame):
    check(0 <= word < (4 if frame else 8), "reserved timer flags")
    # Map the two ACPI bits to the generic DT interrupt sense nibble.
    sense = (1 if word & 1 else 4) << ((word >> 1) & 1)
    return sense, None if frame else bool(word & 4)


def _fields(raw):
    cpu.header(raw, "GTDT")
    core, _, record = cpu.timer(raw)
    check(raw[8] == 2 and not any(raw[44:48]) and raw[99] == 0
          and not any(raw[117:120]), "revision or reserved bytes")
    check(record[0] == 0 and record[7] < 4, "frame profile")
    rows = []
    for i, (number, word) in enumerate(zip(core[::2] + record[3:7:2],
                                          core[1::2] + record[4:7:2], strict=True)):
        frame = i >= 4
        check((32 <= number < 1020 if frame else 16 <= number < 32)
              and all(r["gsi"] != number for r in rows), "interrupt profile")
        sense, wake = flags(word, frame)
        rows.append(dict(gsi=number, sense=sense, frame=frame,
                         wake_claim=bool(record[7] & 2) if frame else wake))
    return rows


def decode(raw):
    """Strict structural subset for synthetic revision 2 records."""
    check(len(raw) == 156 and sum(raw) % 256 == 0, "extent or checksum")
    return _fields(raw)


def compare(row, spec):
    kind = 0 if row["frame"] else 1
    irq, word = cpu.irq(spec, kind)
    check(0 <= word <= 0xffff and word & 0xf in (1, 2, 4, 8)
          and word & 0xf0 == 0 and (kind or word < 16), "unexpected DT flags")
    return dict(**row, dt_intid=irq, number_equal=irq == row["gsi"],
                dt_word=word, canonical_flags=word in (1, 4),
                generic_sense_equal=(word & 15) == row["sense"])


def declarations(data, rows):
    tree, = ufs.forest(data)
    controller = touch.target(ufs.index(tree), tree["/"]["interrupt-parent"])
    check(controller == "/soc/interrupt-controller@17a00000" and
          string(tree[controller]["compatible"]) == "arm,gic-v3" and
          cells(tree[controller]["#interrupt-cells"]) == (3,), "interrupt controller")
    arch = tree["/soc/timer"]
    mem = tree["/soc/timer@17c20000"]
    frame = tree["/soc/timer@17c20000/frame@17c21000"]
    for node in (tree["/soc"], arch, mem, frame):
        check("interrupt-parent" not in node and "interrupts-extended" not in node,
              "interrupt override")
    check(string(arch["compatible"]) == "arm,armv8-timer" and
          "interrupt-names" not in arch and arch.get("always-on", b"") == b"" and
          cells(frame["frame-number"]) == (0,), "timer binding")
    pp, sp = cells(arch["interrupts"]), cells(frame["interrupts"])
    check(len(pp) == 12 and len(sp) == 6, "timer tuple count")
    specs = pp + sp
    return [compare(row, specs[3*i:3*i+3]) for i, row in enumerate(rows)], "always-on" in arch


def audit(tables, samples, merged):
    # The archival artifact fails checksum. Only a pinned copy can enter this path.
    raw = ufs.verify(boot.read(tables, "GTDT.aml"), cpu.TABLES["GTDT"])
    check(sum(raw) % 256 == 152, "reference checksum changed")
    rows = _fields(raw)
    name = "venus-android.dtb"
    reference, android_on = declarations(ufs.verify(boot.read(samples, name), ufs.PINS[name]), rows)
    stock_on = []
    for i, digest in enumerate(boot.MERGED):
        data = ufs.verify(boot.read(merged, f"m{i}.dtb"), digest)
        current, declared = declarations(data, rows)
        check(current == reference, "timer variant")
        stock_on.append(declared)
    check(android_on and stock_on == [False] * 3, "always-on declarations")
    return dict(tier="static", physical="NOT_TESTED", runtime="UNKNOWN",
                raw_checksum_valid=False, android_always_on=android_on,
                stock_always_on=stock_on,
                trees=4, timers=reference)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("tables", "samples", "merged"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.tables, args.samples, args.merged), sort_keys=True))
    except (OSError, ValueError, KeyError, struct.error) as error:
        parser.error(str(error))
