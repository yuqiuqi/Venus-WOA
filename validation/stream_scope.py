"""Pinned Venus stream ranges and PCI requester declarations. No DMA access."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tools import boot, ufs
from tools.ufs import cells, check, verify

APPS = "/soc/apps-smmu@15000000"
GFX = "/soc/kgsl-smmu@3da0000"
UFS = "/soc/ufshc@1d84000"
SD = "/soc/sdhci@8804000"
PORTS = ("/soc/qcom,pcie@1c00000", "/soc/qcom,pcie@1c08000")
IDS = (0xe0, 0xc0, 0x4a0, 0x4e0)


def locate(rows, sid):
    found = []
    for start, count, name in rows:
        check(0 <= start < start + count <= 2**32, "range bounds")
        if start <= sid < start + count:
            found.append(name)
    check(len(found) == 1, "missing or ambiguous TBU")
    return found[0]


def pci(words, provider):
    # Only unmasked singleton RID declarations in this stock profile.
    check(words and len(words) % 4 == 0, "PCI shape")
    routes = {}
    for offset in range(0, len(words), 4):
        rid, handle, sid, length = words[offset:offset+4]
        check(0 <= rid <= 65535 and rid not in routes and handle == provider
              and 0 <= sid < 2**32 and length == 1, "PCI tuple")
        routes[rid] = sid
    return routes


def profile(tree, merged):
    refs = ufs.index(tree)
    handle, = cells(tree[APPS]["phandle"])
    check(refs[handle] == APPS and tree[APPS]["qcom,skip-init"] == b""
          and cells(tree[APPS]["#iommu-cells"]) == (2,), "apps SMMU")
    groups = {APPS: [], GFX: []}
    for path, props in tree.items():
        if "qcom,stream-id-range" in props:
            parent, name = path.rsplit("/", 1)
            check(parent in groups and props["compatible"] == b"qcom,qsmmuv500-tbu\0", "TBU")
            start, count = cells(props["qcom,stream-id-range"])
            groups[parent].append((start, count, name))
    for parent, total in ((APPS, 10), (GFX, 2)):
        check(sorted((a, n) for a, n, _ in groups[parent]) ==
              [(i*1024, 1024) for i in range(total)], "TBU partition")
    owners = [locate(groups[APPS], sid) for sid in IDS]
    check(owners == ["anoc_1_tbu@15185000"]*2 + ["anoc_2_tbu@15189000"]*2, "apps ranges")
    check([locate(groups[GFX], sid) for sid in IDS] ==
          ["gfx_0_tbu@3dc5000"]*2 + ["gfx_1_tbu@3dc9000"]*2, "graphics ranges")
    for client, sid, enabled in ((UFS, 0xe0, merged), (SD, 0x4a0, False)):
        check(cells(tree[client]["iommus"]) == (handle, sid, 0) and
              tree[client]["status"] == (b"ok\0" if enabled else b"disabled\0"), "client")
    check({p for p in tree if "iommu-map" in tree[p]} == set(PORTS), "PCI inventory")
    outputs = []
    for i, port in enumerate(PORTS):
        props = tree[port]
        status = b"disabled\0" if i and merged else None
        check("iommu-map-mask" not in props and
              props.get("status") == status, "PCI profile")
        routes = pci(cells(props["iommu-map"]), handle)
        first = 0x1c00 + i*0x80
        check(routes == {0: first, 256: first+1}, "PCI routes")
        for rid in (0, 256):
            sid = routes[rid]
            check(locate(groups[APPS], sid) == "anoc_1_pcie_tbu@151a1000", "PCI TBU")
            outputs.append(sid)
    check(set(outputs).isdisjoint(IDS), "PCI intersection")
    return dict(storage_ranges=dict(zip(map(hex, IDS), owners)), pci_outputs=list(map(hex, outputs)))


def reject_drift(tree):
    port = PORTS[0]
    tbu = APPS + "/anoc_1_tbu@15185000"
    for path, key, replacement, expected in [
        (port, "iommu-map-mask", bytes(4), "PCI profile"),
        (port, "iommu-map", tree[PORTS[1]]["iommu-map"], "PCI routes"),
        (APPS, "qcom,skip-init", bytes(1), "apps SMMU"),
        (UFS, "iommus", tree[SD]["iommus"], "client"),
        (tbu, "qcom,stream-id-range", tree[APPS + "/anoc_2_tbu@15189000"]["qcom,stream-id-range"],
         "TBU partition"),
    ]:
        try:
            profile({**tree, path: {**tree[path], key: replacement}}, True)
        except ValueError as exc:
            check(str(exc) == expected, "unexpected rejection")
        else:
            raise ValueError("accepted route drift")


def replay(root):
    def image(name):
        return verify(boot.read(root, name), ufs.PINS["stock-selective/" + name])

    bases = list(ufs.split(image("dtb.img")))
    patch = ufs.overlay(image("dtbo.img"))
    check(len(bases) == 10 and len(boot.MERGED) == 3, "inventory")
    results = []
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"entry.dtbo").write_bytes(patch)
        for i, digest in enumerate(boot.MERGED):
            before = profile(ufs.parse(bases[i]), False)
            (work/"base.dtb").write_bytes(bases[i])
            name = f"m{i}.dtb"
            subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                           cwd=work, check=True, timeout=300)
            tree, = ufs.forest(verify(boot.read(work, name), digest))
            check(before == profile(tree, True), "route drift")
            reject_drift(tree)
            results.append(dict(base=i, merged=digest, **before))
    return dict(pairs=results, requester_ownership="UNKNOWN")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    print(json.dumps(replay(parser.parse_args().directory), sort_keys=True))
