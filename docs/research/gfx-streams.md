# V06 | Graphics stream pairs across two reference driver families

**One interpretation covers the four selected board pairs, but the labels diverge.** The [GMU tuple](adreno.md) coincides with a record commented as GPU ECP firmware. A numerical coincidence cannot establish context ownership. Do not translate these comparisons into DMA configuration.

## Evidence chain

The reference SMMU model for QCOM1A09 points through AddService to a service install section with two numbered parameter GUIDs. The separate QCOM1A8F IOMMU model has a distinct service. Its associated reference extension text lists a subsystem-qualified MTP08350 model. The extension hardware section and SMMU service section list the **same two distinct GUID strings at corresponding indices**. They have different registry contexts. Matching index numbers alone cannot establish an ACPI UID relationship. Nothing here checks whether Windows selects or combines these packages.

The SMMU install section also references dynamic settings. Within group 1, comments at lines 442–447 label the five CTXI triples as client, context bank and VM. The S2CB key suffixes use client, VM and bank order according to the adjacent comments. The [audit](../../platform_checks/gfx/audit.py) joins by all three fields, independent of row order. It accepts only the observed single-client, one-entry-per-bank shape. The IOMMU extension uses a different CTXI format at lines 159–161. It is excluded from this decoder.

After the entry byte, the S2CB comments group the remaining bytes into stream and mask fields. Treating each as a high-byte-first pair gives the following comparison against the four named consumers in each of the three merged trees and the Android reference. Reversing both fields yields zero exact tuple overlaps. Neither interpretation establishes the vendor ABI or the meaning of the mask.

| Selected DT consumer | Reference bank index under first hypothesis | CTXI comment label |
| --- | --- | --- |
| user | 0 | GPU |
| secure | 1 | GPU_P |
| LPAC | 2 | GPU_LPAC |
| No equal pair in this selection | 3 | GPU_ECP |
| GMU | 4 | GPU_ECP_FW |

The [graphics SMMU interrupt discrepancy](smmu.md) remains. The unmatched row says nothing about other consumers. Resolving this requires authorized per-version field definitions and ownership records, the installed ACPI and DMA topology and evidence of the selected signed packages for the target. The SMMC resource payload was neither obtained nor inspected.

## Pinned inputs

Use private, authorized INF text from [the reference tree](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/tree/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8), subject to [third-party restrictions](../../THIRD_PARTY.md). The audit pins raw byte SHA-256 before decoding. No external settings, binaries or INF files are shipped. The section reader only handles the selected directives on these exact inputs.

| Path | Git blob | Scope |
| --- | --- | --- |
| Drivers/SOC/SMMU/qcsmmu8350.inf | 149c2db2cdcec5350fe474e692638eb77af4112e | 42–96, 123–133, 154, 441–467 |
| Drivers/SOC/IOMMU/qciommu.inf | e269782bacf566e344561e014546d543595adfe4 | ARM64 model and service |
| Extensions/SOC/IOMMU/qciommuext8350.inf | e58c33c16451e832ebcfc06feafea4609b80dfd5 | 36–75, 159–161 |

## Repeat and falsify

From the root on Linux x64 use the [Adreno inputs](adreno.md) with venus-android.dtb in SAMPLES, m0.dtb through m2.dtb in MERGED and the three named text files in INPUTS. The existing tree comparison verifies providers and widths before extracting pairs.

```
python3 -B -m unittest platform_checks.gfx.check_audit
python3 -B -m platform_checks.gfx.audit SAMPLES MERGED INPUTS
```

The initial tests failed to import the absent implementation. The first mutation run exposed a test gap. Removing the duplicate bank check survived because the repeated row also repeated the pair, tripping another check. The retained case now changes just the second mask for the same bank. Five tests passed twice with 12 of 12 mutants killed and exact source restoration. The private replay rejects three truncations and seven text changes. Both runs reproduced these SHA-256 values.

| Item | SHA-256 |
| --- | --- |
| audit.py | fa9d64de672e52235ded8d8ce7e9986b4d469c681d3c0766ad1db8ed7b437cf0 |
| Mutation stdout | 06528d5a9ccea323c1b4f9e97ab3093e6251a2a65b033d3aa58032a9e870ec5c |
| Private comparison stdout | 53525df24f1a95c4773b853952292df325d5c43fcf15b6fd2a0279bcae7a53e2 |

This is host-side analysis only. It adds no ARM64 binary, WDK build, Windows runtime evidence or hardware result.
