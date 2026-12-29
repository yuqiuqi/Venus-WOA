"""Read-only comparison of fixed Venus camera supply declarations."""
import argparse
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import boot, camera, ufs
from tools.camera import scalar
from tools.ufs import cells, check, verify

BUS = "/soc/i2c@a94000"
ROOT = BUS + "/pm8008i@9/qcom,pm8008i-regulator"
RPM = "/soc/rsc@18200000/rpmh-regulator-"
BOB = RPM + "bobc1/regulator-pm8350c-bob"
S1 = RPM + "smpc1/regulator-pm8350c-s1"
S12 = RPM + "smpb12/regulator-pm8350-s12"


def edges(node, refs, rails, excluded=()):
    """Look up the named vector positions before projecting selected providers."""
    names = node["regulator-names"].decode("ascii").split("\0")
    check(names.pop() == "" and names and all(names) and len(set(names)) == len(names),
          "supply names")
    check({name+"-supply" for name in names} == {k for k in node if k.endswith("-supply")},
          "supply keys")
    low, high = (cells(node["rgltr-"+k+"-voltage"]) for k in ("min", "max"))
    result = {}
    for name, lo, hi in zip(names, low, high, strict=True):
        path = refs.get(scalar(node, name+"-supply"))
        check(path and not path.startswith(excluded), "unexpected supply provider")
        if path in rails:
            minimum, maximum = rails[path]
            check(minimum <= lo <= hi <= maximum, "outside declared interval")
            result[name] = (path, lo, hi)
    return result


def rail(n):
    return ROOT + f"/regulator@{0x3f00+n*256:x}"


def profile(tree):
    camera.project(tree)
    refs = ufs.index(tree)
    check(cells(tree[BUS]["reg"]) == (0xa94000, 0x4000) and tree[BUS]["status"] == b"ok\0",
          "controller")
    for label, addr, pin in (("i", 8, 33), ("j", 12, 35)):
        chip = BUS + f"/pm8008{label}@{addr:x}"
        pair = BUS + f"/pm8008{label}@{addr+1:x}"
        for path, num in ((chip, addr), (pair, addr+1)):
            check(tree[path]["compatible"] == b"qcom,i2c-pmic\0" and
                  scalar(tree[path], "reg") == num, "PMIC address")
        state = refs[scalar(tree[chip], "pinctrl-0")]
        check(tree[chip]["pinctrl-names"] == b"default\0" and
              tree[state+"/mux"]["pins"] == f"gpio{pin}\0".encode(), "pin declaration")
        provider = tree[pair + f"/qcom,pm8008{label}-regulator"]
        check(provider["compatible"] == b"qcom,pm8008-regulator\0" and
              refs[scalar(provider, "pm8008_en-supply")] ==
              chip+"/pm8008-chip@900/qcom,pm8008-chip-en", "enable cross-link")
        inputs = (S12, BOB, S1, BOB, BOB) if label == "i" else (S12, S1, BOB, BOB, BOB)
        for group, path in zip(("l1_l2", "l3_l4", "l5", "l6", "l7"), inputs, strict=True):
            check(refs[scalar(provider, "vdd_"+group+"-supply")] == path, "input group")

    rails = {}
    for n in range(1, 8):
        item = tree[rail(n)]
        check(item["regulator-name"] == f"pm8008i_l{n}\0".encode() and
              scalar(item, "reg") == 0x3f00 + 256*n, "rail identity")
        rails[rail(n)] = tuple(scalar(item, "regulator-"+k+"-microvolt")
                               for k in ("min", "max"))

    groups = {
        "cam_vio": [(5, "s0 s1 s2 s3 e0 e1 e2 e3 o0 a0 a1")],
        "cam_vdig": [(1, "s0 e0"), (2, "s2 e2 s3 e3")],
        "cam_vana": [(3, "s2 e2")],
        "cam_vaf": [(4, "a1"), (6, "s0 o0"), (7, "a0")],
    }
    expected = {(key, name): rail(n) for name, rows in groups.items()
                for n, keys in rows for key in keys.split()}
    actual = {}
    kinds = dict(s="cam-sensor", e="eeprom", a="actuator", o="ois")
    for key in sorted({key for key, name in expected}):
        bus = int(key[1])//2 if key[0] != "a" else int(key[1])
        node = tree[f"/soc/qcom,cci{bus}/qcom,{kinds[key[0]]}{key[1]}"]
        for name, (path, lo, hi) in edges(node, refs, rails, (BUS+"/pm8008j@",)).items():
            actual[key, name] = path
            if path == rail(2):
                check(lo == hi == 1200000, "Venus L2 consumer")
    check(actual == expected and rails[rail(2)][1] == 1200000, "camera supply projection")
    return len(actual)


def declarations(text):
    flat = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())

    def device(name):
        marker = "Device (" + name + ")"
        check(flat.count(marker) == 1, "device marker")
        return flat.split(marker)[1].split("Device (", 1)[0]

    boot.sequence(device("CAMP"), "Name (_DEP,", r"\_SB.PML0,", '"QCOM1A32"')
    boot.sequence(device("IC14"), '"QCOM1A10"', r"\_SB.PEP0", "Method (_CRS",
                  "Memory32Fixed (ReadWrite, 0x00A94000, 0x00004000,")
    body = device("PML0")
    boot.sequence(body, '"QCOM1AD3"', r"Name (_DEP, Package (One) { \_SB.IC14 })",
                  "Method (_STA", "Return (0x0B)", "Method (_CRS", "Name (RBUF,",
                  *(f"I2cSerialBusV2 (0x{addr:04X}, ControllerInitiated, 0x000186A0, "
                    r'AddressingMode7Bit, "\\_SB.IC14",' for addr in (8, 9, 12, 13)),
                  "GpioIo (", r'"\\_SB.GIO0"', "{ 0x0021 }",
                  "GpioIo (", r'"\\_SB.GIO0"', "{ 0x0023 }", "Return (RBUF)")
    check(body.count("I2cSerialBusV2 (") == 4 and body.count("GpioIo (") == 2, "resources")


def faults(tree):
    """Reject one copied-property change at a time after the positive replay."""
    sensor = "/soc/qcom,cci0/qcom,cam-sensor0"
    other = BUS+"/pm8008j@d/qcom,pm8008j-regulator"
    for path, key, value, reason in (
        (rail(2), "regulator-max-microvolt", (1152000).to_bytes(4, "big"), "outside declared interval"),
        (sensor, "cam_vaf-supply", tree[rail(3)]["phandle"], "camera supply projection"),
        (ROOT, "pm8008_en-supply", tree[other]["pm8008_en-supply"], "enable cross-link"),
        (rail(2), "reg", b"\x41\0", "unaligned cells"),
    ):
        copy = dict(tree)
        copy[path] = {**tree[path], key: value}
        try:
            profile(copy)
        except ValueError as exc:
            check(str(exc) == reason, "unexpected rejection")
        else:
            raise ValueError("undetected fault in "+key)


def audit(acpi, stock):
    dsdt = verify(boot.read(acpi, "DSDT.aml"), ufs.PINS["venus-dsdt.aml"])
    raw, patch = (verify(boot.read(stock, name), ufs.PINS["stock-selective/"+name])
                  for name in ("dtb.img", "dtbo.img"))
    bases = list(ufs.split(raw))
    check(len(bases) == 10 and len(boot.MERGED) == 3, "variant count")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"table.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=work, check=True, timeout=30,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        declarations(boot.read(work, "table.dsl").decode())
        (work/"entry.dtbo").write_bytes(ufs.overlay(patch))
        for i, pin in enumerate(boot.MERGED):
            (work/"base.dtb").write_bytes(bases[i])
            name = f"tree{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=work, check=True, timeout=300)
            tree, = ufs.forest(verify(boot.read(work, name), pin))
            count = profile(tree)
            faults(tree)
            print(f"DT {i} | {count} selected PM8008I camera edges | four faults rejected")
    print("CAMP -> PML0 -> IC14 | archived markers only | installed ownership UNKNOWN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acpi", type=Path)
    parser.add_argument("stock", type=Path)
    args = parser.parse_args()
    audit(args.acpi, args.stock)
