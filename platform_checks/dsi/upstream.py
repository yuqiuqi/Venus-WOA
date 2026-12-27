"""Compare pinned generic SM8350 declarations to the existing Venus DSI anchors."""
import argparse
from hashlib import sha256
from pathlib import Path
import re

from platform_checks.dsi.replay import BANK
from tools import boot
from tools.ufs import check

PINS = (("fc4ce9d4977e811c993291a3b5c8ed477b69c75e", 0),
        ("a4ef0cd7f66417865a4f16e76534d7e5d230a701", 555))


def gaps(outer, pieces):
    """Return uncovered (start, length) spans. Reject overlaps and outliers."""
    pos, size = outer
    end = pos + size
    check(pos >= 0 and size > 0 and end <= 2**32, "window")
    result = []
    for start, length in sorted(pieces):
        check(start >= pos and length > 0 and start+length <= end, "partition")
        if start > pos:
            result.append((pos, start-pos))
        pos = start+length
    if pos < end:
        result.append((pos, end-pos))
    return result


def join(parts):
    phy = BANK[6:8]
    pll = BANK[8:10]
    check(parts == [(phy[0], 0x200), (phy[0]+0x200, 0x280), pll], "PHY anchors")
    return gaps(phy, parts)


def extract(data, pin, shift):
    lines = boot.source(data, pin).splitlines(keepends=True)

    def take(start, count):
        return "".join(lines[start-1+shift:start-1+shift+count])

    parent = take(2770, 7)
    ctrl = take(2950, 7)
    phy = take(3030, 8)
    boot.sequence(parent, "GIC_SPI 83 IRQ_TYPE_LEVEL_HIGH", "interrupt-controller;",
                  "#interrupt-cells = <1>;", 'status = "disabled";')
    boot.sequence(ctrl, "mdss_dsi0:", 'reg-names = "dsi_ctrl";', "interrupt-parent = <&mdss>;",
                  "interrupts = <4>;")
    boot.sequence(phy, "mdss_dsi0_phy:", '"dsi_phy"', '"dsi_phy_lane"', '"dsi_pll"')

    def regions(text):
        return [(int(start, 16), int(size, 16)) for start, size in re.findall(
            r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>", text)]

    check(regions(ctrl) == [BANK[:2]], "controller")
    result = join(regions(phy))
    return parent+ctrl+phy, result


def compare(old, new):
    rows = []
    for root, (pin, shift) in zip((old, new), PINS, strict=True):
        data = boot.read(root, "sm8350.dtsi")
        rows.append(extract(data, pin, shift))
        try:
            extract(data+b"\n", pin, shift)
        except ValueError:
            continue
        raise AssertionError("accepted source drift")
    check(rows[0] == rows[1], "source disagreement")
    text, spans = rows[0]
    print("Selected text SHA-256", sha256(text.encode()).hexdigest())
    for start, length in spans:
        print(f"Uncovered {start:#x} length {length:#x}")
    print("Board selection UNKNOWN, Windows NOT_RUN, physical NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    compare(args.old, args.new)
