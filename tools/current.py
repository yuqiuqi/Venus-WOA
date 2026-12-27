"""Join the public C helper matrices and integration probe without promoting drivers."""
import argparse
from hashlib import sha256
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import evidence, platform_probe as probe
from .reverse_review import ROOT
from .ufs import check, verify

SOURCE = "8cd16ed7e870795ff841784c729a08b6fe50d0bc"
BUNDLE = "06e80912a1507a3646439cdee7cd3178c82c5e25559535fbebfbe76ada3a4e67"
COMBINED = "cda781967f13a907e2e760324c41a9448f2e121ef490da5909cddc4a0d890aa5"
# Report basename, exact public stdout, Linux AArch64 test executable.
PINS = {
    "nfc": ("nfc-resource.md",
        "05c2cb27b868870047c7450db10f0bf2a43e206d5d66b5167ef2d03f99a0ac11",
        "50425a91b51e5ce6e9c6950cf86bdf2c8dcce6671b9ddfdf5e10e11b7da83bd9"),
    "buttons": ("buttons.md",
        "f33037def5e85bf5e43e9e6429bc35006672e5afe1bdf2ac60c13ffb9e3862f6",
        "243453581435e730163d1aee97f224249c00c10f417e94cdfaeb852c339c3eeb"),
    "haptic": ("haptics.md",
        "d52880abddc8168ba3d36a5b6855e63639517d97a5919270f50754298ba708c3",
        "b9feb6897f05ce91410f827acdd53c8b1bc8f207d5f918e1a8aa0488242ecc55"),
    "gpi": ("gpi.md",
        "0383f3e16c474016e4f6d79783b653580b99d47f6258fd4d81be05b539585e67",
        "bfd0be01cc03832dab26967c437f87cad77e9b7048779fbc4863295ca22c9dc7"),
    "tm7": ("tm7.md",
        "e7ec55b6818b8a65d453a4f52da7e922b5f271c4e5d2191ca23763395523e1ce",
        "d239ee97d2f6c08dc8304bc543befee3be52673df12bb966fc046a341ee70894"),
    "rtc": ("rtc.md",
        "6870b365d2553fe71a169bd5e3074a1457071095c80080e0572bed22f9398c72",
        "60b82f6410396735f2947e77f58c105eb0241c90097b870b4f8eed4fc60774b6"),
    "pci_intx": ("pci-intx.md",
        "84ebff07b91f013a313ce27fc636903b7596400e4560f08341027c12f225f0fb",
        "46102a12e4b42cd08f8e57571f848d3958906be6c30bcfb1f5f683c991cc8ec2"),
    "h4": ("h4.md",
        "7c276ecbf1168cfb3f188b436a725f20aa0c806b46357a314db5ec9288b7c6cd",
        "9f175e64aa47775cea4cd6ec12de468eb9b7f7a9114625f6577d9c9d507382f0"),
    "camera": ("camera.md",
        "c246f4c154ddcbe495eb20ef4831bf5114d926266eb9f398d1e4359e0f242f79",
        "9d4520b947b265c67073c0cd5420d3a6315d7e6428f1e8b9bc26c5789b6ffee6"),
    "gamut": ("gamut.md",
        "7867b92bd48fa7ec260f64736c2b07931d34ec6a4811dfea7722a13608a0c951",
        "fa9a81ed4212f4da19e5887ac8bfe9f640b77c44fbc5f6a4afbb42af1f1eac16"),
}


def bundle():
    digest = sha256()
    paths = [path for pattern in ("tools/*.py", "tools/*.[ch]", "tests/*.c",
                                  "tests/linux_start.S", "tests/cross_layout.sh")
             for path in ROOT.glob(pattern) if path.name != "current.py"]
    for path in sorted(paths):
        name = path.relative_to(ROOT).as_posix()
        digest.update(name.encode() + b"\0" + bytes.fromhex(evidence.source_hash(name)))
    return digest.hexdigest()


def execute(name):
    check(name in PINS or name == "platform_probe", "unexpected module")
    print("Running", name, file=sys.stderr, flush=True)
    with TemporaryDirectory() as tmp:
        return subprocess.run([sys.executable, "-B", "-m", "tools." + name], cwd=ROOT,
                              env=dict(os.environ, TMPDIR=tmp, LC_ALL="C"), timeout=1200,
                              check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).stdout


def validate(data, output, elf):
    verify(data, output)
    check(elf.encode() in data, "missing ELF")


def integration():
    data = verify(execute("platform_probe"), COMBINED)
    result = json.loads(data)
    check(result["features"] == probe.scope() and result["arm64_coff"] == probe.inventory()
          and result["pe_link"] == "BLOCKED" and result["wdk"] == "NOT_ATTEMPTED"
          and result["windows"] == "NOT_RUN", "integration mismatch")
    return result


def report(replay=False):
    check(bundle() == BUNDLE and probe.bundle() == probe.BUNDLE, "source inventory")
    check(tuple(PINS) == tuple(probe.EXTRA), "matrix coverage")
    scope = probe.scope()
    objects = probe.inventory()
    base = evidence.report(replay)
    helpers = base["helpers"]
    for name, (doc, output, elf) in PINS.items():
        check((ROOT / "docs/research" / doc).is_file(), "missing report")
        if replay:
            validate(execute(name), output, elf)
        helpers.append(dict(helper=name, features=probe.EXTRA[name][1], report=doc,
                            c_sha256=evidence.source_hash(f"tools/{name}.c"),
                            linux_arm64_elf=elf, arm64_coff=objects[name], output_sha256=output,
                            command=["python3", "-B", "-m", "tools." + name],
                            replay="MATCHED" if replay else "NOT_RUN"))
    for row in base["features"]:
        links = scope[row["ID"]]
        row.update(helpers=links["helpers"], optional=links["optional"])
    combined = dict(command=["python3", "-B", "-m", "tools.platform_probe"],
                    output_sha256=COMBINED, replay="NOT_RUN")
    if replay:
        combined.update(replay="MATCHED", result=integration())
    check(bundle() == BUNDLE, "inputs changed during report")
    return dict(source_commit=SOURCE, helper_bundle_sha256=BUNDLE, integration=combined,
                helpers=helpers, features=base["features"], driver_states=base["driver_states"],
                windows=base["windows"], source_license=base["source_license"], scope=base["scope"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--replay", action="store_true", help="execute all matrices and integration")
    print(json.dumps(report(parser.parse_args().replay), sort_keys=True, indent=2))
