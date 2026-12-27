"""Trace two distinct DSI references in pinned Venus device trees."""
import argparse
import json
from pathlib import Path

from tools import boot, panel, touch, ufs
from tools.ufs import check

HOST = "/soc/qcom,dsi-display-primary"
TOUCH = "/soc/spi@a8c000/fts@0"
MDP = panel.PANEL.rsplit("/", 1)[0]
SIM = MDP + "/qcom,mdss_dsi_prim_sim_video"
DEFAULT = "qcom,dsi-default-panel"


def profile(tree, path, mode, expected):
    leaf = path.rsplit("/", 1)[1]
    matches = [p for p in tree if p.rsplit("/", 1)[-1].split("@")[0] == leaf]
    check(matches == [path], "ambiguous panel name")
    props = tree[path]
    check("status" not in props and ufs.string(props[panel.DSI+"panel-type"]) == mode,
          "panel identity")
    prefix = path + "/qcom,mdss-dsi-display-timings/"
    names = {p[len(prefix):] for p in tree if p.startswith(prefix) and "/" not in p[len(prefix):]}
    check(names == set(expected), "timing names")
    rows = []
    for name in sorted(names):
        timing = tree[prefix+name]
        row = []
        for field in ("width", "height", "framerate"):
            value, = ufs.cells(timing[panel.DSI+"panel-"+field])
            row.append(value)
        check(tuple(row) == expected[name], "timing mismatch")
        rows.append(row)
    return [path, mode, rows]


def compare(tree):
    try:
        refs = ufs.index(tree)
        host = tree[HOST]
        check(host["label"] == b"primary\0" and host["compatible"] == b"qcom,dsi-display\0"
              and "status" not in host, "primary")
        check(touch.target(refs, host["qcom,mdp"]) == MDP, "MDP")
        default = touch.target(refs, host[DEFAULT])
        linked = touch.target(refs, tree[TOUCH]["panel"])
        check(default == SIM and linked == panel.PANEL, "reference drift")
        return dict(default=profile(tree, default, "dsi_video_mode", {"timing@0": (1080, 1920, 60)}),
                    touch=profile(tree, linked, "dsi_cmd_mode",
                                  {"timing@0": (1440, 3200, 120), "timing@1": (1440, 3200, 60)}),
                    installed="UNKNOWN")
    except KeyError as error:
        raise ValueError("missing reference or property") from error


def audit(samples, merged):
    inputs = [(samples, "venus-android.dtb", ufs.PINS["venus-android.dtb"])]
    inputs.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
    rows = {}
    for folder, name, pin in inputs:
        data = ufs.verify(boot.read(folder, name), pin)
        check(touch.compare(data)["panel"] == panel.PANEL, "touch path")
        tree, = ufs.forest(data)
        order = panel.profile(tree)
        result = compare(tree)
        faults = [
            (HOST, DEFAULT, tree[TOUCH]["panel"]),
            (HOST, "qcom,mdp", tree[HOST][DEFAULT]),
            (TOUCH, "panel", tree[HOST][DEFAULT]),
            (SIM, panel.DSI+"panel-type", b"dsi_cmd_mode\0"),
            (SIM+"/qcom,mdss-dsi-display-timings/timing@0",
             panel.DSI+"panel-width", panel.word(1440)),
        ]
        for path, key, value in faults:
            try:
                compare({**tree, path: {**tree[path], key: value}})
            except ValueError:
                continue
            raise AssertionError("accepted drift " + key)
        rows[name] = dict(result, sha256=pin, rejected=len(faults), touch_child_order=order)
    return dict(trees=rows, windows="NOT_RUN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.merged), indent=2, sort_keys=True))
