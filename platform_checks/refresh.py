"""Read-only V03 timing evidence. No packet contents in output."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from platform_checks import selection
from tools import boot, panel, touch, ufs
from tools.ufs import check

KEY = "qcom,mdss-dsi-timing-switch-command"
PINS = {
    60: "4c19f84707b85083fdd1df7e685fef51f044adc93e55d6e21ba4004cb0867020",
    120: "45b6bf1ce3e9d42a6c5c3bec49dd077f6980efe4a76189ea511156386097081f",
}


def adds_dms(equal, vrr, poms, dynamic, changed, splash):
    """Only the inner DRM condition after mode validation and state checks."""
    check(all(type(x) is bool for x in (equal, vrr, poms, dynamic, changed, splash)),
          "unknown state")
    return not (equal or vrr or poms or dynamic) and (not changed or splash)


def sizes(data):
    check(type(data) is bytes and 0 < len(data) <= 1024, "extent")
    pos, result = 0, []
    while pos < len(data):
        check(len(data) - pos >= 7, "partial header")
        size = int.from_bytes(data[pos+5:pos+7], "big")
        pos += 7
        check(0 < size <= len(data) - pos, "payload length")
        result.append(size)
        pos += size
    return result


def capabilities(base):
    check(base.get("qcom,mdss-dsi-panel-mode-switch") == b"", "panel switch")
    absent = {"qcom,dynamic-mode-switch-enabled", "qcom,mdss-dsi-pan-enable-dynamic-fps",
              "qcom,dsi-dyn-clk-enable", "qcom,mdss-dsi-qsync-min-refresh-rate",
              "mi,mdss-dsi-panel-bl-dfps-enabled"}
    check(absent.isdisjoint(base), "capability change")


def verify(modes, pins):
    check(set(modes) == {60, 120}, "rate set")
    for hz, props in modes.items():
        check(props.get(KEY+"-state") == b"dsi_lp_mode\0", "switch state")
        data = props.get(KEY)
        check(sizes(data) == [3, 2, 2, 3], "packet layout")
        check(sha256(data).hexdigest() == pins[hz], "switch identity")
    return sorted(modes)


def audit(samples, merged):
    inputs = [(samples, "venus-android.dtb", ufs.PINS["venus-android.dtb"])]
    inputs.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
    rows = {}
    for folder, name, pin in inputs:
        data = ufs.verify(boot.read(folder, name), pin)
        check(touch.compare(data)["panel"] == panel.PANEL, "panel reference")
        tree, = ufs.forest(data)
        selection.compare(tree)
        order = panel.profile(tree)
        capabilities(tree[panel.PANEL])
        modes = {}
        for child in order:
            props = tree[panel.ROOT_TIMING + child]
            rate, = ufs.cells(props[panel.DSI+"panel-framerate"])
            check(rate not in modes, "duplicate rate")
            modes[rate] = props
        rates = verify(modes, PINS)
        changed = sum(a != b for a, b in zip(modes[60][KEY], modes[120][KEY]))
        check(changed == 1, "pair difference")
        rows[name] = dict(sha256=pin, traversal_hz=list(modes), verified_hz=rates,
                          different_bytes=changed)
    return dict(trees=rows, switch_sha256=PINS, active_mode="UNKNOWN", windows="NOT_RUN",
                physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.merged), indent=2, sort_keys=True))
