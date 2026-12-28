# A01, A03, A05 | Reserved memory and firmware resource identity

**The Android XBL log reservation overlaps the first 16 KiB of the Venus TPMControl declaration.** A separate ACPI resource for QCOM05DE looks up a different name and contains placeholders in the raw table. No alias, simultaneous use, successful fixup or corruption is established. Keep both questions open before relying on a memory map or binding a driver.

## Reproduced intersections

The [DDR audit](ddr.md) examined conventional memory. Here the same pinned Android reference and three stock-derived trees each contain a no-map reservation named res_xbl_uefi_log_region@80880000 covering [0x80880000, 0x80894000). Compare [the Venus source](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c#L14-L37) in both serial configurations. End addresses are exclusive.

| Aloha declaration | Span | Portion in the fixed Android reservation |
| --- | --- | --- |
| GPU PRR | 0x80880000 to 0x80890000 | 65,536 bytes |
| TPMControl | 0x80890000 to 0x808a0000 | 16,384 bytes |
| Log Buffer and Info Blk | 0x9fff7000 to 0xa0000000 | None |

No accepted fixed Android range in this comparison intersects the block starting at 0x9fff0000 and ending at 0xa0000000. The [excluded nodes](ddr.md), dynamic placement and later changes preclude inferring free space. Android no-map constrains Android mapping. It does not determine UEFI ownership. The Aloha Log Buffer name does not identify the Android XBL log.

[MiCode venus-r-oss](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina.dtsi#L305-L308) and [Linux 6.12](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/arch/arm64/boot/dts/qcom/sm8350.dtsi#L436-L439) agree on the base and size. The latter is an SoC comparison. These sources can share ancestry and do not establish independent board execution. MiCode DTS rights unconfirmed, reference only. Linux DTS header BSD-3-Clause.

## How the type can change

Read the [HOB construction](handoff.md), [GCD conflict analysis](gcd.md) and [runtime classification](runtime-map.md) first. The following is a manual source trace, conditional on unchanged declarations and successful initialization.

1. Both low regions are reserved resources with the same write-combine capability. TPMControl also requests an allocation HOB of type runtime data. [MU Gcd.c](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Gcd/Gcd.c#L2646-L2802) classifies reserved resources as reserved. Its allocation-HOB import calls CoreAddMemoryDescriptor only after successful allocation for system or more-reliable memory. A still-reserved TPMControl cannot enter as runtime data through this path.
2. [Page.c](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Mem/Page.c#L2037-L2085) separately exports reserved GCD ranges as reserved. It can combine consecutive entries with equal capabilities, attributes, GCD memory and I/O types. Thus a descriptor can span both low declarations. Runtime capability alone does not establish the active runtime bit.
3. The two high declarations use tested system memory and request runtime data. Successful imports can [coalesce](https://github.com/microsoft/mu_basecore/blob/3ae80f514a7edfb6c3a2e6aa419e65f860be6112/MdeModulePkg/Core/Dxe/Mem/Page.c#L208-L225) when adjacent with equal types and attributes. [PlatformPeiLib.c](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/PlatformPei/PlatformPeiLib.c#L140-L158) looks up Info Blk and passes its address into a GUID HOB. A combined range cannot establish the consumer's identity or lifetime.
4. The [MU change introducing the deprecated 4 KiB option](https://github.com/microsoft/mu_basecore/commit/66f06fa199b62db29613420a3540f0a6e2a7139d) explicitly warns of specification incompatibility. Require actual build settings and effective ARM attributes for every affected 64 KiB block. The [image alignment proposal](https://github.com/tianocore/edk2/issues/11641) concerns another layer. No change to flags or addresses is justified.

## Separate ACPI resource gap

The [boot manifest](boot-sources.tsv) pins the SM8350 update library. [Lines 130–135 and 171–172](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Silicon/QC/Sm8350/QcomPkg/Library/AcpiPlatformUpdateLib/AcpiPlatformUpdateLib.c#L130-L172) look up TGCM and request TCMA and TCML updates. The [selected helper](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/AndromedaPkg/Library/MemoryMapHelperSecLib/MemoryMapHelperSecLib.c#L12-L26) compares names without case. The board source lacks TGCM. The failure values are 0xDEADBEEF and 0xBEEFDEAD.

Private disassembly confirms the same raw Name values and TREE resource markers. The address and length fields of a Memory32Fixed template receive the names via TGCA and TGCL before the buffer return. The pair sums to 0x19d9d9d9c in unbounded arithmetic. Treat these as sentinels. Do not interpret them as a usable range or replace them with TPMControl. The raw values already equal the fallback, so observing them cannot prove that the update ran. The two commented entries in [ACPI.inc](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Include/ACPI.inc#L12-L15) cannot prove installed table absence.

The [reference INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/TrEE/QcTrEE.inf#L18-L38) blob 83a705eed86006e0be5d5eee3593fb6262b9e039 names ACPI QCOM05DE in Standard.NTARM64.10.0...16299. This is a [text match](../reference-inf-audit.csv). Require authorized installed resources, vendor ownership evidence and signed package eligibility for the exact Windows build. No package redistribution or binding is implied.

Inspected MU and PlatformPei sources carry BSD-2-Clause-Patent headers, the lookup helper MIT. See [source rights](boot-trace.md) for Aloha and pinned artifacts. Only original code and observations are included.

## Passive comparison

[venus_windows](../../validation/map_windows/windows.c) reads an immutable caller-owned copy, never physical memory. Use a separately authenticated single-generation map. Preserve its original order privately and supply a physically sorted comparison copy. The caller must supply the true byte length, stride, descriptor version and disjoint writable 48-byte output. The local profile permits 1–1024 records with the [PR 164](runtime-map.md) version 1, 48-byte stride and pre-virtual constraints. Every record must validate. Reject overlap or decreasing addresses even outside the windows. Invalid input returns zero and clears a supplied output. A null output returns zero.

Success returns one. Output bytes 0–31 cover 4 KiB pages from 0x80880000 and bytes 32–47 cover pages from 0x9fff0000. Zero means no supplied descriptor. Otherwise subtract one, take the low nibble as the EFI type and bit 4 as the runtime flag. No page is authorized for use. The projection discards other attributes, boundaries and owner identity. The public example demonstrates two different segmentations producing exactly the same observation. A single descriptor test cannot detect this ambiguity.

## Reproduction

Use the trusted Python 3.12 Linux x64 checkout with GCC 14.2.0, LLVM 19.1.7 and QEMU user 10.0.13. The second invocation additionally requires iASL 20250404, the existing [sample and merged DT directories](ddr.md), mem from [preboot](preboot-sources.tsv) and lib from [boot](boot-sources.tsv), each under its short key. Disassembly only. The script does not execute AML.

```sh
python3 -B -m validation.map_windows.replay
python3 -B -m validation.map_windows.replay --private SAMPLES MERGED PREBOOT SOURCES
```

Review reproduced a false-positive path at a057c51. The old harness accepted exit 1 with a diagnostic, which could mask a fatal sanitizer error. Both test executables now require silence and distinct failure codes 41 through 46. Two negative harness probes reject reserved status 1 and stderr with expected status 41.

The initial fixture run stopped at missing windows.c. The completed tests compare Python absolute-byte membership with C page arithmetic across 196 synthetic maps plus independent size, misalignment and descriptor count tests. Native GCC sanitizers and Linux ARM64 user emulation caught all 16 mutations by expected exit class. The private replay also rejected five missing raw markers. The hashed generator output is cases.inc. A combined translation unit uses the hash-pinned original record helper. The freestanding Windows ARM64 COFF was inspected only. No driver link, Windows execution or hardware observation.

```
Static intersections 65536 and 16384 bytes. Raw TREE placeholders. Installed state unknown.
Synthetic maps 196 398b1bb42e525d3f138a1aa6b7e4ecbea3bbc444a78afd2a9d83581d834b0ed4
ARM64 ELF 07af1996f9914c7dca9eff842e4d90de803cb54a0f32a14510a8ffb8eff29c65
ARM64 COFF f67c96ac3cf08e1af043276ee8ec11641d46e4cd587f8f00e99d05aa231fd02d
2a81beb7c2810314a90f94f680e8ea0cf69989454a5f677d52d375551df037be  ../windows166b.public
9b206c39170297792465afdd310de0fd48cfe40c292e558428bede2ccf62f867  ../windows166b.private
6a87fecd8e64c0616df31354ab122c8f7054191d10beb0eaf938268b56097447  validation/map_windows/replay.py
5667f98edae207e519212806e7224f39393bc08c5e86c1607541aa8f32000898  validation/map_windows/test_windows.c
daac5acf4b1b649b94a684684444ae65d261dde5e26e602257e60da3342dcd2e  validation/map_windows/windows.c
```

## Search record

| Query | Decision |
| --- | --- |
| `"res_xbl_uefi_log_region" "80880000" lahaina Xiaomi venus` | Checked MiCode base and four actual DT inputs. |
| `"0x80890000" "TPMControl" "SM8350" Aloha EDK2` | Used the exact target initializer. No inferred alias. |
| `site:github.com/tianocore/edk2 issues "CoreAddMemoryDescriptor" EfiGcdMemoryTypeReserved HOB runtime` | Used MU submodule revision instead of moving upstream. |
| `AArch64 4K granularity` in MU commits | Deprecated-option warning above. |
| `site:github.com/Project-Aloha "TGCM" "TCMA" QCOM05DE Venus` | No installed resource result. Traced pinned code directly. |
| `%E5%B0%8F%E7%B1%B311%20%E9%AA%81%E9%BE%99888%20XBL%20UEFI%20%E6%97%A5%E5%BF%97%20%E4%BF%9D%E7%95%99%E5%86%85%E5%AD%98%20%E5%9C%B0%E5%9D%80%2080880000` | No verified board observation. |
| `%E5%B0%8F%E7%B1%B311%20%E9%AA%81%E9%BE%99888%20ACPI%20QCOM05DE%20TGCM%20Windows%20%E9%A9%B1%E5%8A%A8%20%E8%AE%BE%E5%A4%87%E8%B5%84%E6%BA%90` | No Windows binding receipt. |
