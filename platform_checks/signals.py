"""Static V01 pin-state and controller-scoped declaration comparison."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from contracts.pair import replay as pair
from platform_checks import selection, variants
from tools import boot, ufs
from tools.reverse_review import run
from tools.ufs import cells, check

TLMM = "/soc/pinctrl@f000000"
GOODIX = "/soc/fingerprint_goodix"
RESET = "qcom,platform-reset-gpio"
TE = "qcom,platform-te-gpio"
ESD = "mi,esd-err-irq-gpio"


def states(tree, refs, host):
    expected_keys = {"pinctrl-names", "pinctrl-0", "pinctrl-1"}
    check({k for k in host if k.startswith("pinctrl-")} == expected_keys and
          host["pinctrl-names"] == b"panel_active\0panel_suspend\0", "state names")
    for index, suffix in enumerate(("active", "suspend")):
        paths = [TLMM+"/pmx_sde/sde_dsi_"+suffix, TLMM+"/pmx_sde_te/sde_te_"+suffix]
        handles = cells(host[f"pinctrl-{index}"])
        check([refs.get(x) for x in handles] == paths, "state references")
        for path, lines, function in [(paths[0], (24, 74, 75), b"gpio\0"),
                                      (paths[1], (82,), b"mdp_vsync\0")]:
            children = {p.rsplit("/", 1)[1] for p in variants.children(tree, path)}
            check(children == {"mux", "config"}, "state children")
            check(tree[path+"/mux"]["function"] == function, "pin function")
            pins = b"".join(f"gpio{number}\0".encode("ascii") for number in lines)
            for key in (path+"/mux", path+"/config"):
                check(tree[key]["pins"] == pins, "pin list")


def check_tree(tree):
    refs = ufs.index(tree)

    def signal(node, field, line, raw=0):
        handle, pin, flags = cells(tree[node][field])
        check(refs.get(handle) == TLMM and pin == line and flags == raw, "GPIO " + field)
        return pin

    try:
        controller, host, fp = tree[TLMM], tree[selection.HOST], tree[GOODIX]
        check(controller["compatible"] == b"qcom,lahaina-pinctrl\0" and
              controller["gpio-controller"] == b"" and cells(controller["#gpio-cells"]) == (2,),
              "TLMM declaration")
        check(fp["compatible"] == b"goodix,fingerprint\0" and fp["status"] == b"ok\0", "Goodix")
        check(cells(host["qcom,panel-te-source"]) == (0,), "host source")
        states(tree, refs, host)
        reset = signal(selection.SIM, RESET, 24)
        te = signal(selection.HOST, TE, 82)
        for path in variants.PATHS:
            signal(path, RESET, reset)
            signal(path, TE, te)
            esd = signal(path, ESD, 75, 0x2001)
        return reset, te, esd, signal(GOODIX, "goodix,gpio-irq", 38)
    except KeyError as error:
        raise ValueError("missing signal evidence") from error


def audit(samples, merged):
    name = "venus-dsdt.aml"
    aml = ufs.verify(boot.read(samples, name), ufs.PINS[name])
    pair.occurrences(aml)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        pair.owners(boot.read(work, "ref.dsl").decode())
    result = {}
    for name, row in variants.audit(samples, merged)["trees"].items():
        folder = samples if name == "venus-android.dtb" else merged
        data = ufs.verify(boot.read(folder, name), row["sha256"])
        tree, = ufs.forest(data)
        reset, te, esd, fp = check_tree(tree)
        result[name] = dict(sha256=row["sha256"], tlmm=dict(reset=reset, te=te, esd=esd, goodix=fp))
    return dict(trees=result, gio0=dict(gpu0=38, cfsa=38), translation="UNKNOWN",
                ownership="UNKNOWN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.merged), indent=2, sort_keys=True))
