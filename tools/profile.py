"""Check selected resources on pinned Venus trees and a reference DSDT."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from . import boot, interfaces, touch, ufs
from .ufs import cells, check, string


def window(dt, acpi):
    for base, size in (dt, acpi):
        check(0 <= base and 0 < size and base + size <= 2**32, "invalid interval")
    check(dt[0] == acpi[0], "base mismatch")
    return acpi[1] - dt[1]


def slices(w, h, x, y, packet):
    check(min(w, h, x, y, packet) > 0 and w % x == h % y == 0 and
          (w // x) % packet == 0, "incomplete slice grid")
    return w // x, h // y


def asl(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    gpu, bus, nfc = [interfaces.block(clean, "Device", n) for n in ("GPU0", "IC18", "NFCD")]
    boot.sequence(gpu, '"QCOM1A36"', "Name (_DEP,", r"\_SB.MMU0", r"\_SB.MMU1",
                  r"\_SB.IMM0", r"\_SB.IMM1", r"\_SB.PEP0", r"\_SB.PMIC",
                  r"\_SB.PILC", r"\_SB.RPEN", r"\_SB.TREE", r"\_SB.SCM0")
    boot.sequence(bus, '"QCOM1A10"', r"\_SB.PEP0")
    boot.sequence(nfc, '"NXP1001"', "Name (_CRS,", "I2cSerialBusV2 (0x0028, ControllerInitiated, 0x00061A80,",
                  r"\\_SB.IC18", "GpioInt (Level, ActiveHigh", "{ 0x0057 }",
                  "GpioIo", "{ 0x003F }", "GpioIo", "{ 0x003E }")
    boot.sequence(gpu, "Method (_CRS,", "Name (ABUF, ResourceTemplate ()", "Return (ABUF)")
    gpu = gpu.split("Name (ABUF, ResourceTemplate ()", 1)[1].split("Return (ABUF)", 1)[0]
    boot.sequence(bus, "Method (_CRS,", "Name (RBUF, ResourceTemplate ()", "Return (RBUF)")
    bus = bus.split("Name (RBUF, ResourceTemplate ()", 1)[1].split("Return (RBUF)", 1)[0]

    def resource(body, base, irq):
        regions = [(int(a, 16), int(b, 16)) for a, b in re.findall(
            r"Memory32Fixed \(ReadWrite, (0x\w+), (0x\w+),", body)]
        value, = [region for region in regions if region[0] == base]
        check(f"Interrupt (ResourceConsumer, Level, ActiveHigh, Exclusive, ,, ) "
              f"{{ 0x{irq:08X}, }}" in body, "interrupt marker")
        return value
    return [resource(gpu, 0x3d00000, 332), resource(gpu, 0xae00000, 115),
            resource(bus, 0x884000, 615)]


def compare(data, regions):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    gpu, mdp, bus = [tree["/soc/" + p] for p in
                     ("qcom,kgsl-3d0@3d00000", "qcom,mdss_mdp@ae00000", "i2c@884000")]
    delta = []
    for d, name, irq, region in zip((gpu, mdp, bus), ("qcom,kgsl-3d0", "qcom,sde-kms",
                                   "qcom,i2c-geni"), (332, 115, 615), regions, strict=True):
        check(string(d["compatible"]) == name and cells(d["interrupts"]) == (0, irq-32, 4),
              "controller identity")
        delta.append(window(cells(d["reg"])[:2], region))
    check(delta == [-0xff0, 0x17c000, 0], "resource differences")
    panel = touch.target(refs, tree["/soc/spi@a8c000/fts@0"]["panel"])
    check(panel.endswith("/qcom,mdss_dsi_k2_38_08_0a_dsc_cmd") and
          touch.rates(tree, panel, (1440, 3200)) == [60, 120], "linked modes")
    for i in range(2):
        timing = tree[panel + "/qcom,mdss-dsi-display-timings/timing@" + str(i)]
        values = [cells(timing["qcom,mdss-dsc-" + k]) for k in
                  ("slice-width", "slice-height", "slice-per-pkt", "bit-per-component", "bit-per-pixel")]
        check(string(timing["qcom,compression-mode"]) == "dsc" and
              values == [(720,), (50,), (2,), (10,), (8,)], "DSC fields")
        grid = slices(1440, 3200, *(v for v, in values[:3]))

    nfc = tree["/soc/i2c@884000/sn-nci@28"]
    fp = tree["/soc/fingerprint_goodix"]
    check(all(string(d["status"]) == "ok" for d in (gpu, bus, nfc, fp)) and
          string(nfc["compatible"]) == "qcom,sn-nci" and cells(nfc["reg"]) == (40,) and
          cells(bus["qcom,clk-freq-out"]) == (1000000,) and
          string(fp["compatible"]) == "goodix,fingerprint", "endpoint")
    provider, = cells(nfc["interrupt-parent"])
    check(refs[provider] == "/soc/pinctrl@f000000" and cells(nfc["interrupts"]) == (87, 0),
          "NFC IRQ")
    for device, mapping in [(nfc, {"qcom,sn-irq": 87, "qcom,sn-ven": 62,
                                  "qcom,sn-firm": 86, "qcom,sn-clkreq": 63}),
                            (fp, {"goodix,gpio-irq": 38, "goodix,gpio-reset": 39, "fp-gpio-pwr": 13})]:
        for key, pin in mapping.items():
            check(cells(device[key]) == (provider, pin, 0), key)
    for slot, (master, phy) in enumerate([(1, 2), (0, 5), (1, 3), (0, 4)]):
        cam = tree[f"/soc/qcom,cci{slot//2}/qcom,cam-sensor{slot}"]
        check(string(cam["compatible"]) == "qcom,cam-sensor" and string(cam["status"]) == "ok"
              and [cells(cam[k]) for k in ("cell-index", "cci-master", "csiphy-sd-index")]
              == [(slot,), (master,), (phy,)], "camera route")
    ssc = tree["/soc/qcom,msm-ssc-sensors"]
    glink = tree["/soc/qcom,pmic_glink"]
    charger = tree["/soc/qcom,pmic_glink/qcom,battery_charger"]
    check(string(ssc["status"]) == "ok" and string(ssc["qcom,firmware-name"]) == "slpi"
          and string(glink["qcom,pmic-glink-channel"]) == "PMIC_RTR_ADSP_APPS"
          and glink["qcom,protection-domain"] == b"tms/servreg\0msm/adsp/charger_pd\0"
          and string(charger["qcom,wireless-fw-name"]) == "idt9412.bin"
          and charger["mi,support-wireless"] == b""
          and len(cells(charger["qcom,thermal-mitigation"])) == 4, "subsystem")
    chip, = cells(gpu["qcom,chipid"])
    return dict(chip=hex(chip), acpi_minus_dt_bytes=delta, slice_grid=grid)


def audit(samples, merged):
    def pinned(name):
        return ufs.verify(boot.read(samples, name), ufs.PINS[name])
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "table.aml").write_bytes(pinned("venus-dsdt.aml"))
        subprocess.run(["iasl", "-d", "table.aml"], cwd=tmp, timeout=30,
                       check=True, stdout=subprocess.DEVNULL)
        regions = asl(boot.read(folder, "table.dsl").decode())
    rows = [compare(ufs.verify(boot.read(merged, f"m{i}.dtb"), digest), regions)
            for i, digest in enumerate(boot.MERGED)]
    rows.append(compare(pinned("venus-android.dtb"), regions))
    check([r["chip"] for r in rows] == ["0x6060001", "0x6060001", "0x6060000", "0x6060001"],
          "GPU variants")
    return dict(tier="static", physical="NOT_TESTED", stock_then_reference=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("merged", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.samples, args.merged), sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))
