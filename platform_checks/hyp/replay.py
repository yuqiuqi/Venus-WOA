"""Static E04 timer and reservation evidence. No firmware or hypervisor calls."""
import argparse
import json
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory

from .selectors import decode, select
from contracts.video.replay import reject
from tools import boot, cpu, ufs
from tools.ufs import check, cells
from tools.reverse_review import ROOT, PY, run, mutant

PINS = {
    "core.c": "b3886fce44a5db5b41d01242b5795a4b6640df6a",
    "core.mk": "14361e3627a1bfb514f6a3a8b7b756d36632859a",
    "Kconfig": "5697641d9bc4fc7316dfe098fb768cbedcd79f88",
    "gki.config": "b9e6b1d3ac3d336d102b53c9df70df44efd29e45",
    "qgki.config": "6062e1ccc49add40ecef0c4b6f4f942df5376792",
    "mi_timer.c": "41d692a768e7363048774b0f4c5ae7600e2197e2",
    "mi_timer.h": "c248890fa131e2fd2daeaff45f3f57082e7c74be",
    "timer.c": "90aeff44a2764c1534d8ad3ebd11ff8f2d8f87c0",
    "timer.h": "2eda895f19f54cf7c354d978fdd05bd2559b1c60",
    "sm8350.dtsi": "fc4ce9d4977e811c993291a3b5c8ed477b69c75e",
}
GIC = "/soc/interrupt-controller@17a00000"
PMU = "/soc/cpu-pmu"
TIMER = "/soc/timer"
CORE = "/soc/qcom,hyp-core-ctl"
BOARD = (29, 30, 27, 28)
UPSTREAM = (29, 30, 27, 26)


def board(tree):
    refs = ufs.index(tree)
    parent, = cells(tree["/"]["interrupt-parent"])
    check(refs.get(parent) == GIC and tree[GIC]["interrupt-controller"] == b""
          and cells(tree[GIC]["#interrupt-cells"]) == (3,), "GIC parent")
    for name, compat in [(GIC, "arm,gic-v3"), (TIMER, "arm,armv8-timer"),
                         (PMU, "arm,armv8-pmuv3"), (CORE, "qcom,hyp-core-ctl")]:
        check(ufs.string(tree[name]["compatible"]) == compat, name)
    for name in ("/soc", TIMER, GIC, PMU):
        check(not {"interrupt-parent", "interrupts-extended", "interrupt-names", "status"}
              & tree[name].keys(), "node override")
    check(tree[CORE].get("status") == b"ok\0", "control status")
    check(decode(cells(tree[TIMER]["interrupts"])) == BOARD, "timer order")
    check(cpu.irq(cells(tree[GIC]["interrupts"]), 1) == (25, 4)
          and cpu.irq(cells(tree[PMU]["interrupts"]), 1) == (23, 4), "auxiliary PPIs")


def sources(data):
    for prefix in ("mi_", ""):
        header = data[prefix+"timer.h"]
        enum = header.split("enum arch_timer_ppi_nr {", 1)[-1].split("};", 1)[0]
        names = ["PHYS_SECURE", "PHYS_NONSECURE", "VIRT", "HYP"]
        if not prefix:
            names.append("HYP_VIRT")
        check([k.strip() for k in enum.split(",")] ==
              ["ARCH_TIMER_" + k + "_PPI" for k in names + ["MAX_TIMER"]], "timer roles")
        source = data[prefix+"timer.c"]
        dispatch = source.partition("arch_timer_select_ppi(void)")[2].partition("\n}")[0]
        check(re.findall(r"return ARCH_TIMER_(\w+)_PPI;", dispatch) ==
              ["HYP", "VIRT", "PHYS_NONSECURE", "PHYS_SECURE"], "dispatch results")
        boot.sequence(dispatch, "if (is_kernel_in_hyp_mode())", "return ARCH_TIMER_HYP_PPI;",
                      "if (!is_hyp_mode_available() && arch_timer_ppi[ARCH_TIMER_VIRT_PPI])",
                      "return ARCH_TIMER_VIRT_PPI;", "if (IS_ENABLED(CONFIG_ARM64))",
                      "return ARCH_TIMER_PHYS_NONSECURE_PPI;")
        lookup = ("irq_of_parse_and_map(np, i)" if prefix else "of_irq_get(np, i)")
        boot.sequence(source, "arch_timer_of_init(struct device_node *np)",
                      "i < ARCH_TIMER_MAX_TIMER_PPI", lookup, "arch_timer_select_ppi();",
                      "if (!arch_timer_ppi[arch_timer_uses_ppi])")
    linux = data["sm8350.dtsi"]
    boot.sequence(linux, "interrupt-parent = <&intc>;", "intc: interrupt-controller@17a00000 {",
                  "GIC_PPI 9 IRQ_TYPE_LEVEL_HIGH", "timer {", '"arm,armv8-timer"')
    timer = linux.partition('"arm,armv8-timer"')[2].partition("};")[0]
    pins = re.findall(r"GIC_PPI (\d+) \(GIC_CPU_MASK_SIMPLE\(8\) \| IRQ_TYPE_LEVEL_LOW\)", timer)
    check(len(pins) == timer.count("GIC_PPI") == 4 and
          tuple(16+int(n) for n in pins) == UPSTREAM, "upstream timer")
    for model in ("a55", "a78", "x1"):
        node = linux.partition("pmu-"+model+" {")[2].partition("};")[0]
        check("GIC_PPI 7 IRQ_TYPE_LEVEL_LOW" in node, "PMU")
    boot.sequence(data["Kconfig"], "config QCOM_HYP_CORE_CTL", "depends on QCOM_GUESTVM && SCHED_WALT")
    check("obj-$(CONFIG_QCOM_HYP_CORE_CTL) += hyp_core_ctl.o" in data["core.mk"], "object")
    for key in ("SCHED_WALT", "QCOM_GUESTVM", "QCOM_HYP_CORE_CTL"):
        check("CONFIG_"+key+"=y" in data["qgki.config"].splitlines(), key)
    check("CONFIG_HH_RM_DRV=m" in data["gki.config"].splitlines(), "resource manager request")
    boot.sequence(data["core.c"], "vm_status == HH_RM_VM_STATUS_RUNNING",
                  "!is_vcpu_info_populated", "hyp_core_ctl_init_reserve_cpus(the_hcd)",
                  "hyp_core_ctl_probe(", "hh_rm_register_notifier(&hh_vcpu_nb)",
                  '.compatible = "qcom,hyp-core-ctl"')


def private(samples, merged, source, linux):
    data = {name: boot.source(boot.read(linux if name.endswith(".dtsi") else source, name), blob)
            for name, blob in PINS.items()}
    sources(data)
    for name, token in [
        ("timer.c", "of_irq_get(np, i)"), ("mi_timer.c", "is_kernel_in_hyp_mode"),
        ("timer.h", "ARCH_TIMER_HYP_VIRT_PPI"), ("mi_timer.h", "ARCH_TIMER_HYP_PPI"),
        ("core.c", "HH_RM_VM_STATUS_RUNNING"), ("core.mk", "hyp_core_ctl.o"),
        ("Kconfig", "QCOM_GUESTVM && SCHED_WALT"), ("gki.config", "CONFIG_HH_RM_DRV=m"),
        ("qgki.config", "CONFIG_QCOM_HYP_CORE_CTL=y"), ("sm8350.dtsi", "GIC_PPI 10 "),
        ("sm8350.dtsi", "GIC_PPI 9 "), ("sm8350.dtsi", "GIC_PPI 7 "),
    ]:
        reject(sources, {**data, name: data[name].replace(token, "invalid")})
    for i, digest in enumerate([ufs.PINS["venus-android.dtb"], *boot.MERGED]):
        raw = boot.read(merged, f"m{i-1}.dtb") if i else boot.read(samples, "venus-android.dtb")
        tree, = ufs.forest(ufs.verify(raw, digest))
        board(tree)
        timer = tree[TIMER]["interrupts"]
        for path, key, value in [
            (CORE, "status", b"disabled\0"), (GIC, "interrupts", tree[PMU]["interrupts"]),
            (PMU, "interrupts", tree[GIC]["interrupts"]), (TIMER, "interrupt-names", b"hyp-phys\0"),
            (TIMER, "interrupts", timer[:-8] + pack(">II", 10, 0xff08)),
            (TIMER, "interrupts", timer + timer[-12:]), ("/soc", "interrupt-parent", b""),
            ("/", "interrupt-parent", tree[PMU]["phandle"]),
        ]:
            reject(board, {**tree, path: {**tree[path], key: value}})
    print("Four pinned trees and ten source files matched. Runtime unknown.")


def public():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for folder in ("platform_checks/hyp", "tools", "contracts/video"):
            (root/folder).mkdir(parents=True)
            for path in (ROOT/folder).glob("*.py"):
                (root/folder/path.name).write_bytes(path.read_bytes())
        tests = PY + ["unittest", "platform_checks.hyp.check_hyp"]
        run(tests, root)
        for old, new in [
            ("not hyp or available", "True"), ("len(mapped) == 4", "len(mapped) >= 4"),
            ("16 <= v <= 31", "16 <= v <= 32"), ("mapped[3]", "mapped[2]"),
            ("not available and", "available and"), ("mapped[1]", "mapped[0]"),
            ("flags == 0xff08", "flags != 0"), ("len(words) == 12", "len(words) >= 12"),
        ]:
            with mutant(root/"platform_checks/hyp/selectors.py", old, new):
                out = run(tests, root, rc=1)
                check("AssertionError" in out and "errors=" not in out, "wrong failure")
        run(tests, root)
    print(json.dumps({name: [select(mapping, *mode) for mapping in (BOARD, UPSTREAM)]
                      for name, mode in [("hyp", (True, True)), ("available", (False, True)),
                                         ("unavailable", (False, False))]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4)
    args = parser.parse_args()
    if args.private:
        private(*args.private)
    public()
