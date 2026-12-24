# Boot-time storage, DMA and power evidence

**Decision for A01 and A04.** The pinned SM8350 source requests STOR = 1. The raw Venus DSDT initializes STOR to 0xABCABCAB. The final installed value is unknown. Keep Windows binding, device operation and every physical acceptance row unverified. The second UFS IORT output now has a numeric match in another controller's disabled DT declaration. Its ownership remains unresolved.

## Reproduction

Use the Linux environment and five private samples from the [UFS audit](ufs-storage.md). Keep the checkout and both input directories separate. Use trusted, stable directories with ordinary files only. Preserve LF in this project's TSV. For each [source inventory](boot-sources.tsv) row, place the exact Git blob bytes for its repository, revision and path in the source directory under the **key** column's filename, without extension or line-ending conversion. The inventory includes Aloha's root license. Read the [publication policy](../../THIRD_PARTY.md) before obtaining any materials.

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B -m tools.boot /path/to/private-samples /path/to/private-sources
~~~

The offline command validates the inventory SHA-256, 18 Git blob identities, selected ordered text markers, ACPI samples and the three overlay output hashes. Source is treated as data. It runs the same iASL disassembly and libfdt overlay tools as the UFS audit in a temporary directory. Run time can be several minutes. The reference JSON stdout SHA-256 with Python 3.12.16, iASL 20250404 and libfdt 1.7.2 is d936831b84c210f79ed0e925d04060bd39001827f9a1a00620f766e6f922dc42. An error blocks the comparison. Successful output still marks installed STOR and DMA ownership unknown.

## How the update could reach the installed table

Line references below use the inventory keys. This is a manual source trace supported by pinned text checks. It does not evaluate build conditionals, link firmware, run vendor code or sample an installed table.

1. [Aloha PlatformBuild.py](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/PlatformBuild.py#L15-L17) identifies Sm8350 and SurfaceDuo2 (blob a10a604fa6cfeb9ca8fb0cab11b37e2c681024ad, manual check). For the xiaomi-venus target, dsc 84–88 includes the Qualcomm and Andromeda configurations. The Aloha tree pins MU_BASECORE at 3ae80f5 and Common/MU at 49625b8. The [submodule declarations](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/.gitmodules) identify the repositories.
2. The default storage GUID in dec 1514 decodes to the freeform file GUID in inc. Its RAW sections include IORT and the target DSDT. The FDF includes ACPI table and platform drivers and BDS. The platform driver reads RAW sections, checksums and requests installation (platform 198–229). The protocol copies the buffer and requests addition with checksumming enabled, then publication on success (tables 237–252). The DSDT case updates applicable FADT pointers and checksums (907–1017). This explains how the raw IORT checksum discrepancy could be corrected. No installed checksum is inferred.
3. The library selections in and 31, 282, front 98–99 and qc 51–54 connect the SDT protocol setting and platform libraries. The BDS after-console call (bds 972) reaches the device hook (pb 362), then the platform connection list (boot 818). That function requests the ACPI update (devices 139).
4. In the [SM8350 updater](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/AcpiPlatformUpdateLib/AcpiPlatformUpdateLib.c#L21-L149), lib 30 initializes a 32-bit local to one. Missing ChipInfo, SMEM or PlatformInfo protocols cause early returns. SOID is requested first. Line 149 requests a four-byte STOR update without checking its result.
5. The [ASL library](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/DxeAslUpdateLib/DxeAslUpdateLib.c#L172-L256) looks up a DSDT via SDT enumeration and copies it (aslLib 461–501). Its byte scan checks for an AML Name prefix. It requests removal and reinstallation through the table protocol. The removal status is overwritten. The pinned raw DSDT has one Name-prefixed STOR DWORD. This observation cannot establish the table instance, preceding updates, successful publication or OS-visible value. No table was patched in this audit.

## Cross-controller comparison

The two named components have two mappings each to the same type-3 SMMU node at IORT offset 48. The count and flags fields are zero for each mapping. The table below compares output numbers with the first argument of direct iommus tuples under the corresponding apps SMMU. Each tree has 96 tuples across providers. The three merged Lahaina variants and the Aloha Android sample agree.

| IORT component | Input base | Output base | Direct DT comparison |
|---|---|---|---|
| UFS0 | 0x81030000 | 0x4A0 | Disabled SDHCI, second argument zero |
| UFS0 | 0x81030001 | 0xE0 | Enabled UFS controller, second argument zero |
| SDC2 | 0x86030000 | 0x4E0 | No direct match |
| SDC2 | 0x86030001 | 0xC0 | No direct match |

The SDHCI node's first memory range and level-high SPI number agree with the SDC2 resource values after SPI conversion. SDC2 declares QCOM2466 and dependencies on PEP0 and GIO0. Its status method returns zero. This is consistent with the disabled DT node. Indirect mappings, translation policies and actual DMA transactions remain unverified. Do not reassign streams, activate the SD controller or infer a conflict from this comparison.

## Power dependency and next gates

UFS0 depends on PEP0. With STOR equal to one the reference status method returns 15 and PEP0.BPMD selects CPCC. Otherwise status is zero and the selector returns FPCC. Both packages mention UFS0 and each contains two FSTATE and two DSTATE literals. CPCC contains twelve PSTATE_ADJUST literals and one CRASHDUMP_DSTATE. FPCC contains one PRELOAD_DSTATE and no PSTATE_ADJUST. These are lexical counts in pinned disassembly. They establish neither transitions nor safe operating points.

Require a lawful version-bound installed table capture or a reproducible equivalent firmware model, requester documentation for both paths and the PEP contract before claiming initialization or DMA behavior. No authorized Windows ARM64 INF/build or native hardware model was verified. No Windows release, including 24H2, receives a support claim.

Aloha's root license contains two redistribution conditions. The inspected MU BDS, ACPI and platform-manager source files identify BSD-2-Clause-Patent. The SM8350 updater lacks an individual SPDX header. No blanket rights are assumed for vendor materials. Only original analysis, identifiers, tests and verification code are included. Upstream source, ACPI, device trees and generated outputs remain outside this repository.
