# A02 | CPU frequency domains and EPSS comparison

The second Venus frequency-domain argument stays at four even for CPU 7, the only processor in domain 2. The [MiCode driver](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/cpufreq/qcom-cpufreq-hw.c#L397-L443) uses it as a comparison value when marking boost rows. Counting the processors in a domain would produce different results.

## Source trace

* MiCode lines 469–475 and 597–608 use the first argument to group CPUs and pass both arguments to resource initialization. Lines 480–525 and 546–548 select memory and interrupt resources by index and pass the second argument as max_cores. Lines 413–439 compare frequency lookup table bits 18 through 16 with that value before testing for an end marker. The source has SPDX GPL-2.0, blob `6da7a797b41e61f5be451c84128299195ac02a70`.
* The [generic SM8350 tree](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/arch/arm64/boot/dts/qcom/sm8350.dtsi#L3698-L3716) has a one-argument binding and a different compatible string. The [upstream driver](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/cpufreq/qcom-cpufreq-hw.c#L240-L291) uses a turbo indicator of one and additional frequency and operating-point checks. Its final boost decisions cannot be inferred from this field alone. The tree is BSD-3-Clause, blob `fc4ce9d4977e811c993291a3b5c8ed477b69c75e`. The driver has SPDX GPL-2.0, blob `8422704a3b10fcbea8df7e3f725d675724101a42`. Only interface facts were used. No external source or board binary is bundled.

The [four pinned board trees](video.md) use qcom,cpufreq-hw-epss with two arguments. Their domain indices, base addresses, 4 KiB spans and GIC SPI numbers agree with the generic source. All three interrupts are level high.

| CPU IDs | Index | Base | Relative SPI |
| --- | --- | --- | --- |
| 0–3 | 0 | 0x18591000 | 30 |
| 4–6 | 1 | 0x18592000 | 31 |
| 7 | 2 | 0x18593000 | 19 |

The [earlier topology audit](cpu-platform.md) relates ACPI UIDs to affinities. This replay separately checks the eight CPU declarations in the reference DSDT and looks for PEP0 (QCOM1A17), the CTPM topology marker with value eight and PGDS returning a DCVS name initialized to zero. No literal _CPC appeared in the comment-stripped disassembly. These textual checks establish neither installed tables nor Windows performance policy. This replay does not recheck MADT or execute AML. Windows binding still needs installed resources, PEP ownership, validated operating points, thermal constraints and runtime evidence.

## Offline contract

The [C comparator](../../platform_checks/epss/epss.c) accepts a readable synthetic 40-byte record of ten big-endian cells. Concatenate the CPU reg pair, frequency provider handle and two arguments, indexed memory pair and indexed interrupt triple. Supply the CPU UID, independently resolved provider handle and synthetic 32-bit lookup word separately. The caller must establish the controller profile and GIC parent. A mismatch returns -1. For a matching record the result is one when the three-bit field differs from four and zero otherwise. It ignores the remaining bits. This models one source predicate only. No result identifies a valid row, usable frequency or safe setting.

Use the [pinned environment](aggregate.md) from the checkout root. Run `python3 -B -m platform_checks.epss.replay`. Add `--private SAMPLES MERGED SOURCE` with the [same directories as IPCC](ipcc.md) to compare the four trees, DSDT and upstream DTS using pinned inputs. The private phase rejects 46 altered records per tree plus four DSDT and four DTS alterations, 192 total. Its Python checks and the synthetic C matrix run separately.

The first compile failed on the absent helper. The [matrix](../../platform_checks/epss/matrix.c) covers all eight UIDs, every single-bit change to each canonical record, all eight field values with two surrounding bit patterns, handle and length guards. An added mutant allowing UID 8 survived the original host matrix. Its mismatched affinity had hidden the weakened UID check. A new case keeps the last domain resources and supplies affinity 0x800 for UID 8. With that fix, Linux x64 GCC with sanitizers and QEMU Linux AArch64 user mode each caught all 20 mutations and passed after restoration. The freestanding Windows-target object has one external definition and no unresolved symbols. No WDK link or hardware operation occurred.

| Artifact | SHA-256 |
| --- | --- |
| epss.c | `585988e1586728a6c363c733e0995e497978a34ef6a1760d1c3940aa02081bb6` |
| Linux ARM64 ELF | `fc74fbe79effcda4fac5332792c56cc2d19b068fd5f3761abae47972fecaaf77` |
| Windows-target ARM64 COFF | `1c64b793f9f8c8856fbc73bb64f8cd7170454a9669151f07018e3bb13fb10a9e` |
| Public stdout | `d76332869c39340e8f7ee12943a7f397280cb3ad04155e64bef75582e6b838ba` |
| Private stdout | `ca1c29190800c90e55494f3f25d06f6dc70bcd3ed28dc7708d1069cd5eb61d80` |
