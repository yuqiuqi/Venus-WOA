"""Pinned Android CNSS/MHI vector comparison. No device or firmware operations."""
import argparse
import json
from pathlib import Path
import re

from . import boot, cpu, interfaces, pci_intx, ufs
from .ufs import cells, check, verify

WLAN = "/soc/qcom,cnss-qca6490@b0000000"
EVENT = WLAN + "/mhi_events/mhi_event@"
BRIDGE = "/soc/qcom,pcie@1c00000"


def partition(users):
    check([u[0] for u in users] == ["MHI", "CE", "WAKE", "DP"], "MSI users")
    cursor = 0
    for _, count, base in users:
        check(count > 0 and base == cursor, "MSI partition")
        cursor += count
    check(cursor == 32, "MSI total")
    return users[0][1]


def sources(root):
    pci = boot.source(boot.read(root, "pci.c"), "63904cbe0495e2a6ca5575a27c03fb92fb24d430")
    init = boot.source(boot.read(root, "mhi_init.c"), "73d5301d0488e2e208ed9957fa63e15925308f7a")
    header = boot.source(boot.read(root, "mhi_internal.h"), "8cebcec5a47856fc09a8d083fb42dbb8d09d6516")
    pm = boot.source(boot.read(root, "mhi_pm.c"), "75bf575b7d7a0228515711252e90440a2b2b842d")
    boot.sequence(pm, "mhi_async_power_up(", "msi_allocated < mhi_cntrl->total_ev_rings",
                  "return -EINVAL;", "mhi_init_irq_setup(", "mhi_sync_power_up(", "mhi_async_power_up(")
    boot.sequence(pci, "mhi_sync_power_up(pci_priv->mhi_ctrl)", ".total_vectors = 32", ".total_users = 4", "pci_alloc_irq_vectors(",
                  "PCI_IRQ_MSI", "num_vectors != msi_config->total_vectors",
                  "MHI_MSI_NAME, &num_vectors", "msi_allocated = num_vectors",
                  "mhi_ctrl->of_node", "cnss_pci_get_mhi_msi(pci_priv)",
                  "of_register_mhi_controller(mhi_ctrl)", "case QCA6490_DEVICE_ID:",
                  "cnss_pci_enable_msi(pci_priv)", "cnss_pci_register_mhi(pci_priv)")
    boot.sequence(init, "mhi_cntrl->irq[0]", "if (!mhi_event->request_irq)",
                  "request_irq(mhi_cntrl->irq[mhi_event->msi]", "er_ctxt->msivec",
                  "total_ev_rings = num", "er_index = i++", '"mhi,msi"', '"mhi,priority"',
                  '"mhi,data-type"', "MHI_ER_DATA_ELEMENT_TYPE", "IS_MHI_ER_PRIORITY_SPECIAL",
                  "mhi_event->request_irq = true", "msi_required = mhi_cntrl->total_ev_rings + 1")
    boot.sequence(header, "MHI_ER_PRIORITY_HIGH", "MHI_ER_PRIORITY_MEDIUM",
                  "MHI_ER_PRIORITY_SPECIAL", "priority >= MHI_ER_PRIORITY_SPECIAL")
    users = re.findall(r'\.name = "(\w+)", \.num_vectors = (\d+), \.base_vector = (\d+)', pci)
    return partition([(name, int(count), int(base)) for name, count, base in users])


def events(tree):
    # The pinned parser assigns indices in traversal order. Never sort by unit name.
    paths = [k for k in tree if k.startswith(WLAN + "/mhi_events/")]
    check(paths == [EVENT + str(i) for i in range(3)], "event order")
    rows = []
    for path in paths:
        props = tree[path]
        check("status" not in props and "mhi,offload" not in props, "event availability")
        vector, = cells(props.get("mhi,msi", b""))
        priority, = cells(props.get("mhi,priority", b""))
        kind, = cells(props.get("mhi,data-type", bytes(4)))
        check(kind <= 3, "event type")
        rows.append((vector, priority, kind))
    return rows


def count_rejected(allocated, rings):
    check(0 <= allocated <= 32 and 0 <= rings <= 32, "comparison bounds")
    return allocated < rings


def plan(rows, allocated):
    # Strict comparison policy. Distinct dedicated indices are required here
    # even though a generic Linux interrupt handler can support sharing.
    check(len(rows) == 3 and allocated == 3, "MHI profile")
    requests = [0]
    special = []
    for i, (vector, priority, _) in enumerate(rows):
        check(0 <= vector < allocated, "event vector")
        if priority >= 2:
            special.append(i)
        else:
            check(vector not in requests, "dedicated vector overlap")
            requests.append(vector)
    count = len(rows) + 1
    return dict(generic_count=count, allocated=allocated, requests=requests, special=special,
                count_agreement=count == allocated, count_rejected=count_rejected(allocated, len(rows)))


def inspect(tree, allocated):
    refs = ufs.index(tree)
    pci_intx.bridge(tree, refs, 0)
    handle, = cells(tree[BRIDGE]["msi-parent"])
    path = refs[handle]
    parent = tree[path]
    gic, = cells(parent["interrupt-parent"])
    check(path == "/soc/qcom,pcie0_msi@17a10040" and
          parent["compatible"] == b"qcom,pci-msi\0" and parent["msi-controller"] == b"" and
          refs[gic] == pci_intx.GIC and "status" not in parent, "MSI parent")
    irqs = cells(parent["interrupts"])
    check(len(irqs) == 96 and [cpu.irq(irqs[i:i+3], 0) for i in range(0, 96, 3)] ==
          [(n, 1) for n in range(800, 832)], "MSI pool")
    wlan = tree[WLAN]
    check(wlan["compatible"] == b"qcom,cnss-qca6490\0" and
          cells(wlan["qcom,wlan-rc-num"]) == (0,), "CNSS root")
    rows = events(tree)
    check(rows == [(1, 0, 1), (2, 1, 0), (0, 2, 3)], "event profile")
    channels = []
    for key, props in tree.items():
        if key.startswith(WLAN + "/mhi_channels/mhi_chan@"):
            check("status" not in props, "channel status")
            channel, = cells(props["reg"])
            event, = cells(props["mhi,event-ring"])
            channels.append((channel, event))
    limit, = cells(wlan["mhi,max-channels"])
    mapping = interfaces.channels(channels, limit, range(len(rows)))
    check(limit == 30 and mapping == dict.fromkeys([0, 1, 4, 5, 20, 21], 1), "channel profile")
    return dict(plan(rows, allocated), events=rows, channels=mapping, pool_size=len(irqs)//3)


def audit(samples, merged, source):
    allocated = sources(source)
    reports = []
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        data = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(verify(data, digest))
        reports.append(inspect(tree, allocated))
    check(len(reports) == 4 and reports == [reports[0]]*4, "tree disagreement")
    return dict(trees=4, comparison=reports[0], windows="NOT_RUN", physical="NOT_TESTED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("samples", "merged", "source"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.samples, args.merged, args.source), sort_keys=True))
