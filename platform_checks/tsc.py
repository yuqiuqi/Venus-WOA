"""Compare the pinned raw TSC5 status with Venus touch supply declarations."""
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import boot, finger, interfaces, touch, ufs
from tools.reverse_review import run
from tools.ufs import cells, check, string, verify


def absent(data, offset, name):
    """Fixed-offset witness only. Interior terms are opaque until iASL review."""
    check(0 <= offset <= len(data)-8 and len(name) == 4, "device header")
    check(data[offset:offset+2] == b"\x5b\x82" and data[offset+4:offset+8] == name,
          "device identity")
    lead = data[offset+2]
    check(lead & 0xf0 == 0x40, "package width or reserved bits")
    length = (lead & 15) + 16*data[offset+3]
    stop = offset+2+length
    ending = b"\x14\x08_STA\x00\xa4\x00"
    check(length >= 64 and stop <= len(data) and
          data[stop-len(ending):stop] == ending, "constant status tail")
    return stop


def provider(tree, node, key, consumer, expected, label):
    check(string(tree[node][key]) == consumer, "consumer name")
    actual = touch.target(ufs.index(tree), tree[node][consumer+"-supply"])
    check(actual == expected and string(tree[actual]["regulator-name"]) == label, "provider")
    return actual


def legacy_read(word, defined):
    """Would the source attempt the optional name read on the Venus branch?"""
    check(type(word) is int and 0 <= word <= 0xffffffff and type(defined) is bool, "fixture")
    return not defined or ((word >> 16) & 0xf) < 2


def tables(raw, text):
    check(absent(raw, 95253, b"TSC5") == 95690, "device end")
    touch.asl(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    device = interfaces.block(clean, "Device", "TSC5")
    host = interfaces.block(clean, "Device", "I2C5")
    pep = boot.package(clean, "LPXC")
    verify(device.encode(), "ae8617fc704550170e9ea82d6c7b16ad435ec3fd98c7b71211984e043dc7e78f")
    verify(host.encode(), "77cc5a0e4d333cc8fa51c177b818242c6489161996cc00d69dd2d57176fc42b2")
    verify(pep.encode(), "677917e9c181fe159acb8a863e674c46041ed537d83fbcfcae00f30c7b8b4956")
    check(device.endswith("Method (_STA, 0, NotSerialized) { Return (Zero) } }")
          and "0x0000027D" in host, "status and interrupt")
    check(r'"\\_SB.TSC5"' in pep and
          re.findall(r'PPP_RESOURCE_ID_LDO(\d+)_C', pep) == ["3", "8", "8", "3"],
          "power labels")
    print("raw TSC5 status 0, I2C5 GSI 637, LPXC labels LDO3_C and LDO8_C")


def declarations(tree):
    finger.resources(tree)
    for proto in ("spi", "i2c"):
        node = tree["/soc/"+proto+"@990000"]
        check(node["status"] == b"disabled\0" and cells(node["reg"]) == (0x990000, 0x4000)
              and cells(node["interrupts"]) == (0, 637-32, 4)
              and "interrupt-parent" not in node and "interrupts-extended" not in node,
              "I2C5 window")
    def rail(number):
        return f"/soc/rsc@18200000/rpmh-regulator-ldoc{number}/regulator-pm8350c-l{number}"

    fixed = provider(tree, finger.NODE, "fts,pwr-reg-name", "avdd",
                     "/soc/touch_avddsource_vreg", "touch_avddsource_vreg")
    bus = provider(tree, finger.NODE, "fts,bus-reg-name", "vdd", rail(2), "pm8350c_l2")
    provider(tree, finger.NODE, "fts,avddold-name", "avddold", rail(3), "pm8350c_l3")
    ref, pin, flags = cells(tree[fixed]["gpio"])
    check(string(tree[fixed]["compatible"]) == "regulator-fixed"
          and ufs.index(tree).get(ref) == "/soc/pinctrl@f000000"
          and (pin, flags) == (132, 0), "fixed provider")
    other = tree[rail(8)]
    check(string(other["regulator-name"]) == "pm8350c_l8" and
          tree[bus]["phandle"] != other["phandle"] and
          len({cells(node["regulator-"+bound+"-microvolt"])
               for node in (tree[bus], other) for bound in ("min", "max")}) == 1,
          "equal constraints on distinct providers")
    return fixed, bus, rail(3)


def audit(samples, merged):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"table.aml").write_bytes(raw)
        run(["iasl", "-d", "table.aml"], work)
        tables(raw, boot.read(work, "table.dsl").decode())
    android = "venus-android.dtb"
    inputs = [(samples, android, ufs.PINS[android])]
    inputs.extend((merged, f"m{i}.dtb", pin) for i, pin in enumerate(boot.MERGED))
    for folder, name, pin in inputs:
        data = verify(boot.read(folder, name), pin)
        touch.compare(data)
        tree, = ufs.forest(data)
        paths = declarations(tree)
        # Preserve the pinned input. Replace one decoded property at a time.
        alternate = "/soc/rsc@18200000/rpmh-regulator-ldoc8/regulator-pm8350c-l8"
        for path, key, value in [
            (finger.NODE, "vdd-supply", tree[alternate]["phandle"]),
            (finger.NODE, "avdd-supply", tree[paths[2]]["phandle"]),
            (paths[0], "gpio", tree[finger.NODE]["fts,reset-gpio"]),
            ("/soc/i2c@990000", "status", b"ok\0"),
            ("/soc/i2c@990000", "interrupts", tree[finger.BUS]["interrupts"]),
        ]:
            try:
                declarations({**tree, path: {**tree[path], key: value}})
            except ValueError:
                continue
            raise AssertionError("accepted changed reference "+key)
        print(name, pin, *paths, "five faults rejected")
    print("synthetic 0x00110000", legacy_read(0x00110000, True),
          "0x00020000", legacy_read(0x00020000, True))
    print("installed status UNKNOWN, binding BLOCKED, physical NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    audit(**vars(parser.parse_args()))
