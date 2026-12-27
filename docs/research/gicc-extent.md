# A02, A05 and A10 | Where an interrupt field ends

**Do not take the eight TRBE interrupt labels in this disassembly as interrupt assignments.** Each starts at the first byte of the next record. Also keep the low-power timer question open. Two SM8350 references with overlapping provenance make different wake declarations.

## Provenance

The [Mu-Silicium Venus package](touch-pump.md#independent-search-for-a-working-touch-binding) references an [ACPI inventory](https://github.com/Project-Silicium/Silicium-ACPI/blob/5c65aab91a82952b5556adc38733096f120ac35e/Platforms/Xiaomi/venus/AcpiTables.inf) listing Lahaina APIC, FACP and GTDT. Its DSDT blob matches Aloha. The following separate [Lahaina disassembly texts](https://github.com/Project-Silicium/Silicium-ACPI/tree/5c65aab91a82952b5556adc38733096f120ac35e/Silicon/Qualcomm/Lahaina/Decompiled) are leads only. They are outside the INF list. No grant to redistribute them is assumed. The checker verifies the Git identities of the text inputs. It does not establish that any text is an exact disassembly of a packaged binary. No firmware or upstream code is included.

| Text | Git blob | Selected evidence |
|---|---|---|
| APIC.dsl | b91ff911e8932a353c4ddc72c34bb943f859a99b | Declared 749 bytes, revision 5, checksum warning in the text |
| FACP.dsl | eb7829cdc7ce47da6a8ed80e39a74153321bd01b | ARM flags 1, consistent with the prior PSCI SMC declaration |
| GTDT.dsl | a62714642108fdd584db389de25b4201ce0a4111 | Four architectural interrupt numbers 29, 30, 27, 26 with flags 4 |

The pinned [8350 built-in reference](https://github.com/WOA-Project/acpi_oem_qcom_common/tree/2e6dfa48ab8a9ead363f46a8988611193403eeaa/8350/builtin), [processor comparison](cpu-platform.md) and [timer comparison](timer-contract.md) use different evidence. The project records 82-byte CPU entries, a 24-byte distributor and architectural flags zero there. The Silicium text agrees on processor UIDs 0 through 7 and MPIDR values of 256 times UID. It declares a 25-byte distributor, outside the existing profile. The [ACPI 6.5 distributor](https://uefi.org/specs/ACPI/6.5/05_ACPI_Software_Programming_Model.html) specifies 24 bytes. Never shift the following entries to force a match.

[ACPI 6.4 Table 5.36](https://uefi.org/specs/ACPI/6.4_A/05_ACPI_Software_Programming_Model.html) defines an 80-byte GICC. [ACPI 6.5 Table 5.36](https://uefi.org/specs/ACPI/6.5/05_ACPI_Software_Programming_Model.html) defines 82 bytes and introduces a two-byte TRBE field at offset 80. In the pinned text attributed to disassembler 20230628 the first CPU starts at 44. Each length is 80. The apparent fields at decimal offsets 124, 204, 284, 364, 444, 524, 604 and 684 therefore start outside their claimed records. The first seven values equal 0x500B, exactly the little-endian interpretation of type 11 and length 80. The last equals 0x190C, type 12 and length 25. No TRBE assignment follows. Missing bytes cannot establish absence of a CPU feature.

GTDT flags 4 set architectural bit 2 in all four positions, unlike the built-in reference. Both preserve the mismatch between EL2 interrupt 26 and the [stock DT comparison](timer-contract.md) at 28. No wake guarantee, polarity or interrupt setting follows from selecting either source. No installed namespace, final table checksums, runtime PSCI behavior or independent Venus interrupt observations are available.

## Executable checks

From a trusted Linux x64 checkout with Python 3.12.16, GCC 14.2.0, LLVM/LLD 19.1.7 and QEMU user 10.0.13 run the first command. For the second, place the three unchanged text files above in a separate trusted directory. Use no AML files.

```sh
python3 -B -m validation.gicc.replay
python3 -B -m validation.gicc.replay --private "$texts"
```

The [text check](../../validation/gicc/replay.py) compares selected numeric offsets, widths, labels and values before the raw dump. It reports the overlapping annotations as expected contrary evidence. It never reconstructs the binary. The separate [C helper](../../validation/gicc/extent.c) receives a stable readable span of exactly eight detached synthetic GICC entries, starting with a type byte. Require a trusted caller to establish the boundaries independently. No table header, checksum, flags, affinity, routing, interrupt semantics or other record types are validated. This diagnostic accepts mixed sizes for stress testing only. The existing strict CPU decoder is unchanged.

Return -1 for invalid shape including a duplicate or out-of-range UID, even after finding the target. Return -2 for a target in an 80-byte record. Otherwise return the unsigned raw 16-bit field, including zero. A value alone grants no authority to use it. Never use this helper on live memory.

Initial syntax testing failed without extent.h. The synthetic oracle chooses field presence per UID before constructing records. Sanitized Linux x64 and static Linux ARM64 under QEMU passed 256 length masks × 8 cyclic rotations × 8 targets, the full 16-bit raw value sweep, all truncations of the longest sequence, trailing bytes, invalid lengths, types, IDs, upper UID bytes and null or extreme arguments. All 13 mutants failed with the expected code on both architectures, including checking remaining stream length in place of record length. Restored tests passed. The ARM64 Windows-target object defines only venus_gicc_trbe with no undefined externals. No WDK build, Windows execution or hardware test.

SHA-256 receipts

```text
728da69ee80289e4d358e5f7f514cf5ae5ef593ac3bcea0458d6ce9a64a08512  extent.c
bff5bebcd36774a36fbb5997ee7647310a817ca7fd74bf5420106f0cc9ee6b89  extent.h
e01de7b2bfa0fcaf0ea2c17f1237d63f92e581bde69cb32ef247d661227b447f  replay.py
52e20a6b2a4d1e4c4daaca4dbcabebb28afae5449b006c0f382629156cc7f70b  test_extent.c
8700c7a7aa452658d2cb4cc0d5ca01b8188e59172c83234b17af63f95176aa28  Linux ARM64 ELF
88e876f1429edd5e1e39e3fca928e5e11b55f2fed6042747c09c6e8c8412486f  ARM64 COFF
4f84034e2eed1dd770d1b34369e837af91e78e803d774d0761170dbbdc6c91ba  public stdout
6d4ee4f2a1b6a4816f152fed05285fdcd764d727e55b4aeefe9ce07369d41132  private stdout
```
