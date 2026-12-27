# A09 | DSP reservation identity

**The generic SM8350 sensor reservation lies entirely within the Venus audio DSP reservation.** Even though both layouts fit the same outer UEFI range, the internal assignments disagree. Do not import the generic layout into a Windows binding.

The [earlier DDR audit](ddr.md) checks the union of fixed reservations. This comparison follows each processor's memory-region reference and keeps its owner label. The Android reference and the three merged stock trees agree. Both serial-output branches of the pinned [Venus memory map](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c#L26) declare PIL Reserved from 0x85200000 to 0x9B800000 exclusive. This descriptor cannot establish how the loader partitions the range.

| Owner | Venus base | Venus MiB | Generic base | Generic MiB | Generic span projected onto Venus |
| --- | --- | ---: | --- | ---: | --- |
| ADSP | 0x86100000 | 57 | 0x86100000 | 33 | 33 MiB inside ADSP |
| SLPI | 0x89A00000 | 47 | 0x88200000 | 21 | 21 MiB inside ADSP |
| CDSP | 0x8C900000 | 30 | 0x89700000 | 30 | 3 MiB inside ADSP and 27 MiB inside SLPI |

The CDSP lengths agree while the spans are disjoint. ADSP shares a starting address but differs in length. These are cross-description intersections, not evidence of a live collision.

## Evidence and limits

The [Linux v6.18 SM8350 include](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L475-L488) declares three no-map regions. The corresponding remoteproc nodes at lines 1883, 2261 and 2503 are disabled in that include. Each references its own region. The board trees use qcom,pil-tz-generic nodes with firmware names adsp, slpi and cdsp. The matching loader paths are fixed by the [replay](../../platform_checks/dsp/replay.py).

The following manually inspected GPL-2.0-only sources explain why the references matter. No loader runs in this test.

- [MiCode subsystem driver](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/subsys-pil-tz.c#L1369-L1423) reads the firmware name and initializes the descriptor. Its generic match is at line 1595.
- [MiCode peripheral loader](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/peripheral-loader.c#L756-L764) has a path resolving memory-region index zero and converting the referenced address to a resource.
- [Linux PAS driver](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/remoteproc/qcom_q6v5_pas.c#L553-L562) looks up the first reserved region. Lines 1512–1514 list the three SM8350 matches.

The generic include declares BSD-3-Clause. The [memory map audit](ddr.md) records Aloha provenance. Only original analysis, tests and interface facts are included. Windows still needs an authorized installed reservation inventory, actual subsystem loader and firmware contracts, DMA ownership and independent protection evidence. A matching layout cannot confer permission to access memory or load firmware.

## Offline comparison

Supply the [C comparator](../../platform_checks/dsp/dsp.c) with exactly 48 readable bytes. These are three concatenated reg properties in ADSP, SLPI, CDSP order. Each contains a big-endian 64-bit base and 64-bit byte count. The caller must first resolve identities, cell widths and address translation. The private replay checks those prerequisites for the selected board inputs. Arbitrary input is never dereferenced as an address.

A malformed size, null buffer, empty interval, overlapping pair or span outside the outer descriptor returns -1. For other inputs, use zero-based owner indices in the order above.

| Bit | Meaning |
| --- | --- |
| 3i + j | Input owner i intersects board owner j |
| 9 + i | Input owner i exactly matches board owner i |
| 12 + i | Input owner i extends beyond the union of the three contiguous board reservations |

The board mask is 0xF11. The generic mask is 0x0C9. The independent oracle splits the address space at every endpoint and counts bytes within each resulting segment. It verifies the overlap table and both masks before generating the [test cases](../../platform_checks/dsp/matrix.c).

## Reproduce

Use the [Linux x64 toolchain](aggregate.md). Run `python3 -B -m platform_checks.dsp.replay`. Append `--private SAMPLES MERGED FIRMWARE LINUX` with the first three [DDR inputs](ddr.md) and the trusted directory containing [sm8350.dtsi](adreno.md) at Git blob `fc4ce9d4977e811c993291a3b5c8ed477b69c75e`. Only private mode verifies source and board declarations. It rejects one outer reservation change, four altered generic source observations and eight changes per owner per tree, 101 total.

The first replay stopped at the missing comparator. The final matrix covers 1,023 labeled layouts plus length and null guards. Linux x64 GCC with sanitizers and QEMU AArch64 user mode each caught all 20 disposable mutations, including truncation, skipped nonadjacent intersections, reversed indices and off-by-one errors. Restored runs passed and reproduced the ARM64 ELF. The Windows-target object has one external definition and no undefined symbols. No WDK link, Windows execution or physical validation occurred.

| Artifact | SHA-256 |
| --- | --- |
| dsp.c | `681107bfda739bcdf49f6cd71e38be75ca7d03e22168bc86851f2236180e22d5` |
| Linux ARM64 ELF | `4c33385eeb44dad37005e7de83a77e580dfd603711bda5bd0637fb0c5a6723c2` |
| Windows-target ARM64 COFF | `8b46a1a2f1bbb4f5b3eaafcd875589ece8e52cd6af06f9bb896a987434ec96d6` |
| Public stdout | `10558fb079d4de2354c65d1bfa72fc9afe0d4e318f96a5db7e0c986b8aec5c15` |
| Private stdout | `f622504513dacb375f3ee9596e463c7286461c20df4d2ddb8fe0536e24c08f04` |
