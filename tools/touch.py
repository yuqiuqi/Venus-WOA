"""Read-only SPI touch and linked panel comparison for the Venus profile."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from . import boot, ufs
from .ufs import cells, check, string


def target(refs, data):
    handle, = cells(data)
    check(handle in refs, "missing provider")
    return refs[handle]


def rates(tree, panel, dimensions):
    root = panel + "/qcom,mdss-dsi-display-timings/timing@"
    result = []
    for path, props in tree.items():
        if path.startswith(root) and "/" not in path[len(root):]:
            width, = cells(props["qcom,mdss-dsi-panel-width"])
            height, = cells(props["qcom,mdss-dsi-panel-height"])
            hz, = cells(props["qcom,mdss-dsi-panel-framerate"])
            check((width, height) == dimensions and hz not in result, "timing mismatch")
            result.append(hz)
    check(result, "no linked timing")
    return sorted(result)


def asl(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    check(clean.count("Device (TSC5)") == clean.count("Device (I2C5)") == 1,
          "ambiguous device")
    controller = clean.split("Device (I2C5)")[1].split("Device (", 1)[0]
    boot.sequence(controller, "QCOM1A10", "Memory32Fixed", "0x00990000", "0x00004000")
    device = clean.split("Device (TSC5)")[1].split("Return (RBUF)", 1)[0]
    boot.sequence(device, "FTCH5452", r"\_SB.PEP0", r"\_SB.GIO0", r"\_SB.I2C5",
                  "I2cSerialBusV2 (0x0038,", r"\\_SB.I2C5", "GpioInt", "0x0017",
                  "GpioIo", "0x0016")


def compare(data):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    parent = "/soc/spi@a8c000"
    node = parent + "/fts@0"
    bus, touch = tree[parent], tree[node]
    check(string(bus["compatible"]) == "qcom,spi-geni" and
          string(touch["compatible"]) == "st,spi" and
          bus["status"] == touch["status"] == b"ok\0", "SPI path")
    check(cells(bus["reg"]) == (0xa8c000, 0x4000) and cells(touch["reg"]) == (0,)
          and cells(touch["spi-max-frequency"]) == (7000000,), "bus identity")
    check(string(tree["/soc/i2c@990000"]["status"]) == "disabled", "I2C candidate")
    irq, flags = cells(touch["interrupts"])
    provider, = cells(touch["interrupt-parent"])
    check((irq, flags) == (23, 0x2008) and refs[provider] == "/soc/pinctrl@f000000"
          and cells(touch["fts,irq-gpio"]) == (provider, irq, flags)
          and cells(touch["fts,reset-gpio"]) == (provider, 22, 0), "GPIO references")
    panel = target(refs, touch["panel"])
    width, = cells(touch["fts,x-max"])
    height, = cells(touch["fts,y-max"])
    hz = rates(tree, panel, (width, height))
    check((width, height) == (1440, 3200) and hz == [60, 120], "panel profile")
    check("fts,support-fod" in touch and
          string(touch["fts,default-fw-name"]) == string(tree[node+"/fts,cfg_0"]["fts,fw-name"])
          == "st_fts_k2.ftb", "touch configuration")
    supplies = {k: target(refs, touch[k]) for k in ("vdd-supply", "avdd-supply", "avddold-supply")}
    pins = [[refs[h] for h in cells(touch[k])] for k in ("pinctrl-0", "pinctrl-1")]
    check([len(p) for p in pins] == [1, 2], "pin states")
    return dict(panel=panel, dimensions=[width, height], hz=hz, supplies=supplies, pins=pins,
                clocks=ufs.resolve(tree, refs, "clocks", bus["clocks"]))


def audit(samples):
    dsdt, android = [ufs.verify(boot.read(samples, name), ufs.PINS[name])
                     for name in ("venus-dsdt.aml", "venus-android.dtb")]
    expected = compare(android)
    stock = samples / "stock-selective"
    check(stock.is_dir() and not stock.is_symlink(), "stock directory")
    bases, entries = [ufs.verify(boot.read(stock, name), ufs.PINS["stock-selective/" + name])
                      for name in ("dtb.img", "dtbo.img")]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "table.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "table.aml"], cwd=tmp, timeout=30,
                       check=True, stdout=subprocess.DEVNULL)
        asl(boot.read(folder, "table.dsl").decode())
        (folder / "entry.dtbo").write_bytes(ufs.overlay(entries))
        bases = list(ufs.split(bases))
        for i, digest in enumerate(boot.MERGED):
            (folder / "base.dtb").write_bytes(bases[i])
            name = f"merged{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=tmp, check=True, timeout=300)
            data = ufs.verify(boot.read(folder, name), digest)
            check(compare(data) == expected, "variant difference")
    return dict(expected, dt_bus="SPI", reference_TSC5_bus="I2C", bus_agreement=False,
                tier="static", installed_panel="UNKNOWN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    try:
        print(json.dumps(audit(parser.parse_args().samples), sort_keys=True, indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))
