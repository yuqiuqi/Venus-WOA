# V06 | Keep both A660 revision candidates

The Android reference and packed bases 0 and 1 after overlay application declare patch 1. Merged base 2 declares patch 0. Both have a match in the selected Xiaomi table. Only patch 1 appears in the examined Linux v6.18 A660 entry. **Do not substitute one for the other.** These are candidate descriptions, with no observation identifying the active silicon.

| Big-endian chip ID | Xiaomi table entry under these assumptions | ADRENO_ACD flag in that entry | Linux A660 entry |
| --- | --- | --- | --- |
| 0x06060000 | a660 | Absent | No exact match |
| 0x06060001 | a660v2 | Present | Exact match |

A feature flag does not prove active policy, electrical behavior or support. No power operation follows from this comparison.

## Trace

* [MiCode drivers/gpu/msm](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/gpu/msm), adreno.c lines 620–650 and 672–784. The chip source can depend on a revision node. The four pinned trees lack the checked revision selector and the GPU revision fuse property. With no matching revision node, the code uses the GPU node. It tests compatible overrides before ordered numeric matches. The observed qcom,kgsl-3d0 does not select the Shima override. No fuse was read.
* adreno.h lines 37–40 and adreno-gpulist.h lines 6–14, 1552–1644 and 1674–1680. The four bytes represent core, major, minor and patch. The exact patch-zero entry comes before the wildcard. The later Shima entry has a separate compatible selector. Our local policy accepts only the two observed revisions even though the source wildcard is broader.
* [Linux v6.18 Adreno](https://github.com/torvalds/linux/tree/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/gpu/drm/msm/adreno), adreno_device.c lines 47–64, 140–181 and 294–301, adreno_gpu.h line 120 and a6xx_catalog.c lines 995–1014. The legacy compatible is listed. For that string the numeric name parsing falls through to the chip property. The [generic SM8350 include](adreno.md) names 660.1 first, yielding patch 1. The catalog uses a zero-terminated list with an exact ID comparison. This explains a difference in table matching only. It does not validate a Linux probe on Xiaomi hardware.

## Two resource implications

The Xiaomi GMU source adreno_a6xx_gmu.c lines 2541–2556 explains the [nested GPU clock interval](adreno.md). The second mapping is intentional for debugging in that implementation. This evidence cannot assign ownership under Windows.

Both selected Xiaomi profiles mark PDC sequencing in AOP. In adreno_a6xx_gmu.c lines 217–273 the configuration resource is mapped before the AOP branch skips the local sequence-loading path. The four device trees call the 0x0B290000 interval kgsl_gmu_pdc_cfg. The reference ACPI label paired by position is GPU_PDC_SEQ_MEM. The same address carries different role labels. Neither the branch nor those names establish that all PDC work belongs to one component. Keep the configuration and sequence roles unresolved pending an authoritative board and firmware contract.

## Replay

Run `python3 -B -m contracts.revision.replay`. Append `--private SAMPLES MERGED DTS SOURCE` with the [graphics inputs](adreno.md) and a trusted directory of the seven code basenames in [PINS](../../contracts/revision/replay.py). Those files declare GPL-2.0-only. The separate SM8350 include declares BSD-3-Clause. Only original logic and factual observations are distributed. The private check verifies identities, selected table fields, order, compatible strings and the four property values. It rejects five source perturbations and four altered inputs per tree. Call paths and mapping rationale were reviewed manually.

The [comparator](../../contracts/revision/revision.c) takes exact compatible and chip property bytes with readable lengths. Return 1 means patch 0, 2 means patch 1, and 0 rejects the evidence. The legacy form requires exactly four big-endian chip bytes. The exact two-string upstream form permits an absent chip property (null pointer and zero length) or an agreeing patch 1 value. Conflicts fail closed even where one source would prefer the compatible string. Terminators are part of the comparison. This is a strict fixture policy, with no general device matching or firmware selection.

Before implementation the replay stopped on the missing helper. The completed run compares against a Python dictionary for 1,460 generated cases, including bit changes, truncation, appended bytes and all 256 patch values for each compatible form. Eight additional pointer and length cases exercise absent and malformed inputs. GCC 14.2.0 on Linux x64 with undefined behavior, bounds and object-size checks and Clang/LLD 19.1.7 on QEMU user AArch64 10.0.13 detected all 11 mutants per target. Restoring the helper reproduced the guest digest.

| SHA-256 | Digest |
| --- | --- |
| revision.c | `d916633b27076995c64d3a90af8bdb131d448c4a368f5f18467460834c57d336` |
| Linux ARM64 test ELF | `90427617e36c34512842db607a8db547089eb4e0125f5205ac76733ca0e46f16` |
| Windows ARM64 freestanding COFF | `41daf2ddd425fa428f8cbe43aeabe214fb223e9b1a948e391f79481c4b5a0ffa` |

The COFF check requires one defined external venus_revision_compare and no undefined symbols. WDK linking, Windows execution, installed GPU resources, active revision, signed graphics stack and physical behavior remain unverified.
