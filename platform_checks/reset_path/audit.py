"""Read-only text witnesses for two distinct reset module declarations."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re

from tools import boot
from tools.ufs import check

SEAL = "8686dbdb3c7fda0a46da1f273355b63cf6cced618e187b4e2cee248b38d23cdc"
BOARD = "$(PACKAGE_NAME)/Device/$(TARGET_DEVICE)/"
VENDOR = "3AE17DB7-3CC5-4B89-9304-9549211057EF"
COMMON = "4B28E4C7-FF36-4E10-93CF-A82159E777C5"


def inputs(root, manifest, seal):
    raw = boot.read(manifest.parent, manifest.name)
    check(hashlib.sha256(raw).hexdigest() == seal, "manifest mismatch")
    return {r["key"]: boot.source(boot.read(root, r["key"]), r["blob"])
            for r in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t")}


def lines(text):
    return [row for line in text.splitlines() if (row := line.partition("#")[0].strip())]


def section(rows, name):
    header = "[" + name + "]"
    check(rows.count(header) == 1, name)
    result = []
    for row in rows[rows.index(header) + 1:]:
        if row.startswith("["):
            break
        result.append(row)
    return result


def field(rows, key):
    pairs = [row.partition("=") for row in rows]
    values = [v.strip() for k, eq, v in pairs if eq and k.strip() == key]
    check(len(values) == 1, key)
    return values[0]


def identity(rows, guid, module):
    defines = section(rows, "Defines")
    check(field(defines, "FILE_GUID").upper() == guid.upper(), "GUID")
    check(field(defines, "MODULE_TYPE") == module, "type")


def once(rows, entry):
    check(rows.count(entry) == 1, entry)


def apriori(rows, entry):
    check(rows and rows[0] == "APRIORI DXE {" and rows[-1] == "}", "envelope")
    depth = hits = 0
    for i, row in enumerate(rows):
        if row == entry:
            check(depth == 1, "nested entry")
            hits += 1
        depth += row.count("{") - row.count("}")
        check(depth > 0 or i == len(rows) - 1, "early close")
    check(depth == 0 and hits == 1, "APRIORI")


def volume(rows):
    once(section(rows, "FD.SM8350_EFI"), "FV = FVMAIN_COMPACT")
    compact = section(rows, "FV.FVMAIN_COMPACT")
    once(compact, "SECTION FV_IMAGE = FVMAIN")
    once(compact, "!include AndromedaPkg/Andromeda.fdf.inc")
    main = section(rows, "FV.FvMain")
    expected = ["!include " + path for path in (
        BOARD + "APRIORI.inc", BOARD + "DXE.inc", "$(PACKAGE_NAME)/Include/ACPI.inc",
        "$(PACKAGE_NAME)/Include/FDT.inc", "AndromedaPkg/Frontpage.fdf.inc")]
    check([x for x in main if x.startswith("!include")] == expected, "main includes")


def exclude(rows):
    text = "\n".join(rows).lower()
    for token in ("ResetSystemRuntimeDxe", COMMON, VENDOR):
        check(token.lower() not in text, "unexpected direct reference")


def strip_comments(source):
    return re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.S)


def dispatch(text):
    code = " ".join(strip_comments(text).split())
    for mode in ("Warm", "Cold", "Shutdown"):
        check(code.count(f"case EfiReset{mode}: Reset{mode} ();") == 1, mode)


def trace(raw):
    r = {k: lines(v) for k, v in raw.items()}
    once(r["build"], 'PlatformName = "SurfaceDuo2"')
    once(r["build"], 'PackageName = PlatformName+"Pkg"')
    once(r["build"], 'self.env.SetValue("ACTIVE_PLATFORM", PackageName+"/"+PlatformName+".dsc", "Platform Hardcoded")')
    dsc = section(r["dsc"], "Defines")
    check(field(dsc, "PLATFORM_NAME") == "SurfaceDuo2"
          and field(dsc, "PACKAGE_NAME") == "$(PLATFORM_NAME)Pkg"
          and field(dsc, "FLASH_DEFINITION") == "$(PACKAGE_NAME)/$(PLATFORM_NAME).fdf", "platform")
    once(r["dsc"], "!include " + BOARD + "DXE.dsc.inc")
    once(r["dsc"], "!include AndromedaPkg/Andromeda.dsc.inc")
    volume(r["fdf"])
    path = BOARD + "Binaries/QcomPkg/Drivers/ResetRuntimeDxe/ResetRuntimeDxe.inf"
    once(section(r["DXEd"], "Components.common"), path)
    once(r["DXE"], "INF " + path)
    apriori(r["APRIORI"], "INF " + path)
    fragments = ("fdf", "APRIORI", "DXE", "inc", "fdt", "frontf", "andf")
    for key in fragments:
        exclude(r[key])
        count = "\n".join(r[key]).lower().count("resetruntimedxe.inf")
        check(count == int(key in ("DXE", "APRIORI")), "unexpected vendor name")
    meta = r["meta"]
    identity(meta, VENDOR, "DXE_DRIVER")
    check(field(section(meta, "Defines"), "BASE_NAME") == "ResetRuntimeDxe", "vendor")
    check(section(meta, "Binaries.AARCH64") == [
        "DXE_DEPEX|ResetRuntimeDxe.depex|*", "PE32|ResetRuntimeDxe.efi|*"], "metadata")
    check(section(meta, "Depex") == ["TRUE"], "depex declaration")

    once(section(r["and"], "Components.common"),
         "MdeModulePkg/Universal/ResetSystemRuntimeDxe/ResetSystemRuntimeDxe.inf")
    for name in ("HwResetSystemLib", "ResetSystemLib"):
        once(section(r["and"], "LibraryClasses.common"),
             name + "|ArmPkg/Library/ArmPsciResetSystemLib/ArmPsciResetSystemLib.inf")
    runtime = r["runtime"]
    identity(runtime, COMMON, "DXE_RUNTIME_DRIVER")
    check(field(section(runtime, "Defines"), "ENTRY_POINT") == "InitializeResetSystem", "entry")
    once(section(runtime, "LibraryClasses"), "HwResetSystemLib")
    once(section(runtime, "Sources"), "ResetSystem.c")
    boot.sequence(strip_comments(raw["rtc"]), "InitializeResetSystem (",
                  "gRT->ResetSystem = RuntimeServiceResetSystem;", "RuntimeServiceResetSystem (")
    dispatch(raw["rtc"])
    check(field(section(r["arm"], "Defines"), "LIBRARY_CLASS") == "ResetSystemLib", "class")
    once(section(r["arm"], "Sources"), "ArmPsciResetSystemLib.c")
    boot.sequence(strip_comments(raw["armc"]), "ResetCold (", "ARM_SMC_ID_PSCI_SYSTEM_RESET;",
                  "ResetWarm (", "ARM_SMC_ID_PSCI_SYSTEM_RESET2_AARCH64;", "ResetShutdown (",
                  "ARM_SMC_ID_PSCI_SYSTEM_OFF;")
    return dict(scope="pinned text only", assumed_target="xiaomi-venus", scanned=fragments,
                vendor_inf=VENDOR, common_component=COMMON, runtime_owner="UNKNOWN")


def replay(raw):
    result = trace(raw)
    changes = [
        ("DXEd", "ResetRuntimeDxe.inf", "other.inf"),
        ("DXE", "ResetRuntimeDxe.inf", "other.inf"),
        ("APRIORI", "ResetRuntimeDxe.inf", "other.inf"),
        ("meta", VENDOR, COMMON),
        ("meta", "DXE_DRIVER", "DXE_RUNTIME_DRIVER"),
        ("meta", "Binaries.AARCH64", "Binaries.X64"),
        ("and", "HwResetSystemLib|", "other|"),
        ("rtc", "gRT->ResetSystem =", "// gRT->ResetSystem ="),
        ("armc", "ARM_SMC_ID_PSCI_SYSTEM_OFF;", "UNKNOWN;"),
    ]
    for key in result["scanned"]:
        changes.append((key, None, "\nINF ResetSystemRuntimeDxe.inf\n"))
    for key, old, new in changes:
        text = raw[key]
        check(old is None or text.count(old) == 1, "fault site " + key)
        changed = text + new if old is None else text.replace(old, new)
        try:
            trace({**raw, key: changed})
        except ValueError:
            continue
        raise AssertionError("accepted fault " + key)
    return dict(result, rejected_faults=len(changes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot_sources", type=Path)
    parser.add_argument("reset_sources", type=Path)
    args = parser.parse_args()
    docs = Path(__file__).resolve().parents[2] / "docs/research"
    data = inputs(args.boot_sources, docs / "boot-sources.tsv", boot.MANIFEST)
    data.update(inputs(args.reset_sources, docs / "reset-sources.tsv", SEAL))
    print(json.dumps(replay(data), sort_keys=True))
