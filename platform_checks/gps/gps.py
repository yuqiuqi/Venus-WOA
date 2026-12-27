"""N08 static GPS dependency profile. No Windows APIs, package actions or location data."""
import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import boot, interfaces, ufs
from tools.reverse_review import run
from tools.ufs import check

DIGEST = "22f79a10497132a4467a92474700159e3ed5b99ed2a39fcb21d169e41d3822e7"
CLIENTS = (15063, 16299, 19045, 22000, 22621, 22631, 26100)
HID = "QCOM1A6C"
MINIMUM = 16299


def client(arch, hid, build):
    """Two independent filters. Only selected 10.0 client examples are in scope."""
    check(type(build) is int and build in CLIENTS, "unknown client example")
    return (arch == "arm64" and hid == HID and build >= MINIMUM,
            build >= 22000)


def sections(text):
    """Only the pinned simple headers. Skip opaque records outside queried directives."""
    check("\0" not in text, "nul")
    out = {}
    rows = None
    for line in text.splitlines():
        line = line.partition(";")[0].strip().lower()
        if not line:
            continue
        if line.startswith("["):
            header = re.fullmatch(r"\[([\w.]+)\]", line)
            check(header and header[1] not in out, "section collision or syntax")
            rows = out[header[1]] = []
        else:
            check(rows is not None, "missing section")
            rows.append(line)
    return out


def fields(data, section, key):
    values = [v for k, sep, v in (r.partition("=") for r in data.get(section, ()))
              if sep and k.strip() == key]
    check(len(values) == 1, "directive count " + section + "/" + key)
    parts = [v.strip() for v in values[0].split(",")]
    check(all(parts), "empty field")
    return parts


def package(text):
    data = sections(text)

    def expect(section, key, *values):
        check(fields(data, section, key) == list(values), section + "/" + key)

    expect("version", "class", "sensor")
    expect("version", "driverver", "03/28/2022", "1.0.3454.1100")
    models = "qcgnss_device"
    decoration = f"ntarm64.10.0...{MINIMUM}"
    expect("manufacturer", "%manufacturername%", models, decoration)
    install = "qcgnss_inst"
    expect(models + "." + decoration, "%devdesc%", install, "acpi\\" + HID.lower())
    base = install + ".nt"
    for suffix in ("", ".hw", ".services"):
        expect(base + suffix, "include", "wudfrd.inf")
        expect(base + suffix, "needs", "wudfrd.nt" + suffix)
    wdf = base + ".wdf"
    expect(wdf, "umdfservice", "qcgnss", "qcgnss_install")
    expect(wdf, "umdfserviceorder", "qcgnss")
    expect(wdf, "umdfdirecthardwareaccess", "allowdirecthardwareaccess")
    expect("qcgnss_install", "umdflibraryversion", "2.0")
    expect("qcgnss_install", "servicebinary", r"%13%\qcgnss.dll")
    expect(base + ".coinstallers", "addreg", "coinstallers_addreg")


def firmware(text):
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    for name, ident, deps in (("GPS", HID, r"One) { \_SB.GLNK"),
                              ("GLNK", "QCOM1A84", r"0x02) { \_SB.IPCC, \_SB.RPEN")):
        expected = ("{ Name (_DEP, Package (" + deps + ' }) Name (_HID, "' + ident
                    + r'") Alias (\_SB.PSUB, _SUB) Name (_UID, Zero) }')
        check(interfaces.block(clean, "Device", name) == expected, name)
    check(interfaces.block(clean, "Scope", r"\_SB.GPS") ==
          "{ Method (_STA, 0, NotSerialized) { Return (0x0F) } }", "GPS scope")


def faults(fn, text, needles):
    for token in needles:
        check(token in text, "missing injection site")
        try:
            fn(text.replace(token, "X" + token[1:]))
        except ValueError:
            continue
        raise ValueError("surviving fault " + token)
    return len(needles)


def audit(samples, folder):
    raw = ufs.verify(boot.read(folder, "qcgnss8350.inf"), DIGEST)
    text = raw.decode("utf-16-le").removeprefix("\ufeff").lower()
    package(text)
    aml = ufs.verify(boot.read(samples, "venus-dsdt.aml"), ufs.PINS["venus-dsdt.aml"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "gps.aml").write_bytes(aml)
        run(["iasl", "-d", "gps.aml"], work)
        asl = (work / "gps.dsl").read_text()
    firmware(asl)
    bad_inf = faults(package, text, ("16299", "ntarm64", "qcom1a6c", "wudfrd.inf",
                                    "wudfrd.nt.hw", "wudfrd.nt.services", "umdfserviceorder",
                                    "qcgnss.dll", "allowdirecthardwareaccess", "umdflibraryversion",
                                    "coinstallers_addreg", "1.0.3454.1100", "[manufacturer]"))
    bad_asl = faults(firmware, asl, ("QCOM1A6C", "QCOM1A84", r"\_SB.GLNK", r"\_SB.IPCC",
                                    r"\_SB.RPEN", r"\_SB.GPS", "0x0F"))
    return {"scope": "static ARM64 client examples only",
            "rejected": {"inf": bad_inf, "asl": bad_asl},
            "examples": [{"build": b, "model_filter": model, "inbox_reflector_inf": inbox}
                         for b in CLIENTS for model, inbox in [client("arm64", HID, b)]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.folder), indent=2))
