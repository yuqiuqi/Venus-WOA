# A06 and audio | ActiveBoth wake declaration

**Keep the AUCD wake binding unresolved.** Pin 320 has a specific meaning in this reference ACPI namespace. Microsoft defines the GPIO controller's function 1 package as a list of controller-relative ActiveBoth pins with a logic-high asserted state. The shared reference DSDT includes 320 in that package. No direct physical Linux GPIO assignment follows.

## Evidence chain

The [checker](../../contracts/polarity/replay.py) matches the GPIO controller UUID and ordered disassembly markers for the Arg2 selector, function 0 support byte 3 and function 1 singleton package 0x0140. It checks the [raw reference projection](gpio-domain.md) for one interrupt tuple on pin 320. The GIO0 edge ActiveBoth declarations name pins 92, 112 and 320. Only 320 appears in the override. Applying the documented default to the other two gives a low assertion convention for this comparison. The checker does not evaluate methods, infer hardware levels or establish emulation mode.

Under ADSP, ADCM and AUCD the direct AUCD status method contains a return of 0x0F. The resource method describes exclusive wake capability, Edge, ActiveBoth and PullDown for GIO0 pin 320. Pull direction alone cannot determine asserted polarity. A status literal cannot establish Windows enumeration. See the [audio dependencies](audio-radio.md) and [GPIO numbering boundary](gpio-domain.md).

| AUCD I/O declaration | Separate observation in all four DT inputs |
| --- | --- |
| 106 | Camera sensor 3 and EEPROM 3 each reference active and suspend reset groups using GPIO 106. Both children have local status ok. |
| 97 and 98 | The disabled PCIe controller at 0x1C08000 references PERST and CLKREQ groups using those numbers. |
| 178 and 179 | No DT assignment inferred by this check. |

These are numeric comparisons across different resource descriptions. They cannot establish contention, active pin states, identical controllers or which endpoint should own a line. The DT check resolves the specified consumer phandles and verifies group pin and function strings. It makes no claim that the named consumers are exhaustive.

## Original helper

The input is already decoded for one controller, one known ActiveBoth pin and the Microsoft GPIO UUID. The caller supplies revision, function bitmap, pin, an array of unsigned 64-bit package integers and its actual count. No pointer validation beyond null handling is possible. Only revision zero and bitmap 3 are accepted in this local profile. The 255-entry limit is a local bound. An empty package is allowed, duplicates are idempotent and the example's 0xFFFF sentinel is ignored. The full list is checked even after a match. Values above 0xFFFF, query pins at or above 0xFFFF, oversized lists and missing nonempty arrays yield -1. Results 1 and 0 respectively mean listed and unlisted. They never authorize a GPIO operation.

## Reproduction and provenance

Use the [Linux toolchain](arm64-layout.md) and `python3 -B -m contracts.polarity.replay`. Append `--private SAMPLES MERGED DOCS` for the [verified sample inputs](platform-profile.md), iASL 20250404 and a private DOCS directory containing the unmodified Microsoft text below by basename. One JSON line precedes the synthetic output. The 22 private rejection cases change the controller package alone, five text patterns and four DT facts in each tree.

Microsoft, [GPIO Controller Device-Specific Method](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/gpio-controller-device-specific-method---dsm-.md), Git blob 87f63713b74c3d1ff6a46122590e4785172190bd, [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE). The discussion summarizes the documentation. No upstream examples, binaries or tables are included.

The initial test-only link lacked venus_active_both. The skip-first mutant initially failed on an invalid first element before the intended single-item case. Moving a one-item match ahead of that check isolated the failure. The synthetic oracle covers 65,535 query values with six list lengths each, all byte masks and explicit width, count and late-invalid boundaries. All 13 mutants failed as expected on sanitized Linux x64 and QEMU AArch64 user mode. Restored originals passed. Windows-target freestanding ARM64 COFF defines one external helper without undefined symbols. No WDK, Windows execution or board gate advanced.

| Input or output | SHA-256 |
| --- | --- |
| polarity.c | 9c55df2d720e9346c7eb7937de68efd25aa6b63d7b4e0fe6348eea90646d67b0 |
| matrix.c | 8f8936bbba51b3318b228e1b2c9c1347e17dbe8f9c031fa6db144635695da2ba |
| replay.py | f44114dff0af16e75b5c92e42247b10d2ef4f9cf996a6bd1a2be3e5891ac17b9 |
| Public stdout | 51ac3e3ba2d62342ebe45d7deabdbb8b5f36ee0d9fc620c42a95e40586ed6876 |
| Private stdout | 2e16b16b5c1d702390bcf13bc9f19edd83291a01a8b7de56e877ce915a7e6869 |
| Linux ARM64 ELF | 843a729582ca1baa0c02fbbfa89dc8ef06c74652af97f409e2f9aeee15b3aca6 |
| ARM64 COFF | 17284e9a52503b927dcd42e739e61dba57c74a01bc1bad20079295c01ef7957d |
