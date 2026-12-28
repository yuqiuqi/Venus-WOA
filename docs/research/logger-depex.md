# A01 and A04 | What can happen before a diagnostic starts

**Keep physical entry blocked.** Two independent questions remain even for an application that never writes. Can the firmware file logger reach filesystem setup? Which partition driver binds during storage discovery? This extends the [boot assessment](diagnostic-boot.md). The [source manifest](preboot-sources.tsv) supplies the short keys below.

## File logger

The fdf at line 128 names AdvancedFileLogger, file GUID 06e49122-4ef4-45fe-9766-e2eaf2f9472f. The module's TRUE expression (inf 67–68) and library requirement (lib 45–46 via dsc 319) can combine through autogen 559–602. Autogen 1787 enables [optimization](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/BaseTools/Source/Python/AutoGen/GenDepex.py#L268-L359). For just these operands with a little-endian generator, expect the following equivalent bodies. Neither was extracted from a built image.

| Expression | Detached bytes | Checker return |
| --- | --- | --- |
| TRUE AND protocol | 06 02 G 03 08 | 3 |
| Protocol alone | 02 G 08 | 3 |
| TRUE alone | 06 08 | 4 |
| Missing or unsupported input | No valid expression in this profile | 0 |

G denotes the [protocol GUID](https://github.com/microsoft/mu_plus/blob/49625b8f6cabe7e4d9797d192c354b14af0490d1/AdvLoggerPkg/AdvLoggerPkg.dec#L80) in EFI byte order, 5c 69 4f 43 26 ef 12 4a 9e ba dd ef 00 97 49 7c. This differs from the file GUID. Require a trusted caller to establish the exact firmware build, FV, module, original section body and successful extraction. A GPIO, storage or other protocol cannot substitute for G.

The [passive C helper](../../validation/logger/depex.c) evaluates an immutable byte slice against two hypothetical constant protocol states. Subtract one from nonzero results to obtain a mask with bit 0 for absent and bit 1 for present. A return of 1 means always false and 2 means true only when absent. Only [postfix Boolean operations](https://uefi.org/specs/PI/1.9/V2_DXE_Dispatcher.html) with constants and PUSH of G are accepted. Require exactly one value at final END. The 128-byte and 16-stack-entry limits are local. Reject ordering directives, SOR, other GUIDs, internal cached opcodes, missing END and trailing bytes. Never feed a section header, image or live firmware pointer. See [opcode definitions](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Pi/PiDependency.h) and [MU evaluation](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Dispatcher/Dependency.c#L221-L408).

**Neither result nor missing protocol proves non-dispatch.** [MU dispatcher](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Dispatcher/Dispatcher.c#L231-L330) defers EFI_PROTOCOL_ERROR. Other section read failures can produce a null expression and an architectural-service check. Same-volume [APRIORI scheduling](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Dispatcher/Dispatcher.c#L1390-L1475) can bypass ordinary evaluation. The inspected [Venus list](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc) does not explicitly name this logger or its file GUID. The [DXE Core producer](https://github.com/microsoft/mu_plus/blob/49625b8f6cabe7e4d9797d192c354b14af0490d1/AdvLoggerPkg/Library/AdvancedLoggerLib/DxeCore/AdvancedLoggerLib.inf) exists upstream. Its actual inclusion and protocol installation remain unknown.

Even when protocol lookup fails the [access constructor](https://github.com/microsoft/mu_plus/blob/49625b8f6cabe7e4d9797d192c354b14af0490d1/AdvLoggerPkg/Library/AdvancedLoggerAccessLib/AdvancedLoggerAccessLib.c#L518-L565) can return success. After successful dispatch and policy, device and filesystem checks, logger 266 invokes WriteLogFiles. For a first use with accessible existing files, access 499–501 calls DetermineLogFile, whose index write at 452 can precede the first formatted message read at 531. Missing messages do not rule out writes.

## Partition discovery is a separate boundary

The dsc at 146 and 517 declares GptLib and source PartitionDxe. But fdf 81–82 includes [APRIORI](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/APRIORI.inc#L47-L50) and [DXE](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/DXE.inc#L74-L77) with an explicit board PE32 path. The complete Aloha tree lists PartitionDxe.efi blob 77488290da1558758572ff2e302bff551dc2518a. The [generated metadata](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Binaries/MdeModulePkg/Universal/Disk/PartitionDxe/PartitionDxe.inf) names DXE_DRIVER while the [MU source INF](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Disk/PartitionDxe/PartitionDxe.inf#L21-L26) names UEFI_DRIVER. Both have GUID 1FA1F39E-FEFF-4AAE-BD7B-38A070A3B609. Across all three [historical revisions](handoff-chain.md) the two PE32 paths and generated INF blob 18be13dbe766cc2794f1377b14846dbcd36515bd agree. No claim of binary identity across revisions. [Adding GptLib](https://github.com/Project-Aloha/mu_aloha_platforms/commit/85f4d58acf54a307e3b254c37098741036fd2229) cannot demonstrate source correspondence.

A separate [Venus backup tree](https://github.com/Project-Aloha/UEFIFirmwareBackup/tree/b603f9b535325a7ec6b6562f265aa003202aec21/xiaomi-venus/BOOT.MXF.1.0-00852-LAHAINA-2.12801.4) lists the same PartitionDxe.efi blob as the project pin. To reproduce, compare complete Git tree metadata under that directory and the project pin's Venus Binaries directory, using these exact suffixes. Reject truncated listings. The [backup INF](https://github.com/Project-Aloha/UEFIFirmwareBackup/blob/b603f9b535325a7ec6b6562f265aa003202aec21/xiaomi-venus/BOOT.MXF.1.0-00852-LAHAINA-2.12801.4/MdeModulePkg/Universal/Disk/PartitionDxe/PartitionDxe.inf) blob 1887fe7ae86cfb1f61d640884a9900da3eb5c1da differs from the project INF but agrees on GUID and module type. Shared lineage limits independence. No inference about the installed stock OS build.

| Relative metadata path | Common Git blob ID |
| --- | --- |
| MdeModulePkg/Universal/Disk/PartitionDxe/PartitionDxe.efi | 77488290da1558758572ff2e302bff551dc2518a |
| MdeModulePkg/Universal/Disk/DiskIoDxe/DiskIoDxe.efi | 988e4db369e3a3fe891265d0b9257881e7358541 |
| FatPkg/EnhancedFatDxe/Fat.efi | 327895b89fb5c03dfc2f64c9ff547f5b89b62a81 |
| QcomPkg/Drivers/UFSDxe/UFSDxe.efi | 867f88f0e85e514364c017b8f3edefa9fb88aa27 |
| QcomPkg/Drivers/ResetRuntimeDxe/ResetRuntimeDxe.efi | f988b31a94703091380a9179471e57915e5ad21e |

In MU, [detection](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Disk/PartitionDxe/Partition.c#L309-L335) tries GPT first (table at 46–47). [One valid copy and one invalid copy](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Universal/Disk/PartitionDxe/Gpt.c#L144-L175) can trigger repair. The [library](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/GptLib/Gpt.c#L305-L341) attempts a header write before the later array operation, so failure need not leave the medium unchanged. The [UEFI standard](https://uefi.org/specs/UEFI/2.10_A/05_GUID_Partition_Table_Format.html) discusses policy, confirmation and reporting. This source comparison cannot establish the opaque module's behavior.

Require generated dependency and constructor records, actual packaged module identity, producer and dispatch evidence, and independently verified write isolation covering controller discovery, errors and return. Keep recovery and protection gates separate. Never induce partition damage. No upstream binary was fetched for this research. MU sources carry BSD-2-Clause-Patent. The unmarked Aloha board includes are read under repository two-condition terms. No binary rights assumed.

## Reproduction

Run from a trusted checkout with Python 3.12.16, GCC 14.2.0, LLVM 19.1.7 and QEMU user 10.0.13. The optional directory uses all 18 text files named by the manifest keys. It rechecks Git identities, source landmarks and the protocol GUID. Packaging and upstream behavior above are manual analyses.

```sh
python3 -B -m validation.logger.replay
python3 -B -m validation.logger.replay --private PREBOOT
```

The first test harness lacked a sys import. After correction it stopped at the missing implementation as expected. The initial COFF check incorrectly expected zero undefined symbols. Inspection showed two stack-protection dependencies. The replay now requires both and rejects additional unresolved symbols. No security option changed. The Windows object remains unlinked. No WDK, Windows, firmware or physical execution.

Review found a surviving mutant at a10077a. With the remaining-length guard weakened from 16 to 15, PUSH plus the first 15 GUID bytes reached padding. Both uninstrumented tests still returned zero. A separate disposable build now guards each input read against the declared length and requires exit 44 for this fault. The clean instrumented test, original test and restored source all passed. The reported ELF and COFF use the original parser.

Python constructed Boolean trees and evaluated each state separately. Linux x64 with GCC sanitizers and Linux ARM64 under QEMU compared the C results against 1,592 distinct inputs including bit flips, truncations and stack and length boundaries. Both detected all 15 disposable mutations with expected silent failure classes. The oracle digest covers cases.inc.

```
Pinned logger and partition declarations checked. Packaging unknown.
Synthetic expressions 1592 4e8910b7b9cfc89e928da6ebfce35b5809ed438e48d12db91d8c1240b64e818e
ARM64 ELF d38173bea0ce78e9998973f7df0862263a12f77e7729415c4d067a17f9390ad8
Unresolved __security_check_cookie __security_cookie
ARM64 COFF 34710965f53a2332257523a9403eb6f6b28ae2a39cab7f5ac40d4f394e1694cb
3f5b0aac275e991da1a8c9461c63fedc855838a0e2e876e1ac42f59cf790f61d  ../logger167b.public
401819de35d9e1bd9d91369fedd574ad925e4baccc0d7ec460ed0318a50cb8c5  ../logger167b.private
43dc4a3b1aaf786b9b880597d60f654d2335310770b5ad44f2cd2c465cbe3687  validation/logger/depex.c
d25a2fc0fafe54b483ad42b2c60f0e2e69eee58d68738a0988338c296981753c  validation/logger/replay.py
3527b141779efe3844a11256755246af7c1ed39a7dca8ffa9b07fc8710460657  validation/logger/test_depex.c
```

Searches included GitHub Aloha issues for PartitionDxe and GptLib, MU text for CoreAllEfiServicesAvailable, AdvancedLoggerAccessLibConstructor and DetermineLogFile, plus the following queries (UTF-8 percent encoding for Chinese). The standard and pinned sources support the conditional findings. No board-specific recovery policy or verified footage followed from these searches.

- site:uefi.org specs GPT primary backup "restore" platform policy read-only
- site:github.com "PartitionDxe" "xiaomi-venus" Aloha GptLib repair
- %E5%B0%8F%E7%B1%B311%20%E9%AA%81%E9%BE%99888%20UEFI%20%E5%88%86%E5%8C%BA%E8%A1%A8%20%E8%87%AA%E5%8A%A8%E6%81%A2%E5%A4%8D%20PartitionDxe%20%E5%8F%AA%E8%AF%BB
