"""V06. Compare pinned graphics stream declarations without configuring an IOMMU."""
import argparse
from pathlib import Path
import re

from contracts.adreno import replay as gpu
from contracts.video.replay import reject
from platform_checks.sensor.audit import fields, models, sections
from tools import boot, ufs
from tools.ufs import cells, check, verify

PINS = {
    "qciommu.inf": "5f8a939c3419bb735cda3b77052d03567dd9d862c20d9c07d1042a118d58ef8d",
    "qciommuext8350.inf": "ca2772b1c84e276af875e57099bbe4845b3cf32cf1bda8fdb3a4adc42c2755cb",
    "qcsmmu8350.inf": "c8e86a6d4aabf0a1465185f7c0fa50bb9e8a6b92223e0d74a97bdcef3a4eb435",
}


def join(table, rows):
    """Only one client and one distinct pair per bank in this comparison."""
    check(table and len(table) % 3 == 0, "triple count")
    check(all(type(x) is int and 0 <= x <= 255 for x in table), "table bytes")
    expected = {}
    for i in range(0, len(table), 3):
        client, bank, vm = table[i:i+3]
        check(client == table[0] and bank not in expected, "context key")
        expected[bank] = (client, vm)
    result = {}
    for row in rows:
        check(len(row) == 8 and all(type(x) is int and 0 <= x <= 255 for x in row), "map bytes")
        client, vm, bank, entry, hi, lo, mh, ml = row
        check(entry == 255 and expected.get(bank) == (client, vm) and bank not in result,
              "map key")
        pair = (hi * 256 + lo, mh * 256 + ml)
        check(pair not in result.values(), "ambiguous pair")
        result[bank] = pair
    check(result.keys() == expected.keys(), "missing bank")
    return result


def reverse_pairs(banks):
    def swap(n):
        return int.from_bytes(n.to_bytes(2, "big"), "little")
    return {k: (swap(s), swap(m)) for k, (s, m) in banks.items()}


def project(banks, devices):
    inverse = {pair: bank for bank, pair in banks.items()}
    check(len(inverse) == len(banks) and devices and set(devices.values()) <= inverse.keys(),
          "pair coverage")
    matched = {label: inverse[pair] for label, pair in devices.items()}
    return matched, sorted(banks.keys() - set(matched.values()))


def octets(tokens):
    check(all(re.fullmatch("0x[0-9a-f]{2}", x) for x in tokens), "byte syntax")
    return [int(x, 16) for x in tokens]


def maps(rows):
    table, records = [], []
    for line in rows:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2 or not parts[1].startswith("1\\"):
            continue
        check(parts[0] == "hkr" and parts[2:4] == ['"map"', "%reg_binary%"], "map record")
        path = parts[1].split("\\")
        if path == ["1", "ctxi"]:
            table.append(octets(parts[4:]))
        else:
            check(path[:2] == ["1", "s2cb"] and len(path) == 5, "map path")
            records.append(octets(path[2:] + parts[4:]))
    check(len(table) == 1 and table[0][::3] == [3]*5, "graphics client")
    return join(table[0], records)


def identifiers(data, name):
    values = {}
    for line in data[name+"_hardware_registry_base"]:
        fields_ = [s.strip() for s in line.split(",")]
        if fields_[2:3] != ['"guid"']:
            continue
        check(len(fields_) == 5 and fields_[0] == "hkr" and fields_[3] == "%reg_sz%"
              and fields_[1] not in values, "identifier row")
        values[fields_[1]] = fields_[4]
    check(set(values) == {r"parameters\0", r"parameters\1"} and
          len(set(values.values())) == 2, "two identifiers")
    return values


def packages(base, extension, controller):
    iom, ext, sm = map(sections, (base, extension, controller))
    suffix = ".ntarm64.10.0...16299"
    for data, code, name in [(iom, "1a8f", "iommu"), (sm, "1a09", "smmu")]:
        check(models(data["qc"+suffix]) == {"acpi\\qcom"+code: name+"_device"}, "model")
        check(fields(data, name+"_device.nt.services", "addservice") ==
              ["qc"+name, "%spsvcinst_assocservice%", name+"_service_inst"], "service")
    sub = r"acpi\ven_qcom&dev_1a8f&subsys_mtp08350"
    check(models(ext["extension"+suffix]).get(sub) == "iommu_device_ext", "extension")
    check("iommu_hardware_registry_base" in fields(ext, "iommu_device_ext.nt.hw", "addreg")
          and "smmu_hardware_registry_base" in fields(sm, "smmu_service_inst", "addreg")
          and identifiers(ext, "iommu") == identifiers(sm, "smmu"), "GUID links")
    dynamic = "smmu_device_registry_settings_dynamic"
    check(dynamic in fields(sm, "smmu_device.nt", "addreg"), "dynamic link")
    return maps(sm[dynamic])


def audit(samples, merged, inputs):
    texts = []
    for path, pin in PINS.items():
        content = verify(boot.read(inputs, path), pin)
        reject(lambda b: verify(b, pin), content[:-1])
        texts.append(content.decode("utf-16").lower())
    banks = packages(*texts)
    for i, token in [(0, "qcom1a8f"), (1, "mtp08350"), (1, '"guid"'),
                     (2, "qcom1a09"), (2, "1\\ctxi"), (2, "1\\s2cb"), (2, "addservice")]:
        changed = texts.copy()
        changed[i] = changed[i].replace(token, "changed")
        reject(lambda t: packages(*t), changed)
    for i in range(4):
        name = "venus-android.dtb" if not i else f"m{i-1}.dtb"
        blob = verify(boot.read(samples if not i else merged, name),
                      ufs.PINS[name] if not i else boot.MERGED[i-1])
        tree, = ufs.forest(blob)
        gpu.compare(tree)
        nodes = {x: gpu.CONTEXT+x for x in ("user", "lpac", "secure")}
        nodes["gmu"] = gpu.MANAGER
        pairs = {k: cells(tree[v]["iommus"])[1:] for k, v in nodes.items()}
        check(set(reverse_pairs(banks).values()).isdisjoint(pairs.values()), "reverse overlap")
        matched, remaining = project(banks, pairs)
        check(matched == {"user": 0, "lpac": 2, "secure": 1, "gmu": 4}
              and remaining == [3], "conditional overlap")
        print(name, matched, "unpaired bank", remaining)
    print("High-byte-first hypothesis only. Ownership UNKNOWN. Physical NOT_TESTED.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("samples", "merged", "inputs"):
        parser.add_argument(key, type=Path)
    audit(**vars(parser.parse_args()))
