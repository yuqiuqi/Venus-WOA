"""Read only pinned DT relationships. Never interpret cooling settings."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from . import boot, ufs
from .ufs import cells, check

ROOT = "/soc/thermal-zones/"
DIGEST = "ae39d2a024696ed68803c2e4f94ab4738686947eb94e096c1e99f194131d561a"


def selected(tree, path):
    check(path in tree, "unresolved node")
    props = tree[path]
    check(props.get("status") in (None, b"ok\0", b"okay\0"), "node status")
    return props


def sensor(tree, refs, zone):
    values = cells(selected(tree, zone).get("thermal-sensors", b""))
    check(len(values) in (1, 2), "sensor shape")
    provider = refs.get(values[0])
    props = selected(tree, provider)
    check(cells(props.get("#thermal-sensor-cells", b"")) == (len(values)-1,), "sensor width")
    return provider, values[1:]


def aliases(tree, provider, channel):
    refs = ufs.index(tree)
    result = []
    for path, props in tree.items():
        if path.rpartition("/")[0] + "/" == ROOT and "thermal-sensors" in props:
            if sensor(tree, refs, path) == (provider, (channel,)):
                result.append(path)
    return result


def edges(tree):
    refs = ufs.index(tree)
    out = []
    for path in tree:
        if not path.startswith(ROOT) or "/cooling-maps/" not in path:
            continue
        zone, _, leaf = path.partition("/cooling-maps/")
        check(zone.rpartition("/")[0] + "/" == ROOT and leaf and "/" not in leaf, "map path")
        props = selected(tree, path)
        provider, args = sensor(tree, refs, zone)
        handle, = cells(props.get("trip", b""))
        trip = refs.get(handle)
        check(trip and trip.rpartition("/")[0] == zone + "/trips", "local trip")
        selected(tree, trip)
        values = cells(props.get("cooling-device", b""))
        check(len(values) == 3, "single cooling specifier")
        target = refs.get(values[0])
        device = selected(tree, target)
        check(cells(device.get("#cooling-cells", b"")) == (2,), "cooling width")
        out.append((path, provider, args, trip, target))
    return sorted(out)


def audit(tree, merged):
    records = edges(tree)
    data = json.dumps(records, separators=(",", ":")).encode()
    check(sha256(data).hexdigest() == DIGEST, "topology drift")
    tm = "/soc/qcom,spmi@c440000/qcom,pmk8350@0/adc_tm@3400"
    order = aliases(tree, tm, 68)
    check(order == [ROOT+"xo-therm-step", ROOT+"xo_therm"][::-1 if merged else 1], "zone order")
    check(sum(r[0].startswith(ROOT+"xo-therm-step/") for r in records) == 10, "XO links")
    charger = "/soc/qcom,pmic_glink/qcom,battery_charger"
    check(selected(tree, charger).get("compatible") == b"qcom,battery-charger\0", "charger type")
    check([r[0] for r in records if r[4] == charger] ==
          [ROOT+"pm8350b_tz/cooling-maps/battery_cdev"], "charger map")
    return dict(maps=len(records), zones=len({r[0].split("/cooling-maps/")[0] for r in records}),
                targets=len({r[4] for r in records}), aliases=order, sha256=DIGEST)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    views = []
    for n, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(args.merged, f"m{n-1}.dtb") if n else boot.read(args.samples, "venus-android.dtb")
        tree, = ufs.forest(ufs.verify(data, digest))
        views.append(audit(tree, n != 0))
    print(json.dumps(dict(static=views, runtime="UNKNOWN", physical="NOT_TESTED"), sort_keys=True))
