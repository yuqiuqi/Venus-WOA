# A04 | Venus storage audit

**Static evidence only.** The controller and PHY agree across the selected DT samples. Windows enumeration remains blocked. The raw ACPI status condition is unsatisfied, the installed value is unknown, and one IORT output has no direct counterpart in the controller's DT tuple. All 68 physical rows remain NOT_TESTED.

## Reproduce in an isolated cloud workspace

Use Python 3.12, trusted ACPICA iASL 20250404 and fdtoverlay/libfdt 1.7.2 on PATH. The latter two packages came from Debian trixie (amd64, acpica-tools 20250404-1, device-tree-compiler and libfdt1 1.7.2-2+b1). Use an ordinary private directory of authorized regular files, separate from the checkout. Never use device paths. The tool uses temporary copies and static disassembly. It does no networking, AML execution or in-place edits.

From the repository root run

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B tools/ufs.py /path/to/private-samples
~~~

The first command uses synthetic inputs only. The second requires all five [pinned inputs](../../tools/ufs.py) and writes JSON to stdout on success. Allow several minutes for overlay processing. A missing input, tool, changed digest or unexpected structure blocks this run. A zero exit verifies the selected comparisons only. The parser accepts this packed FDT v17 profile and these iASL text patterns. It is deliberately unsuitable for arbitrary AML, boot selection or general firmware validation.

| Relative input | Identity |
|---|---|
| stock-selective/dtb.img and stock-selective/dtbo.img | Xiaomi OS2.0.6.0.UKBCNXM samples from the [M0 inventory](../M0-offline-evidence.md), including the full padded DTBO image |
| venus-android.dtb | [Aloha Android reference](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/DeviceTreeBlob/Android/android-venus.dtb), Git blob df1ef22671cf51bc8c1de1cab94a5988a569120f |
| venus-dsdt.aml | [Aloha Venus DSDT](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/ACPI/DSDT.aml), Git blob e7c630f0f708d5905a49ab98d46fd7ce0f438fc0, shared with Haydn |
| IORT.aml | [Companion IORT](https://github.com/WOA-Project/acpi_oem_qcom_common/blob/2e6dfa48ab8a9ead363f46a8988611193403eeaa/8350/builtin/IORT.aml), Git blob 15a5fdfc9acbcd3bab8ad2f06ba3c8b890eaae98 |

Only identifiers, original code, synthetic tests and analysis are included. See [rights policy](../../THIRD_PARTY.md). Do not publish inputs, generated overlay trees, disassemblies or vendor payloads.

## Measurements

1. Ten contiguous [FDTs](https://devicetree-specification.readthedocs.io/en/latest/chapter5-flattened-format.html) consume the base file exactly. Nine substantive trees have disabled controller and PHY nodes. The tenth contains only the root. Venus entry 27 (zero-based) has 1,663 nodes. Fragments 74 and 75 target the PHY and controller respectively and request enabled status.
2. Applying that entry to each of the first three Lahaina bases with fdtoverlay gives 4,029, 4,029 and 3,980 nodes respectively. The Aloha Android tree has 4,033. In all four trees the two selected nodes agree on all 54 immediate properties, excluding children. An independent fdtget comparison checked all 216 property values against the Python reader. The overlay root metadata agrees with Aloha on model and board ID. The offline merged roots retain SoC model names. No firmware selection is implied.
3. For each merged sample the resolved paths and argument tuples match Aloha. PHY has two clocks, one controller-provided reset and two supplies. Controller has nine clocks, a reset, a reset GPIO, one PHY, one IOMMU, four interconnect endpoints and five supply properties. Two supply references share a provider. The PHY depends on a controller reset while the controller references the PHY. Treat these as distinct interfaces when reviewing startup ordering. No sequencing or electrical behavior is established.
4. Static iASL disassembly places UFS0 under \_SB with HID QCOM24A5, UID zero, a subsystem alias to PSUB (MTP08350), coherent attribute set and one dependency on PEP0 (QCOM1A17, compatible PNP0D80). The status method returns 15 only when STOR equals one and otherwise returns zero. Its raw initializer is 0xABCABCAB. The same predicate selects CPCC versus FPCC in PEP0.BPMD. Both packages reference UFS0. Twenty External declarations remain in the disassembly. The installed namespace and any platform fixups are unknown.
5. The fixed ACPI memory window contains all three controller ranges and the PHY range under the sampled bus translation. It is broader than their union. The level-high exclusive ACPI interrupt number agrees with the DT GICv3 SPI after [adding 32](https://github.com/torvalds/linux/blob/v6.12/drivers/irqchip/irq-gic-v3.c). Containment and numbering leave ownership, routing and conflict checks open.
6. All mapping targets land on node starts among 23 IORT nodes. Both UFS0 mappings point to the same type-3 SMMU whose base and span match the DT provider's first range. Output 0xE0 agrees numerically with the DT stream argument. Output 0x4A0 is unexplained. Never assume either mapping is safe to substitute. Raw IORT byte sum modulo 256 is 45, also flagged by iASL. See [installation caveat](acpi-board-resources.md). No checksum was changed.

## Remaining gates

- Trace STOR initialization and the installed ACPI set through authorized firmware source. The [target DXE manifest](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/DXE.inc) includes UFSDxe. A manifest entry cannot establish Windows boot storage support.
- Explain both DMA requesters, memory ownership, reset order, clock and supply lifecycle and PEP package semantics before any binding work. The [reference PEP INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/PowerManagement/qcpep.wp8350.inf) contains QCOM1A17. This is a text match only.
- Verify signed ARM64 INF model sections and boot dependencies for one authorized Windows build at a time. [StorUFS documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/storage/storufs-feature-support) describes the inbox miniport. [Android common](https://android.googlesource.com/kernel/common/+/ee00e6f120fbd029f1bf973f9aee6b43c3522a68/drivers/ufs/host/ufs-qcom.c) associates QCOM24A5 and qcom,ufshc. Neither proves a Windows match. No Windows build, including 24H2, was tested.
- No WDK build, virtual device model, signed driver, physical I/O, power-loss or recovery test is available here. Physical work remains prohibited. Keep A04 and related power and boot rows unchanged.
