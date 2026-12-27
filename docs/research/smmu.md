# A09 and V06 | SMMU interrupt positions

**Equal list lengths conceal an offset on the graphics controller.** Both reference ACPI and the board's graphics context list contain ten interrupt numbers. Only eight numbers occur in both. Each shared number appears two places later in the board context list and has a different trigger. A position in the ACPI template cannot establish a Windows context-bank assignment.

## Controller identity

The [four Venus trees](video.md) and the generic SM8350 source agree on both ordered interrupt lists, two global interrupts per controller and the first memory window. Each board controller declares qcom,qsmmu-v500, two IOMMU cells and a second 32-byte range. The [reference DSDT](ufs-storage.md) declares QCOM1A09 with different UIDs, PEP0 dependencies and one fixed writable range per template. MMU1 has a local status method returning 15. These are disassembly observations only.

| ACPI device | Board controller | Shared base + length (hex) | Second DT base (hex) | Global IDs | Remaining DT entries | ACPI entries |
| --- | --- | --- | --- | --- | --- | --- |
| MMU0 UID 0 | apps | 15000000 + 100000 | 15182000 | 96, 97 | 96 | 71 |
| MMU1 UID 1 | kgsl | 03DA0000 + 20000 | 03DC2000 | 704, 705 | 10 | 10 |

The DT lists use GIC SPIs, here normalized by adding 32. All are level high. All 81 ACPI entries are exclusive, active-high edge consumers.

- MMU0 numbers match the first 71 DT context positions in order. The remaining 25 DT entries and two globals do not occur in this template.
- MMU1 positions 0–7 have IDs 712–719, matching DT context positions 2–9. DT contexts 0 and 1 have IDs 710 and 711. The last two ACPI IDs are 720 and 735. Neither occurs in this controller's DT list.
- The 653-byte and 104-byte resource encodings occur once each at DSDT offsets 0xB22C and 0xB51E respectively. The comparison excludes the DT global prefix. It does not classify ACPI entries as global or context interrupts.

## Interpretation and sources

MiCode's [arm-smmu.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/arm-smmu.c#L4918-L4934) (GPL-2.0-only, blob `8b11f97a3d8ce87a25ed3f4fb48545de1d9847fe`) counts interrupt resources after the global prefix. Lines 1988–2001 use the bank index on the v2 path and add the global count to locate a context fault interrupt. Lines 4970–4980 reject a shortage and ignore excess entries for v2. The counts above therefore describe declarations. Actual bank availability remains unknown.

MiCode binding lines 39–49 and Linux binding lines 171–172 and 193–199 describe ordered contexts after globals. Linux arm-smmu.c lines 2041–2044 and 2158–2172 show the corresponding DT offset with zero PMU interrupts. Generic DTS declarations start at lines 2174 and 3443. Only facts and original comparisons are included. No third-party implementations, tables or drivers are distributed.

| Source | License marker or scope | Git blob |
| --- | --- | --- |
| [arm,smmu.txt](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/Documentation/devicetree/bindings/iommu/arm,smmu.txt#L39) | No file SPDX, reference only | `9e3e515e4e96ff059777ec0be6a3062f9db88b2e` |
| [arm,smmu.yaml](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/iommu/arm,smmu.yaml#L171) | GPL-2.0-only | `89495f094d52bc6719f51a04f9d7728812a9e648` |
| [arm-smmu.c](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/iommu/arm/arm-smmu/arm-smmu.c#L2041) | GPL-2.0-only | `4ced4b5bee4df3bad1f9d6fa25b0f7cf245d8cd9` |
| [arm,gic-v3.yaml](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/interrupt-controller/arm,gic-v3.yaml#L46) | GPL-2.0 | `f3247a47f9eedc574eaf725cd9fec302fb94b1d4` |
| [irq.h](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/dt-bindings/interrupt-controller/irq.h#L14) | GPL-2.0 OR MIT | `9e3d183e138191fe5227cb5ffc5ff52d81036b15` |
| [sm8350.dtsi](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L2174) | BSD-3-Clause | `fc4ce9d4977e811c993291a3b5c8ed477b69c75e` |

## Reproduce the comparison

Run `python3 -B -m platform_checks.smmu.replay` from a trusted checkout in the [pinned environment](aggregate.md). Add `--private SAMPLES MERGED SOURCE` as in [IPCC](ipcc.md) to compare the pinned DT bytes, unique template offsets, disassembled declarations and generic DTS. This rejects 56 altered tree cases, eight disassembly changes and six DTS changes. Public tests use synthetic data generated from the numeric profiles.

The [helper](../../platform_checks/smmu/smmu.c) accepts readable DT interrupt bytes, their size, a resource template, its size and a zero-based ACPI interrupt index. The caller checks controller identity, GIC domain and two globals. Supported length pairs are 1176/653 and 144/104 bytes. Each big-endian DT triple uses type 0, SPI 0–987 and mode 1 or 4. After one Memory32Fixed descriptor, each little-endian interrupt descriptor carries a single ID 32–1019 with flags 1 or 3. EndTag has checksum byte zero. Both lists must be strictly increasing in this narrow comparison. The binding allows repeated combined interrupts elsewhere.

Return -1 for rejected input or -2 for a valid query without a context number match. Otherwise the result is the zero-based DT position after globals plus 256 for a trigger discrepancy. Both complete lists are checked before returning a match. The helper does not authorize any hardware setting.

## Reverse review

The first build lacked the comparator. Five mutations initially survived on Linux x64 and QEMU AArch64 user mode. Adding global-only matches, inclusive interrupt bounds and DT edge mode caught all five. The expanded [matrix](../../platform_checks/smmu/matrix.c) checks each ACPI position, trigger variants, malformed lengths, duplicates, swaps and 10,423 single-bit changes to descriptor and DT fields. Linking the guest with the helper before the matrix tripped the ELF pin. Restoring matrix-first order reproduced the original digest. The missing-match mutation first fails at the global-only query in stage 6, earlier than the graphics case in stage 2. The corrected harness requires the observed failure stage. Both targets caught all 24 mutants and passed after restoration.

The replay enforces the first five pins below and exercises digest drift. The COFF has one external definition and no undefined symbols. No Windows execution, WDK link or hardware gate advanced. Before binding, require the installed DSDT and IORT, provider and interrupt translation evidence, bank ownership, actual DMA assignments and signed driver contracts. See [storage limitations](storage-contract.md) and [GPU evidence](adreno.md). Do not shift a mapping or change trigger modes based on these comparisons.

| Evidence | SHA-256 |
| --- | --- |
| smmu.c | `0ecaf5d22e2c4644ee7066a248936432b91dee9906701cbaf6f8cb1423b62548` |
| matrix.c | `d1202ea09c8af6f1683261adb40e0753df3e920dddd226ffc38ebbbc2b83e004` |
| Oracle include | `11921fbe4fe3f7a61fd7de44b7eca87b1569711e45a4543cf99c99b9ec72ffd4` |
| Linux ARM64 ELF | `34fdd8d45fc4e1e2eae37ed0e00174bdbf538a12e033f604197474a920b9955c` |
| Windows-target ARM64 COFF | `4e48148ce5f45ce24d52ea07a6f1892e63108af877d6e4aab66e0f0a34db113a` |
| Public stdout | `d77af3c2f726075940d75a05b844c9e7b138fb555707b6b788e89809b4e9ad28` |
| Private stdout | `03ffd326f5589722bfaf499e234abf1a6419c39005adbb754fd3c47ed132ee0d` |
