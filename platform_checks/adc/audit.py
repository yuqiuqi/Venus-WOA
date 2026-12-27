"""Static ADC1 comparison on pinned inputs only. Never execute firmware."""
import argparse
from pathlib import Path
import re
from struct import unpack
from tempfile import TemporaryDirectory

from contracts.video.replay import reject
from platform_checks.sensor.audit import fields, models, sections
from tools import boot, interfaces, tm7, ufs
from tools.reverse_review import run
from tools.ufs import cells, check, verify

PINS = {
    "amlresrc.h": "3092310bc5e9c80710cff44da7a30f4c40a4154744e515e1d5a2f910995bb497",
    "utresrc.c": "334d50612096eec4c6a4933a46ac6bd53cc8fd6194225071cb9221ff320ef911",
    "qcadc8350.inf": "dd1fece736527aa10b47354c3265eb6351e90271d82076f3df6cbc88cc4c7ac9",
}


def evidence(inputs):
    files = []
    for name, digest in PINS.items():
        data = verify(boot.read(inputs, name), digest)
        reject(lambda b: verify(b, digest), data[:-1])
        files.append(data.decode("utf-16" if name.endswith(".inf") else "utf8"))
    header, validator, text = files
    check(re.search(r"AML_RESOURCE_MAX_SERIALBUSTYPE\s+4\b", header)
          and re.search(r"common_serial_bus.type >\s+AML_RESOURCE_MAX_SERIALBUSTYPE\)\)"
                        r".*?return \(AE_AML_INVALID_RESOURCE_TYPE\);", validator, re.S),
          "ACPICA limit")
    inf = sections(text)
    check(models(inf["standard.ntarm64.10.0...16299"]) == {r"acpi\qcom1a11": "adc_device"}
          and "resources_dir" in fields(inf, "adc_device.nt", "copyfiles")
          and fields(inf, "destinationdirs", "resources_dir") == ["13"]
          and inf["resources_dir"] == ["adc1.bin"]
          and fields(inf, "adc_device.nt", "addreg") == ["adc_resource_registry"]
          and [x.strip() for x in inf["adc_resource_registry"][0].split(",")] ==
          ["hkr", r"0\default_resources", '"path"', "%reg_sz%", r"%13%\adc1.bin"],
          "ADC resource dependency")


def decode(raw):
    check(len(raw) == 44, "pair extent")
    offsets = []
    for start in (0, 22):
        desc = raw[start:start+22]
        fields_ = unpack("<BHBBBBHBH", desc[:12])
        check(fields_[:6] == (142, len(desc)-3, 1, 0, 193, 2) and fields_[7:] == (1, 0)
              and desc[12:] == b"\\_SB.SPMI\0", "detached shape")
        offsets.append(fields_[6])
    check(offsets == [0x3100, 0x3400], "flag sequence")
    return offsets


def reference(samples):
    name = "venus-dsdt.aml"
    data = verify(boot.read(samples, name), ufs.PINS[name])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"ref.aml").write_bytes(data)
        run(["iasl", "-d", "ref.aml"], work)
        text = boot.read(work, "ref.dsl").decode()
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    adc = interfaces.block(clean, "Device", "ADC1")
    verify(adc.encode(), "97df6a7ee240b1afc4ca6026be5bb1b22c91848a2875ae18b9ceaf55e923f15d")
    check(r'Name (NAM, Buffer (0x0A) { "\\_SB.SPMI" })' in adc and
          "Concatenate (VUSR, NAM, Local1) Concatenate (VBTM, NAM, Local2) "
          "Concatenate (Local1, Local2, Local3) Concatenate (Local3, INTB, Local0)" in adc,
          "fragment order")
    parts = re.findall(r"Name \((VUSR|VBTM), Buffer \(0x0C\) \{ ([^}]+) \}\)", adc)
    check([name for name, _ in parts] == ["VUSR", "VBTM"], "two buffers")
    pair = b"".join(bytes(int(x, 16) for x in values.split(",")) + b"\\_SB.SPMI\0"
                    for _, values in parts)
    offsets = decode(pair)
    for i in range(len(pair)):
        reject(decode, pair[:i] + bytes([pair[i] ^ 1]) + pair[i+1:])
    return offsets


def audit(samples, merged, inputs):
    evidence(inputs)
    offsets = reference(samples)
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        tm7.extract(tree, i != 0)
        for path, value, label in zip((tm7.ADC, tm7.TM), offsets, (b"eoc-int-en-set", b"threshold")):
            props = tree[path]
            check(cells(props["reg"]) == (value,) and props["interrupt-names"] == label+b"\0"
                  and cells(props["interrupts"]) == (0, value >> 8, 0, 1), "DT comparison")
    print("ADC1 pair, four DT comparisons, 44 bit changes and three truncations")
    print("Vendor type 193 exceeds ACPICA limit 4. Windows interpretation UNKNOWN.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("samples", "merged", "inputs"):
        parser.add_argument(key, type=Path)
    audit(**vars(parser.parse_args()))
