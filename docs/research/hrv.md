# V06 | GPU0 hardware revision after ACPI fixups

**The revision nibble in bits 7–4 must be zero if the pinned updater's SJTG value reaches the reference method unchanged.** It reads bits 31–28 from a field the updater confines to 20 bits. This does not identify the [Adreno patch level](revision.md) or establish a firmware defect. No installed table or Windows hardware ID was observed.

## Source and arithmetic

The [boot trace](boot-trace.md) follows the table installation and proposed later updates. The [inventory](boot-sources.tsv) pins the source blobs. The reference GPU0 scope is the one checked in the [video comparison](video.md). Offsets below are decimal bytes from the start of the pinned DSDT to the Name opcode.

| Name | Offset | Raw integer | Requested update | Contribution to GPU0 _HRV |
| --- | --- | --- | --- | --- |
| SIDT | 202 | 0xFFFFFFFF | 4 bytes, source bits 27–20 shifted down | Low four bits become result bits 3–0 |
| SJTG | 246 | 0xFFFFFFFF | 4 bytes, low 20 bits | Top four bits become result bits 7–4 |
| SDFE | 128 | 0xFFFF | 2 bytes from the family variable | Add 0x1800 only for family 0x69 |

The [SM8350 updater](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/AcpiPlatformUpdateLib/AcpiPlatformUpdateLib.c#L30-L159) computes the masks at lines 37–40 and requests SDFE, SIDT and SJTG updates at 153, 158 and 159. Its family query at 96 uses a cast. No assumption about the returned family or the protocol ABI is needed to test the conditional expression. The [ASL library](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/DxeAslUpdateLib/DxeAslUpdateLib.c#L172-L256) searches by name and requests replacement of a table. Earlier returns and individual failures can leave other combinations. The project root has two-clause BSD terms and the ASL library declares BSD-2-Clause-Patent. Reference AML stays private. Only original arithmetic, tests and observations are included.

Evaluating the three initial values gives 0xFF. Arbitrary input fields give 512 possible results. With both masks effective, only 0x00–0x0F and 0x1800–0x180F remain possible across all family values. A matching number cannot prove that all three updates succeeded. A mismatch requires provenance for the installed names, method and update sequence before any binding decision.

## Passive contract and replay

The [C helper](../../contracts/hrv/hrv.c) accepts copied SIDT, SJTG, SDFE and reported revision values as unsigned 32-bit integers. A family above 65535 returns −1. Otherwise flag 1 means SIDT exceeds eight bits, flag 2 means SJTG exceeds 20 bits and flag 4 means the reported revision differs from the supplied fields' arithmetic. The flags combine. For example the raw initial values and 0xFF return 3. Zero means consistency with these checks only.

Run `python3 -B -m contracts.hrv.replay` in the [trusted Linux environment](accessory.md) with iASL and acpiexec 20250404 on PATH. Append `--private SAMPLES SOURCE` with venus-dsdt.aml and the 18 keyed [boot inputs](boot-sources.tsv) in separate trusted directories. The private run verifies the source inventory, update masks and widths, raw names, GPU0 context and normalized method digest. It rejects 16 altered inputs. It only disassembles the reference AML.

The [replay](../../contracts/hrv/replay.py) compiles a separate [arithmetic-only ASL method](../../contracts/hrv/probe.asl) in a temporary directory. It checks both source and generated AML digests before executing that synthetic method. The Python byte oracle and ACPICA agree on 525 inputs spanning all 512 output combinations. The C matrix checks those tuples and 16,800 single-bit changes to reported values, two out-of-width families and all 16,777,216 eight-bit tier and 16-bit family combinations at SJTG 0xFFFFF.

The initial replay completed the synthetic comparison and then stopped on the missing C helper. With the helper present, GCC 14.2.0 on Linux x64 with undefined behavior, bounds and object-size checks and Clang/LLD 19.1.7 under QEMU user AArch64 10.0.13 killed 11 of 11 mutants each. Restoring the original reproduced the guest digest.

| SHA-256 | Digest |
| --- | --- |
| hrv.c | `9bb932f8794340c86758e8e90e65ccc54a53a14e8a1a8c2b7c0182e5c2e7ff51` |
| Synthetic AML | `97655137e49c4dd178176e20e14ced57982a89524ed4221179b28f14b4aee27b` |
| Linux AArch64 test ELF | `2f0c02e78cb221a95b4931bac57ade4840190fb6cb03e4939e7a2b518e7cf48b` |
| Freestanding Windows ARM64 COFF | `6a8ede89c5ec1a60624453e661fec56edbf02a7f663c94f74edf8a77786f50bb` |

The COFF check requires one external definition venus_hrv_compare and no undefined symbols. No hardware read, real AML execution, WDK linking, Windows enumeration or physical testing occurred.
