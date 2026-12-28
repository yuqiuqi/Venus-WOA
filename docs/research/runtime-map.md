# A01, A03 | Venus runtime map and failed firmware handoff

**Two Venus runtime data declarations meet 4 KiB boundaries but start inside a 64 KiB block.** Even merging the pair leaves a partial block. This is a concrete reason to obtain the effective DXE Core flags and memory map before diagnosing a failed ExitBootServices call. No failure was observed on hardware.

## Board and allocation path

At the [Aloha pin](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/SurfaceDuo2.dsc#L75-L88), use xiaomi-venus. The [board declarations](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c#L15-L37) and [common build options](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Andromeda.dsc.inc#L658-L674) are mem and dsc in [the pinned manifest](preboot-sources.tsv). The [map header](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Include/Library/PlatformMemoryMapLib.h#L75-L86) expands RtData to runtime services data. WRITE_BACK_XN aliases plain write-back, so the suffix cannot attest execute protection. [Memory initialization](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/MemoryInitPei/MemoryInitPeiLib.c#L43-L136) builds allocation HOBs for system memory or runtime data on the AddMem path. A declaration does not identify the final DXE entry.

| Line and region | Physical start | 4 KiB pages | Start and exclusive end on 64 KiB boundaries | Diagnostic flags with synthetic runtime bit |
| --- | --- | --- | --- | --- |
| 15 TPMControl | 0x80890000 | 16 | yes, yes | 19 |
| 36 Log Buffer | 0x9fff7000 | 8 | no, no | 31 |
| 37 Info Blk | 0x9ffff000 | 1 | no, yes | 23 |
| Hypothetical combined pair | 0x9fff7000 | 9 | no, yes | 23 |

Line 35 supplies the preceding seven pages of the block starting at 0x9fff0000. All sixteen request WRITE_BACK_XN. The preceding region is conventional RAM. [UEFI 2.11 §2.3.6](https://uefi.org/specs/UEFI/2.11/02_Overview.html) requires uniform Table 2.5 ARM memory attributes across the whole 64 KiB block when even one page is runtime code, runtime data, reserved or ACPI NVS. Its runtime descriptor alignment is 4 KiB. The later 64 KiB descriptor requirement in §2.3.8 applies to LoongArch. Table 2.6 permissions and [Windows VBS protection requirements](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-vbs) are separate. A capability mask cannot attest current cacheability, shareability or permissions.

Aloha dsc line 660 requests __DEPRECATED_AARCH64_4K_RUNTIME_GRANULARITY. MU [ProcessorBind.h](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/AArch64/ProcessorBind.h#L165-L170) selects 4 KiB when defined, otherwise 64 KiB. The runtime image linker settings at dsc 671–674 independently request 64 KiB alignment. Only generated module settings and actual include resolution can settle the choice. See the [build report location](handoff-chain.md).

## Failure and recovery

* MU [MemoryBin.h](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/PrivateInclude/MemoryBin.h#L15-L24) distinguishes Special from Runtime. [Page.c](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Mem/Page.c#L36-L54) initializes Runtime for types 5, 6 and 13. [CoreTerminateMemoryMap](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Mem/Page.c#L2302-L2358) checks internal runtime entries' starts and exclusive ends. Either this alignment check or a stale map key can produce EFI_INVALID_PARAMETER. [Exported entries](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Mem/Page.c#L1782-L1877) can be merged. A descriptor cannot reconstruct internal boundaries or the key.
* [DXE Core](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/DxeMain/DxeMain.c#L800-L822) requests timer period zero before validating the map. On error it signals failure and returns without local restart. [Arm TimerDxe](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/ArmPkg/Drivers/TimerDxe/TimerDxe.c#L140-L174) disables the timer for zero. [UEFI §7.4.6](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html) permits partial shutdown. Keep any future firmware-only diagnostic before this boundary.
* [Venus APRIORI](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc#L11-L82) names TimerDxe, QcomWDogDxe and WatchdogTimerDxe. The [generic implementation](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/WatchdogTimerDxe/WatchdogTimer.c#L214-L238) uses an event. [Boot manager](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/UefiBootManagerLib/BmBoot.c#L2144-L2186) requests five minutes and later cancellation without checking status. The [vendor declaration](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/PatchedBinaries/QcomWDogDxe.inf) cannot establish ownership or independent reset. Require dispatch, independent stall protection, failure listeners and verified return evidence. The [diagnostic stop gates](diagnostic-boot.md) remain closed.

## Detached record contract

[venus_runtime_record](../../validation/runtime_map/record.c) consumes one trusted caller-delimited, readable little-endian pre-virtual record. The narrow profile requires version 1 and exactly 48 bytes. MU adds eight bytes to the 40-byte [AArch64 descriptor](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Uefi/UefiSpec.h#L148-L187) in Page.c 1782–1798. Respect reported stride and version independently before slicing. The helper cannot detect a wrongly sliced record. Padding is opaque. Reject null input, [types outside 0–15](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Uefi/UefiMultiPhase.h#L40-L119), nonzero VirtualStart, misaligned physical start, zero pages and a last page beyond the 64-bit space. The final page ending exactly at 2^64 is representable in page units.

Return -1 for unsupported input. Otherwise sum independent flags. 1 marks a type with MU's initial Runtime classification, 2 the supplied EFI_MEMORY_RUNTIME bit, 4 a start inside a 64 KiB block, 8 an exclusive end inside one, and 16 a type triggering the ARM uniformity rule. Zero is a description, never an acceptance verdict. Report contradictory fields separately, including a runtime-marked NVS descriptor. No complete-map, neighbor, overlap, attribute, MAT, freshness or hardware check is implied.

## Research and rights

Aloha map follows repository two-condition terms, map header MIT, inspected initialization and common DSC and MU files BSD-2-Clause-Patent. See [source lineage](boot-trace.md). UEFI and Microsoft documentation are references only. No upstream code or binaries included.

| Search | Decision |
| --- | --- |
| `"__DEPRECATED_AARCH64_4K_RUNTIME_GRANULARITY" "mu_basecore" UEFI 64K` | Resolved from pinned header and DSC. |
| `site:uefi.org 64KiB runtime memory regions AArch64 4KiB same attributes UEFI` | Architecture-specific rule above. |
| `site:learn.microsoft.com "64 KB" "EFI_MEMORY_RUNTIME" ARM64 Windows UEFI Runtime Services 64KB` | No Windows universal 64 KiB descriptor requirement established. |
| `site:github.com/torvalds/linux efi-stub arm64 64K runtime memory map contiguous attributes alignment` | [Linux stub at 6.12](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/drivers/firmware/efi/libstub/efi-stub.c#L210-L265) preserves offsets on one path. Comparison only, GPL source excluded. |
| `"gEventExitBootServicesFailedGuid" "SetTimerPeriod" edk2 mu_basecore watchdog` | No proven Venus timer restart. [EDK II discussion](https://github.com/tianocore/edk2/discussions/10744) concerns image alignment. |
| `%E5%B0%8F%E7%B1%B311%20%E9%AA%81%E9%BE%99888%20Venus%20UEFI%20%E8%BF%90%E8%A1%8C%E6%97%B6%E5%86%85%E5%AD%98%2064K%20%E5%AF%B9%E9%BD%90%20Log%20Buffer%20Info%20Blk` | UTF-8 encoded query. No verified board execution. |

## Replay

Run from the trusted root with Python 3.12, GCC 14.2.0, LLVM 19.1.7 and QEMU user 10.0.13.

```sh
python3 -B -m validation.runtime_map.replay
python3 -B -m validation.runtime_map.replay --private SOURCES
```

The second invocation additionally checks the exact mem and dsc files. Each one-byte truncation was separately rejected. The initial test lacked record.c. The implemented suite uses Python unbounded byte arithmetic against C page arithmetic, every standard type and all 16 start and length residues, malformed lengths, version, high bits and final-page boundaries. Both Linux x64 with GCC sanitizers and QEMU ARM64 rejected all 13 deliberate mutations with expected exit codes. Restored ARM ELF hashes matched. The Windows ARM64 freestanding object was inspected only. No WDK link, Windows execution, real capture or hardware test.

```
Pinned Venus declarations only, effective mappings unknown
Rows 14714 packed SHA256 8ff68b7706537fd1a7489059b5b4ab5029af1d2df3be12baef5943e5fa1e904c
ARM64 ELF de02069101ccb3b783fa330344091d2dd3184b48ada7c8519e40c017a2f38e27
ARM64 COFF e398b6dd55fee5fc1cbdf063e40b72a9273a3de168632452db60b8759fc188d6
41e722f46fcfd9e653f5e609d43c4d675602fbedb7e0579ba7acc37f547656c9  ../runtime164.public
ccd59072002e144366c8cc055410996e242978f5dfa4e36691de4ebe9b5d1a9a  ../runtime164.private
43b7b152480cd42b937be77e18396dc5a7aec5558d87c7729d7346b454c182a3  validation/runtime_map/record.c
efdf311522622f45ff791c7bfbdcf1dff8fd25de2f5001c19ec34465a0d28f3a  validation/runtime_map/replay.py
1165733ec0b64cc81c30e9b7978a5a8e58447ebfcfda02214c2c485bfa55db48  validation/runtime_map/test_record.c
```
