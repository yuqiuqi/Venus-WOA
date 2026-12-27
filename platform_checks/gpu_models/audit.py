"""V06. Project reference graphic models under explicit revision assumptions."""
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from contracts.hrv import replay as hrv
from contracts.video.replay import reject
from platform_checks.sensor.audit import fields, models, sections
from tools import boot, interfaces, ufs
from tools.reverse_review import run
from tools.ufs import check, verify

KEY = r"acpi\ven_qcom&dev_1a36"
SUB = KEY + "&subsys_mtp08350"
PINS = {
    "qcdx8350.inf": "23ae9472a41a1004aa54f539cffc4873c9a6c950e91d798aa21f48edad810222",
    "qcdx_ffu8350.inf": "629edd43d8237bef0437493229db227fba9e6bfe7f4f5aa1ea3dfd4e3fd131ba",
    "qcdxext_mtp8350.inf": "a9163840cce5cbd698d23ea2155f7fdbb005d554006b37c673e560d40c7bdf77"
}


def images():
    # One representative for each tier nibble, JTAG high nibble and
    # family comparison outcome. High JTAG nibble zero after masking.
    raw, masked = set(), set()
    for family in (0, 105):
        for tier in range(16):
            for nibble in range(16):
                raw.add(hrv.evaluate(tier, nibble << 28, family))
            masked.add(hrv.evaluate(tier, 0xfffff, family))
    return raw, masked


def index(rows):
    entries = models(rows)
    check(KEY in entries, "generic model")
    base = entries.pop(KEY)
    revisions = {}
    for name, section in entries.items():
        match = re.fullmatch(re.escape(KEY) + r"&rev_([0-9a-f]{4})", name)
        check(match, "revision suffix")
        revisions[int(match[1], 16)] = section
    return base, revisions


def partition(revisions):
    raw, masked = images()
    keys = set(revisions)
    return sorted(keys & masked), sorted((keys & raw) - masked), sorted(keys - raw)


def read_models(data, extension=False):
    tag = "ntarm64.10.0...16299"
    check(fields(data, "version", "driverver") == ["11/23/2021", "29.0.3360.7700"]
          and fields(data, "version", "class") == ["extension" if extension else "display"]
          and fields(data, "manufacturer", "%qc%") == ["qc", tag], "package profile")
    return data.get("qc."+tag, [])


def config(data, section, tag, filename, group, extension=False):
    check(tag in fields(data, section, "addreg") and group in fields(data, section, "copyfiles"),
          "configuration links")
    check(filename in data.get(group, []) and fields(data, "destinationdirs", group) == ["13"],
          "configuration copy")
    key = "acpiextfile" if extension else "acpibasefile"
    target = "%13%\\" + filename if extension else filename
    rows = [[x.strip() for x in row.split(",")] for row in data.get(tag, [])]
    check([r for r in rows if r[2:3] == [key]] == [["hkr", "", key, "%reg_sz%", target]],
          "configuration reference")


def display(text, ffu=False):
    data = sections(text)
    base, revisions = index(read_models(data))
    root = "qcdx_inst" if ffu else "qcdx_inst_base"
    check(base == root, "generic section")
    groups = {"": [0xd13, 0x912, 0xd15, 0x913]} if ffu else {
        "": [0x1800, 0x1807, 0x1810, 0x1823, 0x1818],
        "_54": [0x1825, 0x1804], "_71": [0x1805, 0x1827, 0x1819]}
    check(revisions == {n: root+s for s, ids in groups.items() for n in ids}, "revision table")
    for suffix in groups:
        section = root + suffix + ("" if ffu else ".nt")
        check(fields(data, section, "featurescore") == ["d1"], "feature score")
        group = "qcdx.files.ntarm_13" + ("" if ffu else suffix or "_base")
        config(data, section, "qcdx_acpiconfig"+suffix, "qcdxkmbase8350"+suffix+".bin", group)
    return partition(revisions)


def extra(text):
    data = sections(text)
    name = "qcdx_inst_ext_8350"
    check(models(read_models(data, True)) == {SUB: name}, "extension ID")
    config(data, name+".nt", "qcdx_8350_acpiconfigext", "qcdxkmext8350_mtp.bin",
           "qcdx.files.ntarm_13", True)
    check("qcdx_8350_panelcfgoverrides" in fields(data, name+".nt", "addreg") and
          data.get("qcdx_8350_panelcfgoverrides"), "panel section")


def context(clean):
    gpu = interfaces.block(clean, "Device", "GPU0")
    check(gpu.startswith(r'{ Name (_HID, "QCOM1A36") Alias (\_SB.PSUB, _SUB) ') and
          re.findall(r'Name \(PSUB, "(\w+)"\)', clean) == ["MTP08350"], "default identity")
    verify(gpu.encode(), "4752e8ccb0a90f8801d5d86c82ec1f174f9d297c5418488eee0dbf2eb2c1a5ec")


def audit(samples, sources, inputs):
    hrv.private(samples, sources)
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    context(clean)
    for marker in ("QCOM1A36", "MTP08350", r"Alias (\_SB.PSUB, _SUB)"):
        reject(context, clean.replace(marker, "unknown"))
    blobs = []
    for path, pin in PINS.items():
        content = verify(boot.read(inputs, path), pin)
        reject(lambda d: verify(d, pin), content[:-1])
        blobs.append(content.decode("utf-16"))
    standard, ffu, extension = blobs
    primary = display(standard)
    alternate = display(ffu, True)
    extra(extension)
    for fn, data, needles in [
        (display, standard, ("REV_1804", "REV_1805", "AcpiBaseFile", "FeatureScore", "16299")),
        (lambda x: display(x, True), ffu, ("REV_0912", "qcdxkmbase8350.bin", "FeatureScore")),
        (extra, extension, ("SUBSYS_MTP08350", "AcpiExtFile", "QCDX_8350_PanelcfgOverrides")),
    ]:
        for needle in needles:
            reject(fn, data.replace(needle, "changed"))
    for label, groups in [("Display", primary), ("FFU", alternate)]:
        for category, ids in zip(("masked", "other arithmetic", "outside"), groups):
            print(label, category, [f"{x:04X}" for x in ids])
    print("Two generic display models, one conditional MTP extension")
    print("Installed revision UNKNOWN, Windows selection UNKNOWN, physical NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("samples", type=Path)
    parser.add_argument("sources", type=Path)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    audit(args.samples, args.sources, args.inputs)
