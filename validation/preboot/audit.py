"""Inspect pinned text as data. Never invoke firmware or access a device."""
import argparse
import json
from pathlib import Path
import re

from tools import boot
from tools.ufs import check, verify

ROOT = Path(__file__).resolve().parents[2]
PIN = "38995d4330204004f10e0d449eb50e81d1bfc0052a394bc2bee7c2b12054a812"


def inventory():
    data = verify(boot.read(ROOT/"docs/research", "preboot-sources.tsv"), PIN)
    return {k: blob for k, _, _, blob, _ in
            (line.split("\t") for line in data.decode().splitlines()[1:])}


def envelope(base, size, start, span):
    check(all(type(x) is int and 0 <= x < 2**64 for x in (base, size, start, span)),
          "range input")
    check(size and span and start <= base and base + size <= start + span <= 2**64,
          "FD outside reservation")
    return base - start, start + span - base - size


def exposure(policy, force, directory):
    """One candidate volume with successful registration and usable access.
    A missing directory means its open failed. No result permits a boot.
    """
    check(type(policy) is str and policy in ("disabled", "enabled", "error") and
          type(force) is bool and type(directory) is bool, "unknown observation")
    if policy == "disabled":
        return "policy exit"
    if directory:
        return "file operations possible"
    return "creation possible" if force else "no directory"


# One-based anchors in exact blobs only. These are manual trace landmarks,
# not a compiler, a control-flow proof or a policy observation.
ANCHORS = {
    "pkg": {31: "FLASH_DEFINITION", 87: "Andromeda.dsc.inc", 88: "Frontpage.dsc.inc"},
    "fdf": {128: "AdvLoggerPkg/AdvancedFileLogger/AdvancedFileLogger.inf"},
    "dsc": {70: "PcdEmuVariableNvModeEnable|TRUE", 319: "AdvancedLoggerAccessLib.inf",
            443: "AdvancedFileLogger.inf"},
    "inf": {16: "AdvancedFileLoggerEntry", 25: "AdvancedFileLogger.c",
            27: "FileAccess.c", 36: "AdvancedLoggerAccessLib", 64: "PcdAdvancedFileLoggerForceEnable",
            67: "[Depex]", 68: "TRUE"},
    "lib": {45: "[Depex]", 46: "gAdvancedLoggerProtocolGuid"},
    "autogen": {560: "self.DxsFile", 570: "self.LibraryAutoGenList",
                572: "M.Module.Depex", 574: "DepexList.append('AND')"},
    "logger": {194: "EnableLoggingOnThisDevice", 243: "ByRegisterNotify",
               261: "RegisterLogDevice", 372: "gEfiSimpleFileSystemProtocolGuid",
               386: "OnFileSystemNotification", 613: "GetPolicy", 614: "EFI_ERROR",
               617: "FileLoggerEnable == FALSE", 619: "EFI_SUCCESS",
               627: "ProcessFileSystemRegistration"},
    "defaults": {95: "PcdAdvancedFileLoggerForceEnable|TRUE|BOOLEAN"},
    "readme": {39: "UefiLogs", 47: "default to be enabled"},
    "access": {92: "OpenVolume", 108: "!FeaturePcdGet", 118: "EFI_FILE_MODE_CREATE",
               172: "FileSize != ExpectedSize", 174: "File->Delete",
               213: "File->Write", 323: "File->Write", 627: "VolumeFromFileSystemHandle",
               658: "ValidateLogFile", 664: "EFI_NOT_FOUND", 672: "EFI_FILE_MODE_CREATE",
               681: "InitializeLogIndexFile", 683: "InitializeLogFile"},
    "front": {80: "ThermalServicesLibNull.inf", 84: "PowerServicesLib.inf",
              88: "MsPlatformPowerCheckLibNull.inf"},
    "thermal": {13: "SystemThermalCheck", 19: "*Good = TRUE", 31: "EFI_UNSUPPORTED"},
    "nullinf": {21: "MsPlatformPowerCheckLibNull.c"},
    "null": {18: "PlatformPowerLevelCheck", 22: "return;"},
    "power": {20: "SystemPowerCheck", 35: "gEfiChargerExProtocol == NULL",
              36: "*Good = TRUE", 38: "IsPowerOk", 39: "EFI_ERROR",
              40: "*Good = TRUE", 42: "FlashInfo.bCanFlash", 55: "EFI_UNSUPPORTED"},
    "post": {44: "parseConfiguration", 58: "bootpack.json", 63: "parseConfiguration",
             103: "header_version == 2", 105: "dtb_path", 134: "header_version < 2",
             135: "dtb_path"},
}


def trace(src):
    for key, markers in ANCHORS.items():
        lines = src[key].splitlines()
        for n, token in markers.items():
            check(n <= len(lines) and token in lines[n-1], f"{key}:{n}")
    cfg = json.loads(src["cfg"])
    check(cfg["package"] == "SurfaceDuo2Pkg" and cfg["platform"] == "Sm8350" and
          cfg["default_aboot_args"]["header_version"] == 3, "SM8350 defaults")
    fd = tuple(int(cfg["bootshim"][k], 16) for k in ("UEFI_BASE", "UEFI_SIZE"))
    found = re.findall(r"^(?:BaseAddress|Size)\s*=\s*(0x\w+)\|", src["fdf"], re.M)
    check(tuple(int(x, 16) for x in found) == fd, "FDF disagreement")
    region, = re.findall(r'\{"UEFI FD",\s*(0x\w+),\s*(0x\w+),', src["mem"])
    return envelope(*fd, *(int(x, 16) for x in region))


def audit(root):
    src = {name: boot.source(boot.read(root, name), blob) for name, blob in inventory().items()}
    margins = trace(src)
    for key, markers in ANCHORS.items():
        for n in markers:
            lines = src[key].splitlines()
            lines[n-1] = ""
            try:
                trace({**src, key: "\n".join(lines)})
            except ValueError as error:
                if str(error) == f"{key}:{n}":
                    continue
                raise
            raise AssertionError((key, n))
    check(trace(src) == margins, "restoration")
    return dict(fd_margins=margins, source_faults=sum(map(len, ANCHORS.values())),
                policy_error_default=exposure("error", True, False),
                existing_directory=exposure("enabled", False, True),
                installed_policy="UNKNOWN", physical_boot="BLOCKED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    print(json.dumps(audit(parser.parse_args().sources), sort_keys=True))
