"""Pinned Venus boot evidence. Read-only, no firmware or AML execution."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import tempfile
import uuid

from . import ufs
from .ufs import check

MANIFEST = "848103e27b6db27d2d261f636cf629438c712191304b75a4452c8c7db8bca192"
MERGED = (
    "8d486da15d6b60aca06303334e30042b5077a95560a944d735ebfa598ecbd4f1",
    "bd8bf56f6fe313abd37ba42acf8be46880dc28b6918285c2b1a0618957be520e",
    "afbecc33fdad4a0f54790f1ffcd9125567bd498334871c7c14a908201426938c",
)


def read(root, name):
    """Use a trusted local directory and a single regular child on Linux."""
    check(Path(name).name == name and name not in ("", ".", ".."), "invalid name")
    path = root / name
    info = path.lstat()
    limit = 1 << 24
    check(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "invalid file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        current = os.fstat(f.fileno())
        check(stat.S_ISREG(current.st_mode) and os.path.samestat(info, current), "file changed")
        data = f.read(limit + 1)
        check(len(data) == info.st_size, "size changed")
        return data


def source(data, blob):
    identity = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    check(identity == blob, "Git blob mismatch " + blob)
    return data.decode("utf-8-sig")


def sequence(text, *terms):
    pos = 0
    for term in terms:
        pos = text.index(term, pos) + len(term)


def guid(text):
    values, = re.findall(r"PcdAcpiTableStorageFile\|\{([^}]*)\}", text)
    return str(uuid.UUID(bytes_le=bytes(int(v.strip(), 0) for v in values.split(","))))


def trace(root):
    folder = Path(__file__).resolve().parents[1] / "docs" / "research"
    raw = ufs.verify(read(folder, "boot-sources.tsv"), MANIFEST)
    entries = csv.DictReader(io.StringIO(raw.decode()), delimiter="\t")
    s = {r["key"]: source(read(root, r["key"]), r["blob"]) for r in entries}
    file_id = guid(s["dec"])
    sequence(s["inc"], file_id.upper(), "/IORT.aml", "/ACPI/DSDT.aml")
    sequence(s["fdf"], "AcpiTableDxe.inf", "AcpiPlatformDxe.inf", "/ACPI.inc", "BdsDxe.inf")
    sequence(s["dsc"], "QcomPkg.dsc.inc", "Andromeda.dsc.inc", "Frontpage.dsc.inc")
    sequence(s["and"], "PcdInstallAcpiSdtProtocol|TRUE", "PlatformBootManagerLib|MsCorePkg")
    sequence(s["front"], "DeviceBootManagerLib|AndromedaPkg", "MsPlatformDevicesLib|AndromedaPkg")
    sequence(s["qc"], "AslUpdateLib|AndromedaPkg", "AcpiPlatformUpdateLib|QcomPkg")
    sequence(s["platform"], "FwVol->ReadSection", "PcdAcpiTableStorageFile",
             "AcpiPlatformChecksum", "AcpiTable->InstallAcpiTable")
    sequence(s["tables"], "InstallAcpiTable (", "AddTableToList (", "TRUE", "PublishTables (")
    sequence(s["bds"], "PlatformBootManagerAfterConsole ();")
    sequence(s["pbInf"], "BdsPlatform.c", "DeviceBootManagerLib")
    sequence(s["pb"], "PlatformBootManagerAfterConsole (", "DeviceBootManagerAfterConsole ();")
    sequence(s["boot"], "DeviceBootManagerAfterConsole (", "return GetPlatformConnectList ();")
    sequence(s["devices"], "GetPlatformConnectList(VOID)", "PlatformUpdateAcpiTables();")
    sequence(s["devinf"], "MsPlatformDevicesLib.c", "AcpiPlatformUpdateLib")
    sequence(s["lib"], "PlatformUpdateAcpiTables(VOID)", "STOR  = 0x1;",
             "gEfiChipInfoProtocolGuid", "return;", "gEfiSMEMProtocolGuid", "return;",
             "gEfiPlatformInfoProtocolGuid", "return;", "&SOID, 4);",
             "SIGNATURE_32('S', 'T', 'O', 'R'), &STOR, 4);")
    sequence(s["aslLib"], "UpdateNameAslCode (", "LocateAcpiTableBySignature (",
             "DIFFERENTIATED_SYSTEM_DESCRIPTION_TABLE_SIGNATURE", "AML_NAME_OP",
             "CopyMem", "->UninstallAcpiTable", "->InstallAcpiTable", "return Status;",
             "LocateAcpiTableBySignature (", "->GetAcpiTable", "AllocateCopyPool")
    return {"checked_blobs": len(s), "storage_guid": file_id, "requested_STOR": 1}


def initial(data):
    check(data.count(b"\x08STOR") == 1, "ambiguous STOR")
    offset = data.index(b"\x08STOR") + 5
    check(offset + 5 <= len(data) and data[offset] == 12, "expected DWORD")
    return struct.unpack_from("<I", data, offset + 1)[0]


def routes(rows):
    check(len(rows) == 2 and all((n, ref, flags) == (0, 48, 0)
                                 for _, n, _, ref, flags in rows), "mapping profile")
    result = {src: dst for src, _, dst, _, _ in rows}
    check(len(result) == len(set(result.values())) == 2, "duplicate route")
    return result


def package(text, name):
    marker = f"Name ({name}, Package (0x01)"
    check(text.count(marker) == 1, "ambiguous package")
    start = text.index("{", text.index(marker) + len(marker))
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return text[start:i+1]
    raise ValueError("unclosed package")


def power(text):
    ufs.asl(text)
    clean = " ".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S).split())
    sdc = clean.split("Device (SDC2)", 1)[-1].split("Device (ABD)", 1)[0]
    sequence(sdc, r"\_SB.PEP0", r"\_SB.GIO0", "QCOM2466", "0x08804000",
             "0x00001000", "0x000000EF", "Method (_STA, 0, NotSerialized) { Return (Zero) }")
    counts = {}
    for name in ("CPCC", "FPCC"):
        block = package(clean, name)
        check(block.count(r"\\_SB.UFS0") == 1, "PEP device path")
        counts[name] = Counter(re.findall(r'"([A-Z_]+)"', block))
    check(counts["CPCC"]["PSTATE_ADJUST"] == 12 and counts["FPCC"]["PSTATE_ADJUST"] == 0,
          "unexpected PEP markers")
    return counts


def mappings(data):
    count, ufs_rows = ufs.iort(data)
    check(count == 23, "node count")
    result = {"UFS0": routes(ufs_rows)}
    pos = 48
    for _ in range(count):
        kind, size, _, _, n, offset = struct.unpack_from("<BHBIII", data, pos)
        if kind == 1 and data[pos+29:pos+39] == b"\\_SB.SDC2\0":
            check("SDC2" not in result and n == 2 and offset >= 39, "ambiguous SDC2")
            result["SDC2"] = routes([struct.unpack_from("<5I", data, pos + offset + 20*i)
                                     for i in range(n)])
        pos += size
    check(result == {"UFS0": {0x81030000: 0x4a0, 0x81030001: 0xe0},
                     "SDC2": {0x86030000: 0x4e0, 0x86030001: 0xc0}}, "IORT mismatch")
    return result


def inventory(data, outputs):
    nodes, = ufs.forest(data)
    refs = ufs.index(nodes)
    matches = {sid: [] for sid in outputs}
    total = 0
    for path, props in nodes.items():
        if path.startswith("/__") or "iommus" not in props:
            continue
        for provider, args in ufs.resolve(nodes, refs, "iommus", props["iommus"]):
            total += 1
            if provider != "/soc/apps-smmu@15000000" or not args or args[0] not in outputs:
                continue
            check(args == (args[0], 0), "unexpected mask")
            matches[args[0]].append((path, ufs.string(props["status"])))
    check(total == 96 and matches == {
        0xe0: [("/soc/ufshc@1d84000", "ok")],
        0x4a0: [("/soc/sdhci@8804000", "disabled")], 0xc0: [], 0x4e0: []},
        "unexpected direct DT references")
    sd = nodes["/soc/sdhci@8804000"]
    check(ufs.cells(sd["reg"])[:2] == (0x8804000, 4096)
          and ufs.cells(sd["interrupts"])[:3] == (0, 239 - 32, 4), "SD resource comparison")
    return {"tuples": total, "same_provider_first_cell": matches}


def audit(samples, sources):
    report = trace(sources)
    dsdt, iort, android = [ufs.verify(read(samples, name), ufs.PINS[name])
                           for name in ("venus-dsdt.aml", "IORT.aml", "venus-android.dtb")]
    report["raw_STOR"] = initial(dsdt)
    report["iort"] = mappings(iort)
    outputs = {v for m in report["iort"].values() for v in m.values()}
    report["android"] = inventory(android, outputs)
    stock = samples / "stock-selective"
    check(stat.S_ISDIR(stock.lstat().st_mode), "stock directory")
    bases, table = [ufs.verify(read(stock, n), ufs.PINS["stock-selective/" + n])
                    for n in ("dtb.img", "dtbo.img")]
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        (folder / "input.aml").write_bytes(dsdt)
        subprocess.run(["iasl", "-d", "input.aml"], cwd=work, timeout=30,
                       check=True, stdout=subprocess.DEVNULL)
        report["pep_literals"] = power(read(folder, "input.dsl").decode())
        (folder / "entry.dtbo").write_bytes(ufs.overlay(table))
        for i, base in enumerate(list(ufs.split(bases))[:3]):
            (folder / "base.dtb").write_bytes(base)
            name = f"merged{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=work, timeout=300, check=True)
            merged = ufs.verify(read(folder, name), MERGED[i])
            check(inventory(merged, outputs) == report["android"], "variant mismatch")
        report["merged_sha256"] = MERGED
    return dict(report, installed_STOR="UNKNOWN", dma_ownership="UNKNOWN",
                windows="UNVERIFIED", physical="NOT_TESTED", tier="static")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("samples", type=Path)
    cli.add_argument("sources", type=Path)
    args = cli.parse_args()
    try:
        print(json.dumps(audit(args.samples, args.sources), sort_keys=True, indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
