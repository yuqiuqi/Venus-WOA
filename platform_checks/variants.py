"""Check a non-unique panel identifier without selecting or configuring hardware."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from platform_checks import refresh, selection
from tools import boot, panel, touch, ufs
from tools.ufs import check

BASE = panel.PANEL
MP = selection.MDP + "/qcom,mdss_dsi_k2_38_08_0a_mp_dsc_cmd"
B = selection.MDP + "/qcom,mdss_dsi_k2b_38_08_0a_dsc_cmd"
PATHS = (BASE, MP, B)
ID = bytes.fromhex("00004a3200380800")
LABEL = b"xiaomi 38 08 0a cmd mode dsc dsi panel\0"
TIMES = "/qcom,mdss-dsi-display-timings"
SUPPLY = "qcom,panel-supply-entries"
RSC = "/soc/rsc@18200000/rpmh-regulator-ldoc"
PROVIDERS = {
    "vddio": (RSC+"12/regulator-pm8350c-l12", b"pm8350c_l12\0"),
    "vdd": (RSC+"13/regulator-pm8350c-l13", b"pm8350c_l13\0"),
    "vddd": ("/soc/display_panel_vddd", b"display_panel_vddd\0"),
}
OTHER = {
    60: "40cd02e78a1069f7ebdfd83a267043d3459083c502476ca6a708f93395f08000",
    90: "a10ba28aeed728b0e174ebc030c36cc7689e4cdbc9c1a4cda09637aca85d03d7",
    120: "d9e92242030021f1b63af0f8c743462dd196cfc60dcd1a56c7fa25abafd9e6b7",
}
PINS = {BASE: refresh.PINS, MP: OTHER, B: OTHER}


def children(tree, parent):
    return {p for p in tree if p.rpartition("/")[0] == parent}


def supplies(tree, refs, path):
    check(not any(p.rsplit("/", 1)[1].split("@")[0].lower() == SUPPLY
                  for p in children(tree, path)), "inline supply conflict")
    expected_root = "/soc/dsi_panel_pwr_supply_k2" + ("b" if path == B else "")
    check(touch.target(refs, tree[path][SUPPLY]) == expected_root, "supply root")
    names = ["vddio", "vdd", "vddd"] if path == B else ["vddio", "vdd"]
    entries = [expected_root+f"/qcom,panel-supply-entry@{i}" for i in range(len(names))]
    check("status" not in tree[expected_root] and children(tree, expected_root) == set(entries),
          "supply children")
    for entry, name in zip(entries, names):
        rail = name.encode("ascii") + b"\0"
        check(tree[entry]["qcom,supply-name"] == rail and "status" not in tree[entry],
              "entry identity")
        provider, label = PROVIDERS[name]
        check(touch.target(refs, tree[selection.HOST][name+"-supply"]) == provider, "host provider")
        check(tree[provider]["regulator-name"] == label and "status" not in tree[provider],
              "provider identity")
    return names


def timings(tree, path, pins):
    root = path + TIMES
    rates = [120, 60] if path == BASE else [120, 60, 90]
    expected_children = {root+f"/timing@{i}" for i in range(len(rates))}
    check(root in tree and children(tree, root) == expected_children, "timing names")
    for i, rate in enumerate(rates):
        mode = tree[root+f"/timing@{i}"]
        fields = ("width", "height", "framerate", "clockrate")
        check([mode[panel.DSI+"panel-"+k] for k in fields] ==
              [panel.word(v) for v in (1440, 3200, rate, 1360000000)], "timing fields")
        check(mode[refresh.KEY+"-state"] == b"dsi_lp_mode\0" and
              sha256(mode[refresh.KEY]).hexdigest() == pins[rate], "switch digest")
    return sorted(rates)


def compare(tree, pins):
    try:
        refs = ufs.index(tree)
        matches = {p for p, v in tree.items() if v.get("mi,panel-id") == ID}
        check(matches == set(PATHS), "ID collision set")
        result = {}
        for path in PATHS:
            props = tree[path]
            check("status" not in props and props[panel.DSI+"panel-name"] == LABEL and
                  props[panel.DSI+"panel-type"] == b"dsi_cmd_mode\0", "panel scope")
            result[path] = dict(supplies=supplies(tree, refs, path),
                                rates=timings(tree, path, pins[path]))
        return result
    except KeyError as error:
        raise ValueError("missing panel dependency") from error


def audit(samples, merged):
    evidence = refresh.audit(samples, merged)
    for name, row in evidence["trees"].items():
        folder = samples if name == "venus-android.dtb" else merged
        tree, = ufs.forest(ufs.verify(boot.read(folder, name), row["sha256"]))
        row["candidates"] = compare(tree, PINS)
    return dict(trees=evidence["trees"], providers={k: v[0] for k, v in PROVIDERS.items()},
                switch_digests=PINS, selected="UNKNOWN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.merged), indent=2, sort_keys=True))
