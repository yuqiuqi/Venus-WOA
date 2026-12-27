# A01 and A03 | Pre-PI memory handoff

**Keep the boot memory map unresolved.** Both [DDR intersections](ddr.md) survive selection for resource descriptors, memory allocations and MMU input. The primary entry stack and the stack described to the next stage also differ. These are source observations. They cannot establish a fault, usable RAM, the eventual Windows memory map or the stack active at any later instruction.

## Pinned path

At [Project Aloha b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e](https://github.com/Project-Aloha/mu_aloha_platforms/tree/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg), use the four [boot manifest](boot-sources.tsv) keys dsc, fdf, and (Andromeda), qc and the five [board source inputs](display-reservation.md). The checker verifies Git blob IDs before ordered marker checks and restricted initializer parsing. It traces the declarations for the GCC AArch64 path without building the firmware, resolving all build overrides or executing any upstream code.

For EXTRA, retain only local copies under their basenames from these paths relative to Platforms/AndromedaPkg. The eight Git blob IDs are in [PINS](../../audits/handoff/replay.py). MemoryInitPei and PrePi inputs carry BSD-2-Clause-Patent notices. The helper C file and map header carry MIT notices. The helper INF lacks a file SPDX identifier. The repository [license](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/LICENSE) has two-clause BSD terms. No upstream files are distributed here.

- MemoryInitPei/MemoryInitPeiLib.inf
- MemoryInitPei/MemoryInitPeiLib.c
- PrePi/PeiUniCore.inf
- PrePi/PrePi.c
- PrePi/AArch64/ModuleEntryPoint.S
- Library/MemoryMapHelperSecLib/MemoryMapHelperSecLib.inf
- Library/MemoryMapHelperSecLib/MemoryMapHelperSecLib.c
- Include/Library/PlatformMemoryMapLib.h

## Two stack calculations

All ranges exclude the end. ModuleEntryPoint.S lines 74–109 use the QC stack base and size for primary entry. The resulting 256 KiB range [0x9FF90000, 0x9FFD0000) agrees with the named UEFI Stack. MemoryMapHelperSecLib.c lines 12–25 use a case-insensitive lookup. The audit requires unique DXE Heap, UEFI Stack and UEFI FD names even though lookup can return the first match.

PrePi.c lines 104–163 assign the named stack address and then replace it with the end of DXE Heap [0x9B800000, 0x9F400000) minus the named size. This gives [0x9F3C0000, 0x9F400000), disjoint from the entry range. Its base becomes the free upper bound for HobConstructor and the base for BuildStackHob. The common 12 GiB system memory size literal cannot establish installed capacity.

## Descriptor selection

MemoryInitPeiLib.c lines 43–53 and 75–129 distinguish three paths. Counts below cover only calls selected per map row, excluding BuildStackHob, other HOBs and the zero terminator. They assume the loop reaches each row.

| USE_MEMORY_FOR_SERIAL_OUTPUT | Rows | Resource | Allocation | MMU input |
| --- | ---: | ---: | ---: | ---: |
| Other | 60 | 58 | 29 | 58 |
| Equal to 1 | 62 | 60 | 30 | 60 |

All three paths retain [0x80600000, 0x80700000) and [0x140000000, 0x141A00000) as pairwise intersections. MMU input also contains [0x146BF000, 0x146C0000) twice because IMEM Base has NoHob and IMEM Cookie Base has AddDev. Both use NS_DEVICE. This does not establish conflicting attributes or how page tables are ultimately populated.

The C selector takes the option ordinal in header order (NoHob, AddMem, AddDev, HobOnlyNoCacheSetting, AllocOnly), two Boolean flags for system memory and runtime data, and the number of MMU rows already used. Bits 0, 1 and 2 indicate resource, allocation and MMU paths. It rejects unknown values and reserves a terminator in the 128-slot table. This stricter check deliberately rejects unknown options that the source switch would send to MMU processing.

The separate stack comparator takes heap, named and entry base/size pairs. Bits 0, 1 and 2 mean entry equals named, named equals derived and entry equals derived. It requires representable exclusive ends, positive sizes and room for the named size in the heap. Both helpers return -1 for invalid inputs.

## Replay and limits

Use the [Linux x64 setup](accessory.md) and run `python3 -B -m audits.handoff.replay`. Append `--private BOOT BOARD EXTRA` for the verified sources above, with BOOT keyed by manifest key and BOARD using the [Local name column](display-reservation.md#reproduction). In BOARD use `lic` for LICENSE and `dsc` for SurfaceDuo2.dsc. The other three retain their basenames. A replay using upstream basenames failed on missing `lic`. With both corrected, stdout matched the private digest below. Two JSON lines precede the public output. Each branch tests the last available slot and six rejection cases covering duplicate and absent names, a changed entry, unknown option, oversized stack and exhausted table.

The initial test-only link failed on the two missing symbols. The implemented helpers passed the independent 2,580-case option table, 82,944 small and shifted stack cases and explicit invalid, unequal and extreme inputs. All 11 disposable mutants returned their expected failure codes on sanitized Linux x64 and QEMU AArch64 Linux user mode. Restored originals passed again. The Windows ARM64 freestanding object has the two expected external definitions and no undefined symbols.

| SHA-256 input or result | Digest |
| --- | --- |
| handoff.c | e82cd1d825986311245cc3ee308f5bfbafc63d0b6d4324339277b738433b7434 |
| matrix.c | 53d6ca15ec6a9376c491ac90153c60c70a49387f5625298e2d5ee09441431434 |
| replay.py | 40fc530896f2eda3092028a8e7fdd98a6096e10a8015528781f6b0c3e14bcc72 |
| Public stdout | 6b5ed4ebfb9a4e019f794bf124b10c6e484ecace1d87ba9bd13611ac11252e6e |
| Private stdout | b8a31bc6ee112c6c933b6124d417e7639046d7baec1838075b8c2965dd046fcb |
| Linux ARM64 ELF | 28abedc3b5ce75a4fd594c34ae96ac48e29926a7d2db53a66e9c6dd74e0ec7bf |
| ARM64 COFF | cae505f3d8ed6854d31a0cebc9a2daa63cd29c5748a1694acdbca10f79b716f8 |

Next establish effective generated PCDs, later stack relocation, DXE resource conflict handling and the final installed map for a specific authorized build. No WDK driver, Windows execution, SM8350 emulation, hardware access or acceptance change follows from these checks.
