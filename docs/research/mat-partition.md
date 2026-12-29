# A01 and A03 | Runtime memory coverage at the Windows handoff

**A build default, a protection settings handoff block (HOB) and a published memory attributes table (MAT) answer different questions.** The effective Venus configuration and page permissions remain unknown. Preserve existing protections. No firmware change or execution is part of this check.

## Evidence before interpreting a table

* [SurfaceDuo2 build defaults](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/PlatformBuild.py#L248-L258) request MEMORY_PROTECTION=TRUE. The [common PrePi source](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/PrePi/PrePi.c#L193-L206) constructs DXE and MM settings HOBs with SETTINGS_OFF. The [DXE initializer](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Include/Guid/DxeMemoryProtectionSettings.h#L458-L476) includes zero values for several guards. The [Mu constructor](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/MemoryProtectionHobLib/DxeMemoryProtectionHobLib.c#L261-L301) looks up the first matching HOB. Verify actual component selection, effective settings and HOB order before inferring policy from either source. See the [build evidence gate](handoff-chain.md).
* [DXE Core](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/DxeMain/DxeMain.c#L475-L476) separately initializes MAT and memory protection. [Publication](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Misc/MemoryAttributesTable.c#L89-L238) starts enabled and can temporarily reserve the GUID with MAX_ADDRESS. [Events and allocations](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Misc/MemoryAttributesTable.c#L247-L348) can change the table. A GUID or early copy cannot establish final coverage. An [image alignment error](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Library/ImagePropertiesRecordLib/ImagePropertiesRecordLib.c#L1075-L1090) returning EFI_ABORTED or [no code segments](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Misc/MemoryAttributesTable.c#L600-L651) can disable subsequent installation. A [fallback](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Misc/MemoryAttributesTable.c#L457-L475) can mark runtime code both read-only and execute-protected.
* The [MAT header](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdePkg/Include/Guid/MemoryAttributesTable.h#L12-L26) uses version 2. Mu [copies code and data](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Misc/MemoryAttributesTable.c#L191-L222) using the reported stride, retaining RO, XP and RUNTIME. The [48-byte map stride](runtime-map.md) in this profile is independent of 4 KiB pages, 64 KiB ARM memory attribute uniformity and runtime image linker alignment. These sources describe a candidate path. Obtain a provenance-bound final map and table from the same generation, image section inventory, build flags and effective policy evidence before drawing platform conclusions.

## Detached comparison

[UEFI 2.11 §4.6.3](https://uefi.org/specs/UEFI/2.11/04_EFI_System_Table.html#efi-memory-attributes-table) requires ordered subdivisions within a single parent and describes omitted regions. [Microsoft VBS](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-vbs) requires full runtime reporting and RO, XP or both on every entry. [Linux](https://github.com/torvalds/linux/blob/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7/drivers/firmware/efi/memattr.c#L90-L215) provides a separate containment and type comparison. Its page-size checks and handling of skipped entries cannot establish Windows acceptance.

The [pure comparison](../../validation/runtime_map/mat.c) takes readable byte spans for the complete ordered pre-virtual map and MAT including its 16-byte header. Use little-endian version 1 map descriptors, report map stride separately and require 48 bytes in both inputs. Each is bounded to 1–4096 records. Only MAT flags 0 and 1 are recognized. The bit alone cannot attest forward control-flow protection. The existing [record checker](../../validation/runtime_map/record.c) validates individual ranges. Padding is ignored.

One means the supplied map is ordered without overlap and every runtime code/data parent has the runtime bit and is exactly partitioned by same-type MAT records. Each child must carry runtime plus RO, XP or both and no other attribute bits. Zero means mismatch or unsupported profile. This deliberately narrow diagnostic rejects other MAT types rather than implementing general OS consumption. Other map types participate only in structural and ordering checks. It cannot certify completeness of supplied inputs, other runtime types, code/data separation, executable coverage, page tables, VBS or safe return.

For the [Venus Log Buffer and Info Blk declarations](runtime-map.md), take hypothetical runtime data parents of eight and one pages starting at 0x9fff7000 and 0x9ffff000. With synthetic runtime and XP bits, matching children score one. A seven-plus-two split scores zero even though the union is unchanged. The second child crosses the original boundary. If the map instead reports one nine-page parent, an eight-plus-one split fits. No installed Venus map was available.

## Replay and review

Use Python 3.12.16, GCC 14.2.0, Debian LLVM 19.1.7 and QEMU user mode 10.0.13 on Linux x64 with the [project tools](arm64-layout.md).

```sh
set -eu
out=$(mktemp -d)
python3 -B -m validation.runtime_map.mat > "$out/one"
python3 -B -m validation.runtime_map.mat > "$out/two"
cmp "$out/one" "$out/two"
cat "$out/one"
```

The [page-set oracle](../../validation/runtime_map/mat.py) compares small typed page sets independently of the streaming C cursor. The [test entry](../../validation/runtime_map/test_mat.c) checks lengths, profiles and 1,516 paired fixtures including malformed headers, reversed ranges, gaps and the final addressable page. Thirteen match. The initial link lacked venus_mat_partition. An ambiguous mutation selector was narrowed. Removing final consumption validation admitted a truncated map in the length suite before reaching the paired fixtures, so this mutation must fail in the length suite. Review reproduced an ambiguous exit 1 with a diagnostic-producing subprocess. The corrected harness requires silent test exits 41 for the length/profile suite or 42 for paired mismatches or 43 for size boundaries and silent zero on clean runs. Probes reject ordinary error statuses 1 and 2 and reject diagnostic output even for 0, 41, 42 and 43. A two-entry cap survived the original two-record fixtures. Separate tests now cover 1, 3, 4095, 4096 and 4097 entries with both one-to-one and single-parent partitions. All 15 mutations then failed as expected on sanitized x64 and Linux AArch64 under QEMU. Clean replay follows restoration. The Windows ARM64 COFF references venus_runtime_record. WDK linking, Windows execution, private captures and physical acceptance remain untested.

```text
9648a0e268d7dae4bdff1ad36a2f194c9692e1fb672f0cb2028c73e10177a6fd  validation/runtime_map/mat.c
43b7b152480cd42b937be77e18396dc5a7aec5558d87c7729d7346b454c182a3  validation/runtime_map/record.c
012063b0d92c9918da680b625fd152a80d94a35c1ee6322e5a073c09daaf9daf  validation/runtime_map/mat.py
8e64bec3dfd154de4f9825da46fa22d2724538c8900b8c97efd05f5c1d6170be  validation/runtime_map/test_mat.c
68463b1629d16d3b08f056bc3bcf043056d0a9d1d1111e55a007fc139af0fba5  packed pairs
a2e68e3bf516b8a521ecb2c11d32ff731f1578f06748ae657a02f35c196ec0e7  Linux ARM64 ELF
f3d917d9760d9949932966ae78c3f0b6ac2437b7ac7cb0fcf5762bb196df987d  Windows ARM64 COFF
```

Research included Venus SM8350 memory protection, UEFI memory attributes table subdivisions, Chinese-language Xiaomi 11 ARM firmware protection searches and [Aloha #414](https://github.com/Project-Aloha/mu_aloha_platforms/issues/414). Platform reuse discussion supplies no installed MAT. Aloha repository BSD-2-Clause, cited PrePi and Mu implementation BSD-2-Clause-Patent, Linux comparison GPL-2.0. Reference only. Original project code follows [project terms](../../LICENSE) and [third-party boundaries](../../THIRD_PARTY.md).
