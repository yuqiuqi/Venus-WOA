# A11 | Detached Windows ACPI V1 support response

The [first-interrupt check](first.md) uses PM01's reference GPIO controller support byte 3. This experiment checks how that byte could reach a Windows consumer through a successful V1 output containing a single buffer argument. It accepts detached observations only. No requests, firmware methods, memory mappings or driver operations are performed.

## Provenance

Microsoft's [ACPI header in WDK metadata](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/acpiioct.h) has blob ID 0ab0cadac64fb867c19a9c3d972b939e980d6f2c. Lines 124–132, 147–154, 243–244, 457 and 497–501 establish the V1 widths, minimum argument storage, signature and type facts used here. The [license disclaimer](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/LICENSE) preserves the original header terms. No Microsoft header was imported, built or redistributed.

MicrosoftDocs/windows-driver-docs-ddi [documentation license](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/LICENSE) is CC BY 4.0. The following pages supply independent descriptions. This report and the code are original.

| Source | Git blob | Scope |
| --- | --- | --- |
| [Completion](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/acpiioct/ni-acpiioct-ioctl_acpi_eval_method.md#L118-L120) | 83167bf7b9cd73cdbfba1d0e5978f2c40403e277 | Success and returned byte count |
| [Output](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/acpiioct/ns-acpiioct-_acpi_eval_output_buffer_v1.md) | ee48e10b6d57bd16aee210823e6658af4f3ec11c | Length and argument count |
| [Argument](https://github.com/MicrosoftDocs/windows-driver-docs-ddi/blob/7515063cea4c9e98db6a92986c5b4ddb0463fd16/wdk-ddi-src/content/acpiioct/ns-acpiioct-_acpi_method_argument_v1.md) | c4d45ea525c8e73d9d090c6c1190be0db2937ece | Buffer data and byte length |

## Bounded comparison

A caller must establish PM01 identity, the GPIO controller UUID, revision zero, function zero, V1 completion provenance and the readable extent of a stable copy. Identical bytes from another controller cannot prove identity. The [parser](../../platform_checks/mask/mask.c) requires status zero, 64-bit Information exactly 20 and capacity at least 20 before accessing the copy. These strict local constraints exclude other legitimate output shapes.

| Offset | Width | Expected |
| ---: | ---: | --- |
| 0 | 4 | V1 signature bytes 41 65 6F 42 in hex |
| 4 | 4 | Total length 20 |
| 8 | 4 | One argument |
| 12 | 2 | Buffer type 2 |
| 14 | 2 | Data length 1 |
| 16 | 1 | Reference byte 3 |
| 17 | 3 | Unused union storage, ignored |

Fields are little-endian. A rejected completion or shape returns −1. A different support byte returns 0. Agreement returns 1. Even agreement cannot establish a function 1 package, actual asserted polarity or eligibility to issue a request. This parser has no V2 or nested-package path.

## Reverse review

Run `python3 -B -m platform_checks.mask.replay` with Python 3, GCC 14.2.0, LLVM/Clang and LLD 19.1.7 and QEMU user 10.0.13 on Linux x64. Add `--private SAMPLES` with the previous DSDT input and iASL 20250404 to repeat the PM01 projection and reject four altered disassemblies.

The first build failed without the helper. The [layout probe](../../platform_checks/mask/layout.c) uses compiler C types only. Compile-time offsets and the extracted COFF data section agree with the Python-packed positive fixture. The 1,018 cases (1,017 distinct) include every possible byte with two padding patterns, each one-bit change to the 16-byte prefix, short capacities, pending and error completions, and upper bits set on Information. The [matrix](../../platform_checks/mask/matrix.c) also exercises a null pointer and offset buffer. Sanitized x64 and QEMU AArch64 each killed 18 mutants and passed after restoration.

The Windows-target parser object has one external definition and no undefined symbols. The probe verifies one compiler layout hypothesis. A supported WDK build must independently check the installed V1 types and constants. Actual completion status, Information, byte layout, provider and method context still require separately authorized observations. No Windows execution, driver link, installation or physical acceptance is claimed.

| Evidence | SHA-256 |
| --- | --- |
| layout.c | `3e11d38029fa5ae271ed190e9478d4208e366e6a955b4eaa38895c5813294445` |
| layout.obj | `bd387d67b718e89865028b82882866d51fe153a38b2558ad2d85d27b01139820` |
| mask.c | `8c27d7083663d9f02aba3684863a895eee455c64846d2f29e9aacdf7516516fe` |
| matrix.c | `4de6b32d511042aacd594c2e7b11114cd0af3fd14776dc40f0ec9f6275af129e` |
| oracle | `40e6be18ee242f0eb3262c589e1bf1006e3ef4b7843e522ef11baa69cdab11fc` |
| ELF | `e95b1866176e37b3b2c1d74224e0980007e41a4c6f75d25a171b35ff49ad6535` |
| COFF | `ff1232e63b2a299076480a3f49db7fb02d977588bee91fbdfad0a286a67d8b10` |
| Public stdout | `fa6d97ca29b9f68540aeef85d0d9d88f205307842f11f8b0807f8c24f5673364` |
| Private stdout | `e643a4d66803a8a1aafdf01d528e8e4a18b855775bf73bb743f55c088d5066ae` |
