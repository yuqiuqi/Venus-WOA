"""Compare selected Venus declarations with pinned ARM64 model text."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile

from . import boot, ufs
from .touch import target
from .ufs import cells, check, string

MANIFEST = "a61064a478063ee394ce1dcb7ec408b40e77630b5d00d30e611d78fa43fb60f1"
MODELS = {
    "qcsubsys8350": [r"ACPI\QCOM1A1B", r"ACPI\QCOM1A1F"],
    "qcadcm8350": [r"ADSP\QCOM1A22"],
    "qcaucd8350": [r"ADCM\QCOM1AC1"],
    "qcaudminiport_Base8350": [r"AUCD\QCOM1A29"],
    "qcadsprpc8350": [r"ACPI\QCOM1A5C"],
    "qcslimbus8350": [r"ADSP\QCOM1A0F"],
    "qcwlan8350": [r"PCI\VEN_17CB&DEV_1103"],
    "qcWlanSleepMgr8350": [r"ACPI\QCOM1AD0"],
    "qcbtfmuart_hsp8350": [r"ACPI\VEN_QCOM&DEV_1A6B&SUBSYS_MTP08350"],
    "qcmpss8350": [r"ACPI\QCOM1A1C", r"ACPI\QCOM1A1E"],
    "qcmbrg8350": [r"ACPI\QCOM1A07"],
    "qcmbbnetadapter8350": [r"IPAB\QCOM1AD7"],
    "qcgnss8350": [r"ACPI\QCOM1A6C"],
}


def models(text):
    """Literal first IDs in decorated sections of this profile only."""
    result, active = set(), False
    for line in text.splitlines():
        line = line.partition(";")[0].strip().upper()
        if line.startswith("["):
            active = bool(re.fullmatch(r"\[\w+\.NTARM64(?:\.\d+\.\d+(?:\.\.\.\d+)?)?\]", line))
        elif active and "=" in line:
            fields = line.split("=", 1)[1].split(",")
            if len(fields) >= 2 and "\\" in fields[1]:
                result.add(fields[1].strip())
    check(result, "missing ARM64 models")
    return result


def references(folder):
    base = Path(__file__).resolve().parents[1] / "docs" / "research"
    raw = ufs.verify(boot.read(base, "interface-sources.tsv"), MANIFEST)
    seen = set()
    for row in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"):
        path = Path(row["Path"])
        data = boot.read(folder, path.name)
        check(len(data) == int(row["Bytes"]), "reference size " + path.name)
        check(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == row["GitBlob"],
              "reference blob " + path.name)
        ids = models(data.decode("utf-16" if data.startswith(b"\xff\xfe") else "utf-8-sig"))
        check(set(MODELS[path.stem]) <= ids and path.stem not in seen, "model " + path.name)
        seen.add(path.stem)
    check(seen == MODELS.keys(), "reference inventory")
    return MODELS


def block(text, kind, name):
    marker = f"{kind} ({name})"
    check(text.count(marker) == 1, "ambiguous " + marker)
    start = text.index("{", text.index(marker) + len(marker))
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if not depth:
            return text[start:i+1]
    raise ValueError("unterminated " + marker)


def asl(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    deps = {}
    for name, hid in dict(ADSP="1A1B", SCSS="1A1F", AMSS="1A1C", QSM="1A1E",
                          ARPC="1A5C", UR21="1A16", BTH0="1A6B", WLDS="1AD0",
                          GPS="1A6C", MBRG="1A07", IPA="1A6A", CAMP="1A32").items():
        body = block(clean, "Device", name).split("Device (", 1)[0]
        check(f'Name (_HID, "QCOM{hid}")' in body, name)
        match = re.search(r"Name \(_DEP, Package \([^)]*\) \{ ([^}]+)\}", body)
        deps[name] = re.findall(r"\\_SB\.(\w+)", match[1]) if match else []
    check(deps["ADSP"] == "PEP0 PILC GLNK IPC0 RPEN SSDD ARPC TFTP PDSR".split()
          and deps["AMSS"] == "PEP0 GLNK PILC RFS0 RPEN SSDD IPC0 TFTP PDSR".split()
          and deps["BTH0"] == ["PEP0", "PMIC", "UR21"] and deps["GPS"] == ["GLNK"],
          "dependency profile")
    boot.sequence(block(clean, "Device", "ADSP"), "Device (ADCM)", r"\_SB.MMU0",
                  r"\_SB.IMM0", r"ADCM\\QCOM1AC1", "Device (AUCD)", r"AUCD\\QCOM1A29")
    boot.sequence(block(clean, "Device", "BTH0"), r"Alias (\_SB.PSUB, _SUB)",
                  "UartSerialBusV2", r"\\_SB.UR21", "0x0041", "Method (_STA, 0, NotSerialized) { Return (Zero) }")
    boot.sequence(block(clean, "Device", "UR21"), "0x00890000", "0x00004000",
                  "0x0000026A", "0x0047")
    boot.sequence(block(clean, "Device", "PCI0"), r"\_SB.PEP0", r"\_SB.QPPX", "PNP0A08")
    boot.sequence(clean, r"Scope (\_SB.IPA) { Method (_STA, 0, NotSerialized) { Return (Zero) }")
    check(clean.count("QCOM1AD7") == 1 and "QCOM1AD7" in block(clean, "ThermalZone", "TZ20"),
          "thermal-zone context")
    return deps


def pairs(names, raw, refs):
    check(names.endswith(b"\0"), "unterminated list")
    labels = names[:-1].decode("ascii").split("\0")
    values = cells(raw)
    check(all(labels) and len(set(labels)) == len(labels) == len(values)
          and all(x in refs for x in values), "codec pairing")
    return {key: refs[num] for key, num in zip(labels, values)}


def channels(rows, limit, events):
    result = {}
    for num, event in rows:
        check(0 <= num < limit and num not in result and event in events, "MHI reference")
        result[num] = event
    check(result, "no channels")
    return result


def supplies(props, refs, count):
    result = {k: target(refs, v) for k, v in props.items() if k.endswith("-supply")}
    check(len(result) == count, "supply count")
    return result


def audio(tree, refs):
    root = "/soc/qcom,msm-audio-apr/qcom,q6core-audio"
    sound = tree[root+"/sound"]
    check(string(sound["compatible"]) == "qcom,lahaina-asoc-snd" and
          cells(sound["qcom,wcd-disabled"]) == (0,), "machine profile")
    links = pairs(sound["asoc-codec-names"], sound["asoc-codec"], refs)
    codec = tree[links["wcd938x_codec"]]
    check(len(links) == 9 and string(codec["compatible"]) == "qcom,wcd938x-codec",
          "codec profile")
    slaves = [target(refs, codec[f"qcom,{side}-slave"]) for side in ("tx", "rx")]
    for side, path in zip(("tx", "rx"), slaves):
        check(path.endswith(f"/{side}_swr_master/wcd938x-{side}-slave")
              and string(tree[path]["compatible"]) == "qcom,wcd938x-slave", "SoundWire")
    mic = [tree[v] for k, v in links.items() if k.startswith("swr-dmic.")]
    check(len(mic) == 4 and all(string(p["status"]) == "disabled" for p in mic), "DMIC status")
    switch = target(refs, sound["fsa4480-i2c-handle"])
    check(string(tree[switch]["compatible"]) == "qcom,fsa4480-i2c", "analog switch")
    bus = "/soc/i2c@a80000"
    check(string(tree[bus]["status"]) == "ok", "amplifier bus")
    for addr in (0x40, 0x42):
        path = f"{bus}/cs35l41@{addr:x}"
        amp = tree[path]
        check(string(amp["compatible"]) == "cirrus,cs35l41" and cells(amp["reg"]) == (addr,)
              and path not in links.values(), "amplifier declaration")
    return dict(codec_links=links, swr=slaves, supplies=supplies(codec, refs, 4), switch=switch)


def radio(tree, refs):
    path = "/soc/qcom,cnss-qca6490@b0000000"
    wlan, bt = tree[path], tree["/soc/bt_qca6490"]
    check(string(wlan["compatible"]) == "qcom,cnss-qca6490" and
          string(bt["compatible"]) == "qcom,qca6490", "radio profile")
    pci = tree["/soc/qcom,pcie@1c00000"]
    check(cells(pci["cell-index"]) == cells(wlan["qcom,wlan-rc-num"]) == (0,)
          and string(pci["compatible"]) == "qcom,pci-msm", "root index")
    for pin, enable, reset in ((64, "wlan-en-gpio", "qcom,wl-reset-gpio"),
                               (65, "qcom,bt-en-gpio", "qcom,bt-reset-gpio")):
        provider, number, _ = cells(wlan[enable])
        check(number == pin and wlan[enable] == bt[reset] and
              refs[provider] == "/soc/pinctrl@f000000", "shared GPIO")
    events = {int(p.split("@")[-1]) for p in tree if p.startswith(path+"/mhi_events/mhi_event@")}
    limit, = cells(wlan["mhi,max-channels"])
    rows = []
    for p, v in tree.items():
        if p.startswith(path+"/mhi_channels/mhi_chan@"):
            num, = cells(v["reg"])
            event, = cells(v["mhi,event-ring"])
            rows.append((num, event))
    rings = channels(rows, limit, events)
    check(rings == dict.fromkeys([0, 1, 4, 5, 20, 21], 1) and events == {0, 1, 2},
          "MHI channels")
    uart = tree["/soc/qcom,qup_uart@890000"]
    gic, kind, spi, flags, gpio, line, sense = cells(uart["interrupts-extended"])
    check(string(uart["status"]) == "ok" and cells(uart["reg"]) == (0x890000, 0x4000)
          and string(tree[refs[gic]]["compatible"]) == "arm,gic-v3"
          and refs[gpio] == "/soc/pinctrl@f000000" and
          (kind, spi+32, flags, line, sense) == (0, 618, 4, 71, 4), "UART resource comparison")
    check(string(tree["/soc/slim@3ac0000/qca6490"]["compatible"]) == "qcom,btfmslim_slave",
          "BT/FM slave")
    return dict(mhi=rings, bt=supplies(bt, refs, 5), wlan=supplies(wlan, refs, 6))


def peripherals(tree, refs):
    for path, name in (("mss@8a800000", "modem"), ("lpass@17300000", "adsp"),
                       ("ssc@5c00000", "slpi")):
        props = tree["/soc/qcom," + path]
        check(string(props["compatible"]) == "qcom,pil-tz-generic" and
              string(props["qcom,firmware-name"]) == name, "subsystem")
    cameras = {}
    for path, props in tree.items():
        if props.get("compatible") == b"qcom,cam-sensor\0":
            index, = cells(props["cell-index"])
            check(index not in cameras and string(props["status"]) == "ok", "camera slot")
            cameras[index] = {k: target(refs, v) for k, v in props.items() if k.endswith("-src")}
    check(set(cameras) == set(range(4)) and all("eeprom-src" in v for v in cameras.values()),
          "camera links")
    for key, slots in (("ois-src", {0}), ("actuator-src", {0, 3}), ("led-flash-src", {0, 2, 3})):
        check({i for i, v in cameras.items() if key in v} == slots, key)
    candidates = {}
    for name in ("goodix,fingerprint", "awinic,aw8697_haptic", "ir-spi", "qcom,msm-ssc-sensors"):
        candidate, = [p for p, v in tree.items() if v.get("compatible") == name.encode()+b"\0"
                      and v.get("status") == b"ok\0"]
        candidates[name] = candidate
    return dict(cameras=cameras, candidates=candidates)


def compare(data):
    tree, = ufs.forest(data)
    refs = ufs.index(tree)
    return dict(audio=audio(tree, refs), radio=radio(tree, refs), other=peripherals(tree, refs))


def audit(samples, folder_inf):
    identifiers = references(folder_inf)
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
        deps = asl(boot.read(folder, "table.dsl").decode())
        (folder / "entry.dtbo").write_bytes(ufs.overlay(entries))
        bases = list(ufs.split(bases))
        for i, digest in enumerate(boot.MERGED):
            (folder / "base.dtb").write_bytes(bases[i])
            name = f"merged{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=tmp, check=True, timeout=300)
            data = ufs.verify(boot.read(folder, name), digest)
            check(compare(data) == expected, "variant difference")
    return dict(expected, dependencies=deps, reference_ids=identifiers, tier="static",
                physical="NOT_TESTED", windows="UNVERIFIED", bluetooth_STA=0, ipa_STA=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("references", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.samples, args.references), sort_keys=True, indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))
