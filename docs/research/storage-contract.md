# A04 | UFS window, SPI and masked stream audit

**Decision.** Neither the entire ACPI resource window nor the second stream can be assigned to a Windows controller from this evidence. No range is mapped or written. No change to the [acceptance ledger](../../docs/hardware-acceptance.csv) is justified.

See the [clock and supply audit](ufs-clock.md) for the host, PHY and HWKM dependency checks.

## Independent evidence

Start with the [UFS inputs and GIC conversion](ufs-storage.md) and the [installed-table uncertainty and IORT nodes](boot-trace.md). The input digests live in tools/ufs.py and tools/boot.py. This check disassembles a private copy of the DSDT, parses the pinned archival IORT with byte sum 45 modulo 256 and compares four pinned DTs. The IORT checksum is defective. This is an archival comparison only. Aloha Android and the three stock Lahaina overlay results agree on the following observations.

* Under the sampled identity bus translation, 446 nonempty direct /soc register pairs were compared with the UFS0 window at 0x1d84000 of length 0x1c000. Six empty pairs are counted separately. All five intersecting declarations are fully contained. Three belong to the host, one to the PHY and one to HWKM. Host ufs_ice_hwkm and HWKM ice_slave both describe 0x1d90000 with length 0x9000. Counting this interval once leaves 29,168 bytes unexplained by this scan. Neither the overlap nor the gap establishes permission, exclusivity or free space.
* The inherited GICv3 level-high SPI 265 maps numerically to GSI 297. The narrow profile excludes non-SPI types, flags other than 4 and INTIDs outside 32 through 1019.
* For each tree, compare 90 direct apps SMMU tuples, including 55 nonzero masks, against four IORT outputs. A set mask bit ignores that bit. Only 0xe0 matches the host. Only the disabled SDHCI declaration matches 0x4a0. Neither 0xc0 nor 0x4e0 matches. Nonzero masks add no candidates. The comparison uses a 16-bit ceiling and makes no assumption about implemented widths, indirect translations, enabled contexts or OEM routing.

MiCode [two-cell binding](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/Documentation/devicetree/bindings/iommu/arm,smmu.txt#L51-L60) (blob 9e3e515e4e96ff059777ec0be6a3062f9db88b2e), [translation and matching](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/arm-smmu.c#L4070-L4080) (also lines 2509–2517 and 4741, blob 8b11f97a3d8ce87a25ed3f4fb48545de1d9847fe) and [field definitions](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iommu/arm-smmu.h#L99-L102) (blob 74bdf57717243a5aa8529a8d6bc1bfcf2ffa0b21) supply semantics only. This project provides original numeric comparisons, with no kernel code or vendor assets included.

## Reproduction

Use the [Linux tool environment](arm64-layout.md) and the pinned UFS inputs above. Private directories must be trusted ordinary files. MERGED contains m0.dtb, m1.dtb and m2.dtb in boot.MERGED order. No AML runs.

~~~sh
python3 -B -m tools.storage
python3 -B -m tools.storage --private SAMPLES MERGED
~~~

The public run uses 3,528 synthetic cases (seed 8350). The private run adds 3,268 comparisons across the four trees. The Python oracle uses exclusive endpoints, individual unmasked bits and addition. C uses inclusive endpoints with overflow checks, bitwise OR and subtraction. Both runs passed GCC with undefined behavior, strict bounds and object size checks and a separate static Linux ARM64 ELF in QEMU user mode.

| Artifact | SHA-256 |
|---|---|
| Public ELF | 4a4ac5bad3f55f2c3404aea688aa210b52f68e0697f8f2b38a1566753008de96 |
| Private ELF | 9c1ed41539eb81241c9da95370433b67d7f903ba4d2f81ee4d1ed76209d11898 |
| Freestanding ARM64 Windows COFF helper | de7f29c5dd6034219a92a94c0ffc1927b43ccac9fda5931dab6a4a35c0084b80 |

The object exports venus_overlap, venus_mask_match and venus_spi_match. It was compiled only. No WDK driver was built. Progress requires authorized evidence of installed STOR and IORT values, an ownership contract for the duplicate interval, component-specific routing and an exact Windows ARM64 build and binding. Do not remap streams or assume an MMIO layout from these results.

## Ownership checkpoint after the clock audit

**Blocked for Windows binding.** The pinned Linux source distinguishes two separate named resources. In [hwkm.c lines 1022–1046](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/hwkm.c#L1022-L1046) (blob d763292fbd6b3bc8461673f56cba627d80a15439), the HWKM path requests km_master and ice_slave by name and attempts to map both. The optional clock property qcom,enable-hwkm-clk is present on all four sampled HWKM nodes. In [ufshcd-crypto-qti.c lines 271–273](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/scsi/ufs/ufshcd-crypto-qti.c#L271-L273) (a7f629d7c94344c02785ddb9bd45fe6317dfb9c5), the host path requests ufs_ice at 0x1d88000 with length 0x8000. It ends immediately before the duplicated 0x1d90000 region. The [platform path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/scsi/ufs/ufshcd-pltfrm.c#L424) (6c9da5290a40f8c8b352026af8aad30db2d81c51) uses resource zero, ufs_mem. Neither of those two UFS lookup sites requests ufs_ice_hwkm. These are source-level requests, with no evidence of which probes succeeded, exclusive use or the Windows contract.

Rechecking the pinned archival IORT still gives UFS0 input 0x81030000 to 0x4a0 and 0x81030001 to 0xe0. A named memory resource does not imply a DMA requester. The disabled SDHCI tuple remains the only numeric match for 0x4a0 after mask comparison. No evidence here connects that number to HWKM. Stop at this boundary pending an authorized installed-table snapshot, component-specific requester translation and an explicit resource ownership contract for this board and firmware revision. Do not infer a replacement ID, enable the disabled controller or grant access to the shared interval.
