# ACPI board-resource evidence — M2 static research

**Date:** 2026-12-24. **Target:** Xiaomi Mi 11 standard (venus, SM8350). **Tier:** static reference inspection; no AML execution, driver build/load, actual Windows enumeration, device connection, or flash. This report extends [power and thermal research](power-thermal-charging.md) without promoting any of the 68 physical acceptance rows.

## Decision

Treat the eight-core reference topology and the ACPI namespace candidates as useful research leads, not a validated Venus hardware description. The first actionable engineering gate is a complete, version-bound ACPI resource and dependency audit for Venus before ARM64 driver binding. Shared SoC identity, an identical DSDT, or a matching INF identifier is insufficient. In particular, a raw table checksum anomaly must be distinguished from the checksum of the table actually installed by firmware.

## Reproducible source identity

- [Aloha platform commit b0dbf0c](https://github.com/Project-Aloha/mu_aloha_platforms/tree/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e): the complete recursive Git tree was inspected. The `Platforms/SurfaceDuoACPI` gitlink is `3e11538eecd549f6b10664eb798895e07ab91a45`.
- [Third-party ACPI wrapper commit](https://github.com/Project-Aloha/acpi_oem_third_party_common/commit/3e11538eecd549f6b10664eb798895e07ab91a45): its actual change sets the QcomACPI gitlink to `2e6dfa48ab8a9ead363f46a8988611193403eeaa`. Its pinned [.gitmodules](https://github.com/Project-Aloha/acpi_oem_third_party_common/blob/3e11538eecd549f6b10664eb798895e07ab91a45/.gitmodules) points to WOA-Project/acpi_oem_qcom_common (blob 8574457b96f3b440b9a8122be77278d28cfdbea2).
- [Pinned Qualcomm ACPI reference](https://github.com/WOA-Project/acpi_oem_qcom_common/tree/2e6dfa48ab8a9ead363f46a8988611193403eeaa). Eleven referenced companion AML files were retrieved from this revision for read-only header analysis. Each Git blob hash was independently recomputed from its retrieved bytes. Root LICENSE, LICENSE.md and LICENSE.txt lookups did not locate a license; this is not proof of absence of all terms nor permission to redistribute. Only original analysis, identifiers, checksums and links are published.
- [Aloha ACPI manifest](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Include/ACPI.inc) (blob 23c3e4796f842679b87956febfd76d0ad7e7435a) declares 12 active RAW sections: ten SM8350 companions, one target DSDT and one common SSDT. This is an input manifest, not an OS-visible table list.

## Board comparison

The [Venus DSDT](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/ACPI/DSDT.aml) and Haydn DSDT have the same Git blob, e7c630f0f708d5905a49ab98d46fd7ce0f438fc0, length 96,824 bytes. The locally inspected Venus sample independently matches that hash. However, the [Venus DXE manifest](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/DXE.inc) (c5ca2366612be3f302ce60b4939935037f8a7614) and [Haydn DXE manifest](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-haydn/DXE.inc) (ddb721dc3419506b1a4d0afca47f1b8f9123d392) differ.

Normalize whitespace at the ends of each line and exclude comments. The active INF declaration counts are 51 Venus, 56 Haydn, 50 shared exact strings. Including active SECTION PE32/RAW/UI declarations gives 169 and 174 distinct lines, 168 shared. The six Haydn-only INF names are PciHostBridgeDxe, CPRDxe, DisplayDxe, RamPartitionDxe, EnvDxe and ProjectInfoDxe; Venus-only is SimpleFbDxe. These are manifest differences, not a recommendation to transfer modules. The common PmicGlinkDxe and TsensDxe strings use target-relative paths; identical path templates do not prove equal binaries or Windows hardware interfaces. The display, PCI, memory, and power dependencies need board-specific evidence before any driver is selected.

## Table-header inventory

For the ten SM8350 companions, paths are `8350/builtin/<name>.aml` at the pinned Qualcomm reference revision; SSDT is `common/builtin/SSDT.aml`. DSDT comes from the pinned Aloha target. All 12 files' actual lengths equal their declared lengths. For standard ACPI headers, the unsigned sum of all declared bytes modulo 256 is shown; FACS has a different structure and no standard ACPI header checksum. The sum is not a signature or proof of semantic validity.

| Table | Bytes | Revision | Byte sum mod 256 | Git blob SHA |
|---|---:|---:|---:|---|
| APIC | 764 | 5 | 158 | 1697c0a6b740bdb6054976947951375061816316 |
| CSRT | 51318 | 0 | 44 | 0e0401f418f4cef90559bbad50a766544d79294d |
| DBG2 | 1050 | 1 | 126 | af318f954a33d182cee18e26546f8bbea635e076 |
| FACP | 276 | 5 | 178 | 64489b3766371d52e3287d5adfb9a8786ba3640d |
| FACS | 64 | N/A | N/A | 1e0249676f7f4c380b77ec717f0725fb904ba3c7 |
| GTDT | 156 | 2 | 152 | 1e848b71c360cf3b7124ca26bc6261163bb57dc5 |
| IORT | 6300 | 0 | 45 | 15a5fdfc9acbcd3bab8ad2f06ba3c8b890eaae98 |
| MCFG | 76 | 1 | 183 | 7f25eedd05a72d5485e2c82525f77ae95cb6f4f4 |
| PPTT | 414 | 1 | 13 | e6f45760456e3c0e6fe200750f70a04050373544 |
| SPCR | 80 | 2 | 241 | 43670221b4dc9d3470fd3302c1bdf6df91932a9c |
| DSDT | 96824 | 2 | 0 | e7c630f0f708d5905a49ab98d46fd7ce0f438fc0 |
| SSDT | 61 | 2 | 0 | a6aa2d76695ef20c1073b393cb896c91962e7907 |

Nine of ten standard-header companion tables have nonzero raw byte sums; the common SSDT and target DSDT have zero sums. Do not call the published firmware broken solely from this observation. The [Aloha platform FDF](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/SurfaceDuo2.fdf) (476569dd5244e11464b21d220220a30950d298dc) includes AcpiTableDxe and AcpiPlatformDxe. The exact MU_BASECORE gitlink is `3ae80f514a7edfb6c3a2e6aa419e65f860be6112`. At that revision, [AcpiPlatform.c](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Acpi/AcpiPlatformDxe/AcpiPlatform.c) (8b58b9e653ae4bbd805944b09e79f9af6dc5ecea) calls the ACPI installation protocol; [AcpiTableProtocol.c](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Acpi/AcpiTableDxe/AcpiTableProtocol.c) (73425f038dde34cf694776723a2b1f2fb137749b) passes a checksum-enabled argument to its table-list routine and recalculates standard checksums in the relevant branches. This offers a source-based explanation for a possible difference between file and installed checksum. It is not evidence of a successful installed table set on Venus. No input table has been altered.

## Selected cross-table checks

Using structure lengths with bounds checks, not execution:
- MADT/APIC contains eight GICC-type records with eight distinct processor UIDs; all eight have the enabled flag set. PPTT has nine processor-type structures, eight with valid processor IDs, and the eight-ID set equals MADT's. This is static topology consistency, not proof that eight cores start or frequency scaling works.
- IORT contains 23 length-bounded nodes; traversal reaches the declared file end. Types 0/1/2/3/4 occur 1/12/7/2/1 times respectively. This does not establish valid cross-references, stream mappings, resource ownership or DMA behavior.
- MCFG has two allocation records. The target-specific PCI manifest difference makes actual host bridge mapping an open question.
- FACP declares hardware-reduced ACPI and low-power S0 idle capability. These bits are descriptive, not proof of functional sleep or safe resume.

Source conventions: [ACPI software programming model](https://uefi.org/specs/ACPI/6.5/05_ACPI_Software_Programming_Model.html), [Microsoft ACPI table requirements](https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/acpi-system-description-tables). No configuration addresses or power values are reported.

## Power-related identification refinement

An intentionally limited static scan locates literal AML Name objects with the selected string IDs. It searches candidate Device package boundaries using the AML package-length encoding and a simple four-character NameSeg; the smallest bounded candidate containing the literal is reported. This is **not** a grammar-complete disassembly or namespace traversal; bytes in buffers can resemble opcodes, scopes can use compound names, and dynamic objects are unresolved. The seven IDs occur eight times in DSDT, zero literal occurrences in the 61-byte common SSDT.

| Reference ID | Literal property marker | Candidate enclosing NameSeg | _CRS marker | _DEP marker | _STA marker |
|---|---|---|---|---|---|
| QCOM1A2A | _HID | PMBM | yes | yes | yes |
| QCOM1A77 | _HID | BCL1 | yes | yes | no |
| QCOM1A8E | _HID | PMGK | yes | yes | yes |
| QCOM1A11 | _HID | ADC1 | yes | yes | no |
| QCOM1AE5 | _HID | SBTD | no | no | no |
| QCOMFFE0 | _CID | CSW0 | no | yes | no |
| QCOMFFE0 | _CID | WLTM | no | yes | no |
| QCOM1AA4 | _HID | UCS0 | yes | yes | no |

The QCOMFFE0 occurrences are compatible-ID candidates, not primary hardware IDs. A string in an INF does not establish a PnP match in this board's final namespace. Marker absence/presence is not a validated resource or method declaration. Actual full paths, resource descriptors, references, conditional status and dependencies remain unverified. Microsoft describes both firmware temperature reporting and sensor-driver-based reporting in [ACPI-defined thermal zones](https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/acpi-defined-devices#acpi-thermal-zones). Therefore the earlier raw absence of _TMP does not rule out all temperature reporting. See the [AML grammar](https://uefi.org/specs/ACPI/6.5/20_AML_Specification.html) for encoding rules.

## Next gate and handoff

| Matrix scope | Established now | Still required |
|---|---|---|
| A02, A05, A09, A10 | Pinned inputs, structure counts, topology-consistent UID sets, raw checksum issue and possible install-time explanation | Complete semantic table and namespace validation with trusted read-only tools; actual installed table evidence only in a later authorized phase; exact board clocks, interrupts, DMA and processor startup contracts |
| P01, P06–P10, U03 | Refined ID/property candidates and declared power flags | Full _HID/_CID/_CRS/_DEP/_STA resolution, lawful PMIC/thermal/USB interface evidence, mock fault/lifecycle tests before native implementation |
| All other rows | No new functional evidence | Separate board-specific evidence and tests |

Do not redistribute the referenced AML or vendor EFI modules, substitute Haydn binaries, execute AML, evaluate live hardware methods, or edit firmware to make a checksum pass. The next offline review should obtain a trusted ASL disassembler, load only authorized pinned samples for static disassembly, validate full path and cross-table references, record unresolved external objects, and compare the namespace against the selected stock DT/DTBO evidence. A disassembly is not a runtime result. Keep missing rights or semantics blocked before candidate implementation. See [publication policy](../../THIRD_PARTY.md) and [acceptance roadmap](../ROADMAP.md).

**Review disposition:** source URLs and gitlinks verified; 11 companion blob hashes and target DSDT blob checked; header lengths, byte sums and bounded checks computed on actual bytes. No driver or firmware testing was performed. All 68 physical acceptance statuses and feasibility indexes remain unchanged. No physical operations, Windows image, or binary payloads are part of this change.
