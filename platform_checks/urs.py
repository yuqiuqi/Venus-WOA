"""Pinned ACPI and INF text projections. Never determines a PnP winner."""
import argparse
from hashlib import sha1
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.gps.gps import fields, sections
from platform_checks.sensor.audit import models
from tools import boot, interfaces, ufs, usb, usb_irq
from tools.reverse_review import run
from tools.ufs import check

PINS = {
    "qcusbfn8350": "63b8eb3d129c78a004169667b5da9d366cbd2cdf",
    "QcUsbFnSsFilter8350": "b6f9624cca5818ee9eeaf8610cfe543b77355469",
    "QcXhciFilter8350": "8de76fa032054200c9d226e8143b2a03eb4deacf",
    "qcursext": "059a14f5a972a8a0fab1bb3954a914b72c058853",
}


def table(text, token):
    data = sections(text)
    family, tag = fields(data, "manufacturer", token)
    check(tag == "ntarm64.10.0...16299", "model decoration")
    rows = models(data.get(family+"."+tag, []))
    check(rows, "missing models")
    return rows


def scores(text, rows):
    data = sections(text)
    result = {}
    for identity, install in rows.items():
        if identity.startswith("urs\\"):
            value, = fields(data, install+".nt", "featurescore")
            check(re.fullmatch("[0-9a-f]{2}", value), "feature byte")
            result[identity] = int(value, 16) << 16
    return result


def project(clean, index, catalog):
    """Only normalized iASL text with the pinned device and package layout."""
    body = interfaces.block(clean, "Device", f"URS{index}")
    header = body.split("Device (", 1)[0]
    hid, = re.findall(r'Name \(_HID, "([A-Z0-9]{4}[0-9A-F]{4})"\)', header)
    cid, = re.findall(r'Name \(_CID, Package \(0x02\) \{ "PNP0CA1", "([A-Z0-9]{4}[0-9A-F]{4})" \}\)', header)
    uid, = re.findall(r"Name \(_UID, (\w+)\)", header)
    status, = re.findall(r"Method \(_STA, 0, NotSerialized\) \{ Return \((\w+)\) \}", header)
    check(uid == ("Zero", "One")[index] and status == ("0x0F", "Zero")[index], "parent state")
    for name, address in (("USB", "Zero"), ("UFN", "One")):
        child = name + str(index)
        before = body.split("Device ("+child+")", 1)[0]
        check(before.count("{") == before.count("}")+1, "child depth")
        node = interfaces.block(body, "Device", child).split("Device (", 1)[0]
        check(re.findall(r"Name \(_ADR, (\w+)\)", node) == [address], "child address")

    def hits(identity):
        return sorted(key for key, rows in catalog.items() if identity.lower() in rows)

    return dict(hid=hid, cid=cid, sta=15 if index == 0 else 0,
                compatible=hits("ACPI\\"+cid),
                host=hits("URS\\"+hid+"&HOST"),
                function=hits("URS\\"+hid+"&FUNCTION"))


def decode(data, pin):
    text = data.decode("utf-8")
    check(text.startswith("\ufeff"), "BOM")
    raw = text.encode("utf-16-le")
    check(sha1(b"blob %d\0" % len(raw)+raw).hexdigest() == pin, "INF identity")
    return text[1:]


def audit(samples, folder):
    aml = ufs.verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(aml)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    usb.asl(text)
    usb_irq.templates(aml, text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    catalog = {}
    components = {}
    for key, pin in PINS.items():
        content = boot.read(folder, key+".inf.txt")
        source = decode(content, pin)
        reject(lambda b: decode(b, pin), content+b"\n")
        token = "%qualcomm%" if key == "qcursext" else "%company%"
        catalog[key] = table(source, token)
        components[key] = scores(source, catalog[key])
        reject(lambda s: table(s, token), source.replace("16299", "16298"))
    primary = "urs\\qcom1a8b&function"
    scores_by_package = {key: hex(values[primary]) for key, values in components.items()
                         if primary in values}
    check(scores_by_package == {"qcusbfn8350": "0x800000", "QcUsbFnSsFilter8350": "0x800000"},
          "primary feature components")
    parents = []
    for i, hid in enumerate(("QCOM1A8B", "QCOM1A8C")):
        result = project(clean, i, catalog)
        check(result["hid"] == hid and result["cid"] == "QCOMFFE1", "parent IDs")
        check(result["compatible"] == ["qcursext"] and result["host"] == ["QcXhciFilter8350"]
              and result["function"] == ["QcUsbFnSsFilter8350"] + ([] if i else ["qcusbfn8350"]),
              "package projection")
        parents.append(result)
    return dict(parents=parents, primary_function_feature=scores_by_package,
                selected="UNKNOWN", windows="NOT_RUN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.folder), sort_keys=True, indent=2))
