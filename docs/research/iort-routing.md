# A04 and A09 | Same stream IDs, different storage routes

**The two references exchange the first UFS and SD outputs.** Sorting output IDs before comparing would hide this difference. The [Silicium Venus inventory](https://github.com/Project-Silicium/Silicium-ACPI/blob/5c65aab91a82952b5556adc38733096f120ac35e/Platforms/Xiaomi/venus/AcpiTables.inf) does not list IORT. The nearby disassembly cannot be assumed to describe a Venus boot.

| Component | Input | 8350 built-in | Silicium text | Matching direct declarations across all four DTs |
|---|---|---|---|---|
| UFS0 | 0x81030000 | 0x4A0 | 0x4E0 | Built-in hits disabled SDHCI. Text has no hit. |
| UFS0 | 0x81030001 | 0xE0 | 0xE0 | Both hit enabled UFS. |
| SDC2 | 0x86030000 | 0x4E0 | 0x4A0 | Built-in has no hit. Text hits disabled SDHCI. |
| SDC2 | 0x86030001 | 0xC0 | 0xC0 | Neither has a hit. |

These are numeric matches. An unmatched stream might depend on an indirect translation or a different firmware configuration. A disabled client is still a declaration. Even the second column of outputs leaves two IDs unexplained. Do not reassign a stream, select a driver, enable a controller or infer ownership of the [shared HWKM range](storage-contract.md).

## Evidence and selection limits

- The [original comparison](boot-trace.md) and [built-in inventory](ufs-storage.md) pin WOA-Project/acpi_oem_qcom_common 2e6dfa48ab8a9ead363f46a8988611193403eeaa, 8350/builtin/IORT.aml blob 15a5fdfc9acbcd3bab8ad2f06ba3c8b890eaae98. Its archival checksum failed. This replay uses those four recorded tuples as constants. The archival binary is absent here and was not reacquired.
- [Project-Silicium/Silicium-ACPI](https://github.com/Project-Silicium/Silicium-ACPI/tree/5c65aab91a82952b5556adc38733096f120ac35e) at the [pinned gitlink](touch-pump.md#independent-search-for-a-working-touch-binding) supplies Platforms/Xiaomi/venus/AcpiTables.inf (466aa50ec48f3de3c3a4c11a47aa5d6a12862e09) and [Silicon/Qualcomm/Lahaina/Decompiled/IORT.dsl](https://github.com/Project-Silicium/Silicium-ACPI/blob/5c65aab91a82952b5556adc38733096f120ac35e/Silicon/Qualcomm/Lahaina/Decompiled/IORT.dsl) (c65f8f37aefab0f62b634fa0b7e9904d1b4b6c5b). The text has a checksum warning. It declares 16 nodes and 5,503 bytes. SDC2 and UFS0 start at decimal offsets 4435 and 4536, with two mappings each at relative offset 61. Their references point to offset 48, type 3, base 0x15000000. The replay follows the lengths and selected scalar fields, ignoring padding and raw dumps. An initial generic numeric scan rejected multi-byte padding as malformed scalar input. No binary equivalence, checksum validity or redistribution license is assumed.
- [Linux v6.12 sm8350.dtsi](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/arch/arm64/boot/dts/qcom/sm8350.dtsi#L1729-L1743) (37a2aba0d4cae0421c8ddc09d70373836dac8b33, BSD-3-Clause) gives UFS 0xE0 and [SD 0x4A0](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/arch/arm64/boot/dts/qcom/sm8350.dtsi#L2189-L2205), both unmasked. This generic SoC source cannot establish board enablement. The [stock and Aloha inputs](ufs-storage.md) and [MiCode mask evidence](storage-contract.md) supply the independent tree comparison. Each tree has 90 direct apps SMMU tuples, 55 with nonzero masks. No masked tuple adds a candidate for the four IDs.

## Manual firmware trace

All paths here use [Mu-Silicium afbb34fc538b63ded6b767e644f800c55313e854](https://github.com/Project-Silicium/Mu-Silicium/tree/afbb34fc538b63ded6b767e644f800c55313e854). No upstream build or code execution. The board DSC and FDF carry BSD-2-Clause-Patent. Treat files without individual grants as references only.

1. [Platforms/Xiaomi/venusPkg](https://github.com/Project-Silicium/Mu-Silicium/tree/afbb34fc538b63ded6b767e644f800c55313e854/Platforms/Xiaomi/venusPkg) venus.dsc (b5d25f131bd556a6fbdb9accb91b05e19440a376) and venus.fdf (d1ed98d0aee35853767ca408761cc72ca31fdbd8) reference venus/AcpiTables.inf. Its list contains DSDT, SSDT, APIC, FACP and GTDT. A case-insensitive IORT text search also found no explicit match in the FDF, its Include/{APRIORI,DXE,RAW}.inc files, Silicon/Qualcomm/QcomPkg/Extra.fdf.inc or Silicon/Silicium/SiliciumPkg/{Extra,Common}.fdf.inc. This cannot exclude indirect, opaque or runtime sources.
2. Under Silicon/Silicium/SiliciumPkg, SiliciumPkg.dsc.inc (12becd6aa7822be4c973770b1e65762d64c84586) lists a boot manager and a null ACPI updater. [BootManager.c](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Silicon/Silicium/SiliciumPkg/Library/BootManagerLib/BootManager.c#L230-L244) (077ebd928680dc08395578b7ef01aeb4f49c6d73) calls UpdateAcpiTables. Under Silicon/Qualcomm/LahainaPkg, LahainaPkg.dsc.inc (fcb5d3dcc997c489648f407b013dd99fcb23a989) names a SoC implementation. Its [AcpiTableUpdate.c](https://github.com/Project-Silicium/Mu-Silicium/blob/afbb34fc538b63ded6b767e644f800c55313e854/Silicon/Qualcomm/LahainaPkg/Library/AcpiTableUpdateLib/AcpiTableUpdate.c#L26-L120) (11df08174b20fb8a7c4babd2bb9901d6161f1ba8) requests STOR 1 but can return on DSDT or protocol lookup errors. This does not identify an installed IORT. Require an authorized exact build report with resolved libraries, final installed tables and platform DMA ownership evidence before any binding decision.

## Reproduce

Use Python 3.12.16, GCC 14.2.0, LLVM/LLD 19.1.7 and QEMU user 10.0.13 from a trusted Linux x64 checkout. For the optional second run use the existing sample directory with venus-android.dtb, the three pinned merged trees m0.dtb through m2.dtb and a separate directory containing the five original text files named venus.dsc, venus.fdf, AcpiTables.inf, IORT.dsl and sm8350.dtsi. All upstream material stays private.

```sh
python3 -B -m validation.routes.replay
python3 -B -m validation.routes.replay --private "$samples" "$merged" "$texts"
```

The [helper](../../validation/routes/audit.h) consumes detached host-order observations after the caller establishes the SMMU scope and component labels. Require all four distinct component/input keys, zero counts and flags, reference 48 and four distinct 16-bit outputs. Reject other shapes with -1. For 1–128 tuples, count matches per key using [masked matching](../../tools/storage.c). Each nibble records 0 for none, 1 for UFS, 2 for SD, 3 for another client or 4 for multiple tuples even with the same label. Read from the least significant nibble in table order. The results 0x0012 and 0x0210 differ even though both output sets match. No completeness, status, enablement or provider identity can be inferred from these arrays alone.

The test first failed compilation without audit.h. The independent Python oracle sorts by key and compares individual unmasked bits. Public cases cover every permutation of four outputs crossed with every row order, invalid fields, duplicate mappings, ambiguous tuples and seed 148 random inputs. The private run adds two profiles for each of four trees. Sanitized Linux x64 and QEMU Linux ARM64 passed 1,438 public and 1,446 combined cases plus pointer and count checks. Both killed 14 mutants with expected codes and passed after restoration. The Windows-target COFF exposes venus_route_hits and still requires venus_mask_match. No WDK link, Windows execution or physical test.

SHA-256 receipts

```text
57881ecc8da118451969c807213f3149b5c82654490bd6e873d8735218b4234f  audit.c
8eb9d3108a8694e32ecc1ac5401977e94ab2ef81adf18a88f7b431178a21e064  audit.h
668ac78ef9fbf2842aa10745904c100e9fbb0c74d2f3423f78efb0008fe3437b  replay.py
3817e73e1f50b123bc78f83ac669cf235e92425035c1130f5de345bec844175f  test_audit.c
ef1bf10d276b3320b9d33d188477fc70766e7be18f08f9a8fd23c276606056fb  public cases
802d21710e9b5af5529e40209aebdba193e8a67e9e2edb3af441d12077e81548  combined cases
de4f8f2c4b6889eba79a06d0dc99f29f03576fd8c91b31dc4cad4c507e47a1ba  public ARM64 Linux ELF
aece54f263f03686974be750cd89662f5ed99859177aec996a811a19907fda0b  combined ARM64 Linux ELF
c33e314be44384a0e712944867e05d8f7e3c7b986510e57505d264ee6ffa4c20  ARM64 COFF
38b523026c6efab9608b3d69f7afd24c51a5924315b13684de9967747b6ebd90  public stdout
4c243a2e418302e4e330aee9d02a49f358e3de8da80af78dfd7846d9ad172076  combined stdout
```
