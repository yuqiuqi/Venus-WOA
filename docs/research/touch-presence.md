# V04 | The reference touchscreen reports absent

**Keep the Windows touch binding blocked.** The pinned TSC5 device has an explicit zero status. It also has a power package whose labels cannot be reconciled with the Venus SPI endpoint by comparing numeric constraints alone. A GPIO match or a successful [HID rehearsal](touch-lifecycle.md) cannot resolve either issue.

## Three independent checks

1. The [Aloha DSDT](ufs-storage.md) shared by Venus and haydn has Git blob e7c630f0f708d5905a49ab98d46fd7ce0f438fc0 and SHA-256 e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266. The [checker](../../platform_checks/tsc.py) verifies the input before disassembly. At byte 95253 the Device package has a two-byte length of 435 including the length field. Its exclusive end is 95690. The final nine bytes encode a zero-argument _STA returning Zero. The fixed-offset test checks the header and suffix only. Separately, ACPICA iASL 20250404 resolves the complete TSC5 block, including that method. [ACPI 6.5 §20.2.4](https://uefi.org/specs/ACPI/6.5/20_AML_Specification.html) defines package lengths. [§6.3.7](https://uefi.org/specs/ACPI/6.5/06_Device_Configuration.html) assigns status bits 0, 1 and 3 to presence, enablement and functioning. All three are clear. This is a static table observation. The [installed namespace](boot-trace.md) remains unknown.
2. I2C5 at 0x990000 lists GSI 637. In the Aloha Android reference and three stock OS2.0.6.0.UKBCNXM overlay 27 products the I2C and SPI nodes there both declare the [corresponding interrupt](usb-irq.md) 605 plus 32 and both are disabled. The [enabled touch engine](finger.md) instead uses 0xa8c000 and interrupt 356 plus 32. The two windows span the same number of bytes. They are distinct.
3. In the reference DSDT the LPXC package names TSC5 and contains LDO3_C and LDO8_C labels. The checker pins the normalized package and the two device bodies. The four device trees resolve the following references by consumer name and phandle. The L2 and L8 providers have identical minimum and maximum constraints but distinct phandles. No PEP label translation, electrical equivalence or power sequencing is assumed.

| SPI child name source | Consumer | Resolved DT provider |
| --- | --- | --- |
| fts,pwr-reg-name | avdd | touch_avddsource_vreg, fixed regulator with GPIO reference to TLMM 132 |
| fts,bus-reg-name | vdd | pm8350c_l2 |
| fts,avddold-name | avddold | pm8350c_l3, conditional name lookup below |

## Build field versus major version

MiCode/Xiaomi_Kernel_OpenSource revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 supplies the following source facts. These are manually traced declarations. The checker models the branch on synthetic integers only. It never reads hardware identity or accesses shared memory.

* [fts.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c) blob 7c663641656452300a3d153f7a502536c3038754, GPL v2 notice. The [parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7184-L7217) reads the two ordinary names. With CONFIG_QGKI_SYSTEM defined, it consults [fts_judge_hwid](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7144-L7166) for the third. The function compares the first five product characters with venus. Its local major variable comes from get_hw_version_build. On the assumed matching branch it allows the read only for build 0 or 1. Without that conditional compilation guard the name read is unconditional at that point. [Regulator acquisition](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L6681-L6713) checks the names. Reading a property does not establish that a supply is used.
* [hwid.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/misc/hwid.c#L37-L71) blob a6b07a9a1d656f13093c762df7171a8e0595ae32, GPL-2.0, separates the getters. [hwid.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/hwid.h#L11-L18) blob 718de6efd107bcee5449284c4f5e0547e82dc8ee has no individual license header. See the kernel [COPYING](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/COPYING). The build uses bits 16 through 19. The wider major field includes country bits too. For synthetic 0x00110000 the build is 1 while the wider field is 17. Using the latter reverses the conditional result. A fallback value cannot prove an actual revision.
* [Regulator core](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/regulator/core.c#L412-L425) blob 8836b5fdc41553f4076a66e33f7dfbfb8cdba5f4 supplies the direct name-to-supply lookup. [Fixed regulator](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/regulator/fixed.c#L250-L292) blob 46d4dac9d0f84a55cb452076304c90a732a36df6 identifies the compatible and optional GPIO path. Both are GPL-2.0-or-later. Only original checks and factual references are included. No upstream code, AML or firmware is shipped.

The production configuration, actual product and revision evidence, authorized wiring and PEP mapping, installed ACPI status and verified SPI controller binding are still required. Do not enable TSC5 or select rails from this comparison.

## Replay

On Linux x64 with Python 3.12.16 run `python3 -B -m unittest platform_checks.check_tsc > public.log`. The initial test stopped at the missing module. Four tests now pass, including every bit in the synthetic device header and method suffix, truncations, ambiguous providers and 384 build-field projections. Eight disposable mutants were killed, zero survived. Original bytes were verified after restoration.

With trusted private [inputs](panel-budget.md) and iASL run `python3 -B -m platform_checks.tsc SAMPLES MERGED > private.log`. SAMPLES contains venus-dsdt.aml and venus-android.dtb and MERGED contains m0.dtb through m2.dtb. In each decoded tree the checker rejects five isolated substitutions including the equal-constraint L8 provider, an incorrect fixed provider, the reset GPIO in place of the provider GPIO, a changed I2C status and the other engine's interrupt. The pinned files stay unchanged. This is a host-only audit with no AML execution, driver build, Windows run or physical acceptance.

| File | SHA-256 |
| --- | --- |
| platform_checks/tsc.py | 58843296a3db644d173a52ffb5ffe5d64d7c4696a74518b11419213cdca14ebe |
| platform_checks/check_tsc.py | ca6dfd3ae121608b11493cfb49231f72c8df3f02359686be54276f79a03cceeb |
| public.log | 6024f1f975578c50e60976522a8e4d4308e1c8f2814a2ddca1c1a3e631a5f65c |
| private.log | 6de34f96685f9128afdd37e6fbc7ac2466c35dddab8ba3ac96125f16b7b61f64 |
