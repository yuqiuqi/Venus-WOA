# A02 | Processor, interrupt and timer evidence

**Static result.** The pinned ACPI and DT samples agree on eight processor affinities, selected GIC resources and the PSCI conduit. The fourth architected timer interrupt differs. Its routing and the timer flags remain open. A successful run below reproduces that discrepancy and reports `timer_agreement: false`. All physical criteria remain NOT_TESTED.

## Reproduce

Use the trusted Linux tools and private input layout from the [UFS audit](ufs-storage.md). The samples directory needs the two stock images, venus-android.dtb and venus-dsdt.aml. The tables directory needs APIC.aml, PPTT.aml, FACP.aml and GTDT.aml from the [pinned 8350 reference](https://github.com/WOA-Project/acpi_oem_qcom_common/tree/2e6dfa48ab8a9ead363f46a8988611193403eeaa/8350/builtin). The source directory needs the original bytes for keys `qc`, `dsc`, `and` and `fdf` from the [boot inventory](boot-sources.tsv), named by key. Keep trusted regular files in stable private directories. Preserve the inventory's LF line endings.

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.cpu /path/to/samples /path/to/tables /path/to/source
~~~

The [verifier](../../tools/cpu.py) pins identities before parsing, uses iASL for static DSDT disassembly and runs fdtoverlay on temporary copies for each Lahaina base. It checks the three derived hashes against the boot audit. The verifier reads the sampled source and AML without executing either. The checks are specific to these table revisions and disassembly format. A changed input or unresolved check exits with an error. No firmware, vendor code or disassembly is included. See [provenance and checksum limitations](acpi-board-resources.md) and [rights policy](../../THIRD_PARTY.md).

## Topology and dependencies

- Eight enabled MADT GICC entries have matching interface and processor IDs 0 through 7. For UID i the MPIDR is i times 256. Each matches a direct DT CPU node's two-cell reg value. Each DSDT CPU declaration has ACPI0007, the corresponding UID, a literal 15 status return and an idle package header declaring four states. The verifier checks those patterns without evaluating state transitions. A separate [local C4 timing check](local-idle.md) compares the fourth entry with each CPU's DT reference.
- PPTT processor links resolve to one parent at offset 90. The eight child structures all reference the same pair of cache records at offsets 142 and 166. Both point to 118. The cache validity flags are zero in the inspected file. The DT instead distinguishes eight intermediate cache nodes converging on one last-level node. Do not derive cache sizes, sharing or scheduling policy from the PPTT references.
- The EPSS provider declares two frequency-domain argument cells and three register pairs. The first argument groups CPU IDs 0–3, 4–6 and 7. The second argument is four. Two idle targets group 0–3 and 4–7. GICC efficiency-class bytes also split 4+4. Missing evidence includes the meaning of the vendor arguments, actual operating points, idle latency, the Windows power framework contract and thermal behavior.
- FADT ARM flags equal one. All eight nodes select PSCI and the DT PSCI 1.0 declaration specifies SMC. This does not test secondary CPU entry, firmware calls, residency or resume.

## Interrupt comparisons

The [SM8350 configuration](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/QcomPkg.dsc.inc#L17-L32) declares eight cores and three clusters. Its distributor and redistributor bases agree with MADT and DT. The redistributor span agrees at 1 MiB. The PMU and virtual GIC interrupt numbers are 23 and 25 respectively in both views. The source DSC sets a GICv3 IRM erratum flag. Its practical effect remains unverified. The MSI frame and PCI routing need separate assessment.

Use the [architected timer ordering](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/timer/arm,arch_timer.yaml) and [GICv3 translation](https://github.com/torvalds/linux/blob/v6.12/drivers/irqchip/irq-gic-v3.c). The sampled three-cell PPI encoding adds 16 to the relative number. SPI adds 32. The table shows normalized numbers.

| Timer | GTDT | DT | Source comparison |
|---|---:|---:|---|
| Secure EL1 | 29 | 29 | Secure physical PCD agrees |
| Non-secure EL1 | 30 | 30 | Physical PCD agrees |
| Virtual | 27 | 27 | DSC default selects the virtual counter library |
| Non-secure EL2 / hypervisor | 26 | 28 | Unresolved |
| Memory frame zero, physical / virtual | 40 / 38 | 40 / 38 | Block and both frame base fields agree |

All four per-core DT tuples carry 0xff08. The low nibble is 8, while the four GTDT flag words are zero. These encodings use different conventions. Confirm polarity, firmware configuration and actual interrupt delivery independently. Both DT timer declarations give 19.2 MHz. No counter register was read. The source includes ArmGicDxe and TimerDxe, with no evidence here of a successful firmware build or dispatch.

## Remaining gates

The raw APIC, PPTT, FACP and GTDT byte sums modulo 256 are 158, 13, 178 and 152. ACPICA warned on all four. Installed tables, final configuration overrides, actual GIC routing, PSCI feature responses and a lawful Windows ARM64 runtime remain unavailable. Do not change an interrupt number or infer Windows support from these comparisons. Require an authorized board-specific model or later separately authorized evidence before advancing functional acceptance.
