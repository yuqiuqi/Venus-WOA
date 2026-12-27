# A06, V01 and U04 | Repeated GPIO declarations

**Keep line 38 unresolved across the display and the USB-C switch.** The two references share a controller path, source index and number but disagree on sharing and pull configuration. Only the switch entry carries a vendor byte. A key match is insufficient to combine descriptors or assign ownership.

## What repeats in the reference DSDT

The [domain audit](gpio-domain.md) found 63 GIO0 occurrences. Among the 30 with pin numbers below 204, grouping by source index and pin yields just two repeated keys. Both use index zero. The cutoff comes from the Linux reference and cannot define the Windows namespace.

| Pin | AML offset | Device | Description | Local status evidence |
| --- | --- | --- | --- | --- |
| 38 | 46942 | GPU0 | Exclusive I/O, PullUp, no vendor payload | _STA returns 0x0F |
| 38 | 85776 | CFSA | Shared I/O, PullNone, vendor byte 1 | No _STA in this device block |
| 92 | 712 | SDC2 | Shared Edge ActiveBoth interrupt, PullUp, debounce field 5000 | _STA returns zero |
| 92 | 747 | SDC2 | Shared I/O, PullUp, no vendor payload | Same block |

Offsets count bytes from the table start. The [GPU0 label pairing](video.md) suggests panel reset. The [switch audit](accessory.md) identifies FSA04480. Line 92 has two kinds of connection in one device with a zero status literal. Treating every repetition as two active devices would therefore misclassify this reference. The shared Venus/Haydn DSDT cannot establish an installed allocation, the meaning of the vendor byte, simultaneous requests, a physical short or a translation to TLMM. The controller-specific vendor contract, installed resource descriptors and device status remain necessary before binding.

## Comparator

The [passive helper](../../contracts/pair/pair.c) calls the existing [GPIO domain helper](../../contracts/gpio/gpio.c) on two readable spans. It accepts only the domain helper's ordinary numeric class, source index zero and a narrow set of field combinations. It excludes reserved pins 52–59, special pin 203 and numbers above 203. It accepts I/O flags 0 or 8, pin configuration 1 or 3 and zero debounce, or interrupt flags 13, pin configuration 1 and debounce 5000. Both require zero drive strength. The prior helper checks controller identity, field layout and the optional one-byte I/O vendor value. This is a comparison profile, with no general ACPI validity or GPIO arbitration claim.

Return −1 rejects an unsupported input. Zero means different numbers. For the same number the helper combines these flags.

| Flag | Meaning |
| --- | --- |
| 1 | Repeated key |
| 2 | Connection kinds differ |
| 4 | At least one exclusive declaration |
| 8 | Pull configurations differ |
| 16 | Vendor data present on at least one side |
| 32 | Sharing bits differ |

The line 38 pair yields 61 and the line 92 pair yields 3. Neither result permits GPIO access.

## Replay

Run `python3 -B -m contracts.pair.replay` using the [Linux toolchain](accessory.md). Append `--private SAMPLES SOURCE` for the pinned venus-dsdt.aml and two source texts from [MiCode 7db0abb](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/acpi/acpica). The [replay](../../contracts/pair/replay.py) verifies the blob IDs. amlresrc.h lines 274–292 define field order. rsserial.c lines 34–64 identify sharing at bit 3 and distinguish interrupt fields from I/O restrictions. Both declare BSD-3-Clause OR GPL-2.0. Only original logic and observations are distributed.

Private checks compare four raw slices to separate encodings, confirm the device scopes with iASL 20250404 and reject 28 raw field changes and four disassembly changes. The board AML is never evaluated.

The initial fixture inventory caught a duplicate malformed case at pin 294. Substituting a distinct high-byte change restored the expected count. The replay then stopped at the absent helper. After implementation a Python tuple oracle agreed with the C result on 5,625 ordered pairs, plus separate truncation and pointer checks. Linux x64 GCC 14.2.0 with undefined behavior, bounds and object-size checks and QEMU user AArch64 10.0.13 with Clang/LLD 19.1.7 killed all 12 mutants per target. The original guest hash reproduced after restoration.

The private temporary link test checks COFF machine and symbols, requires the exact missing-domain error with no image when the dependency is omitted, then includes both objects. The ARM64 PE32+ DLL has no entry point, imports or non-export directories and exports only venus_gpio_pair. It is never loaded or shipped. This two-object check leaves the [larger link diagnostic](suite.md), native WDK, Windows execution and physical gates unchanged.

| File | SHA-256 |
| --- | --- |
| pair.c | `61e56c4d6a2e722046fd0e94075f71fdd38ca20227c9700a38c1ca8bf4f169ce` |
| Linux ARM64 test ELF | `2f77d34e232db6cdcad45491bdbb10410aba392de26800ce10d38456265c8b1b` |
| gpio.obj | `d646a1989f73dd53fb76042a5b83f34f3530fc5aa3e0cc4721a3d9ab65654152` |
| pair.obj | `f8aeb16e658f186eeb51cc52eadfe26798fbc328ec1cc7c4787b246729861d30` |
| Temporary link image | `84473283364b20927a5899caa89394063e55d54e43946e24b917585c97e4070f` |
