"""Pinned SEN2 and sensor INF text audit. Offline only, no PnP calls."""
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.gps.gps import fields, sections
from platform_checks.scss.replay import declarations
from tools import boot, interfaces, ufs
from tools.reverse_review import run
from tools.ufs import check, verify

PINS = {
    "qcSensors.inf": "cc77cfd51269180d4dcf8a6cf3c0bf086de5c6758d983ccb3ca6b2e461f68374",
    "qcSensorsConfig8350.inf": "9deba6fe329e603f49d2b73e0064c7da6bcb74a5e7fd09916c635089f629d493",
}
BUILDS = (15063, 16299, 17134, 19045, 22000, 22621, 22631, 26100)


def identifiers(primary, compatible, subsystem):
    for name in (primary, compatible, subsystem):
        check(re.fullmatch("[A-Z0-9]{4}[0-9A-F]{4}", name), "ID shape")
    return ("acpi\\" + compatible.lower(),
            f"acpi\\ven_{primary[:4]}&dev_{primary[4:]}&subsys_{subsystem}".lower())


def filters(arch, build):
    check(type(build) is int and build in BUILDS, "selected client build")
    return arch == "arm64" and build >= 17134, arch == "arm64" and build >= 16299


def firmware(clean):
    declarations(clean)
    device = interfaces.block(clean, "Device", "SEN2")
    check(r"Alias (\_SB.PSUB, _SUB)" in device, "subsystem alias")
    primary, = re.findall(r'Name \(_HID, "(\w+)"\)', device)
    compatible, = re.findall(r'Name \(_CID, "(\w+)"\)', device)
    subsystem, = re.findall(r'Name \(PSUB, "(\w+)"\)', clean)
    check(subsystem == "MTP08350", "reference PSUB")
    return identifiers(primary, compatible, subsystem)


def models(rows):
    found = {}
    for row in rows:
        key, sep, value = row.partition("=")
        parts = [s.strip() for s in value.split(",")]
        check(key.strip() and sep and len(parts) == 2 and all(parts), "model syntax")
        install, identity = parts
        check(identity not in found, "duplicate model")
        found[identity] = install
    return found


def inventory(data, section, groups):
    check(fields(data, section, "copyfiles") == groups, "selected copy groups")
    copied = []
    for group in groups:
        check(fields(data, "destinationdirs", group) == ["13"], "store destination")
        copied.extend(data.get(group, []))
    sources = [row.partition("=")[0].strip() for row in data.get("sourcedisksfiles", [])]
    check(copied and len(copied) == len(set(copied)) and
          sorted(copied) == sorted(sources), "copy inventory")
    return set(copied)


def packages(base, extension, ids):
    a, b = sections(base), sections(extension)
    for inf, kind, token, family, minimum, version, size, key, install in (
            (a, "sensor", "%manufacturername%", "sensor_device", 17134,
             "1.0.4035.6900", 1, ids[0], "sensor_inst"),
            (b, "extension", "%qcom%", "sensor_config", 16299,
             "1.0.3933.9300", 36, ids[1], "sensor_inst_node1")):
        tag = "ntarm64.10.0..." + str(minimum)
        check(fields(inf, "version", "class") == [kind] and
              fields(inf, "version", "driverver")[1:] == [version], "version")
        check(fields(inf, "manufacturer", token) == [family, tag], "model selection")
        entries = models(inf.get(family+"."+tag, []))
        check(len(entries) == size and entries.get(key) == install, "selected model")
    for section, name, expected in [
        ("sensor_inst.nt.services", "addservice", ["wudfrd", "0x000001fa", "wudfrd_serviceinstall"]),
        ("wudfrd_serviceinstall", "servicebinary", [r"%13%\wudfrd.sys"]),
        ("sensor_inst.nt.wdf", "umdfservice", ["qcsensors", "qcsensors_install"]),
        ("sensor_inst.nt.wdf", "umdfdirecthardwareaccess", ["allowdirecthardwareaccess"]),
        ("qcsensors_install", "umdflibraryversion", ["2.33.0"]),
        ("qcsensors_install", "umdfextensions", ["sensorscx0102"]),
        ("qcsensors_install", "servicebinary", [r"%13%\qcsensors.dll"]),
        ("sensor_inst.nt.hw", "addreg", ["hardware_registry_base_common"]),
    ]:
        check(fields(a, section, name) == expected, "base dependency")
    base_files = inventory(a, "sensor_inst.nt", ["sensordrivercopy"])
    check(base_files == {"qcsensors.dll"}, "base file")
    groups = ["system_dir", "configfiles", "platinfofiles", "pathconfigfile"]
    files = inventory(b, "sensor_inst_node1.nt", groups)
    check([len(b[g]) for g in groups] == [1, 35, 6, 1] and
          "libsdsprpc.dll" in b["system_dir"] and "sns_device_orient.json" in b["configfiles"]
          and "wudfrd.sys" not in files, "reference file profile")
    rows = a.get("hardware_registry_base_common", [])
    check(len(rows) == 1, "metadata count")
    row = [part.strip() for part in rows[0].split(",")]
    check(row[:4] == ["hkr", "", '"registered_sensors"', "%reg_multi_sz%"] and
          len(row[4:]) == len(set(row[4:])) == 14, "sensor list")
    for tag in ("accel", "gyro", "mag", "ambient_light", "proximity", "rotv", "hinge_angle"):
        check(f'"{tag}"' in row[4:], "reference sensor tag")
    for node, number in (("sensor_inst_node1", "0"), ("sensor_inst_node2", "1")):
        group = node + "_addreg"
        check(group in fields(b, node+".nt.hw", "addreg"), "node association")
        items = [tuple(p.strip() for p in line.split(",")) for line in b.get(group, [])]
        expected = {("hkr", "", label, "%reg_dword%", number)
                    for label in ('"hw_id"', '"rigid_body"')}
        check(len(items) == 2 and set(items) == expected, "reference node tags")
    return len(base_files), len(files)


def audit(samples, inputs):
    name = "venus-dsdt.aml"
    raw = verify(boot.read(samples, name), ufs.PINS[name])
    check(raw[45:60] == b"\x08PSUB\x0dMTP08350\0", "initial subsystem")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(raw)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    ids = firmware(clean)
    check(ids == (r"acpi\qcom1a67", r"acpi\ven_qcom&dev_1a93&subsys_mtp08350"), "projection")
    for token in ("QCOM1A93", "QCOM1A67", 'Name (PSUB, "MTP08350")', r"Alias (\_SB.PSUB, _SUB)"):
        reject(firmware, clean.replace(token, "unknown"))
    blobs = []
    for path, pin in PINS.items():
        data = verify(boot.read(inputs, path), pin)
        reject(lambda d: verify(d, pin), data[:-1])
        blobs.append(data.decode("utf-16"))
    base, extension = blobs
    counts = packages(base, extension, ids)
    for token in ("ACPI\\QCOM1A67", "17134", "2.33.0", '"hinge_angle"', '"accel"',
                  "SensorsCx0102", r"%13%\WUDFRd.sys"):
        reject(lambda x: packages(x, extension, ids), base.replace(token, "unknown"))
    for token in ("1A93&SUBSYS_MTP08350", "16299", '"RIGID_BODY"',
                  "sns_device_orient.json", "libsdsprpc.dll"):
        reject(lambda x: packages(base, x, ids), extension.replace(token, "unknown"))
    print("Reference IDs", *ids)
    print("Base and Node1 copy counts", *counts, "WUDFRd.sys absent from both lists")
    print("14 registration tags including hinge_angle, reference node tags 0 and 1")
    for build in BUILDS:
        print("ARM64 10.0 build", build, "base and extension filters", *filters("arm64", build))
    print("Installed IDs UNKNOWN, package selection UNKNOWN, sensor operation NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("samples", type=Path)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    audit(args.samples, args.inputs)
