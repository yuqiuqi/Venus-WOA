# A06 and P08 | Compare GPIO wake routes with ordered ACPI interrupt slots

**Only interrupt 552 intersects the 79 wake projections.** MiCode and upstream list TLMM line 169 against PDC input 70. All four Venus trees place the start of that range at SPI 520. Applying the [conditional GIC translation](sensor-interrupts.md) adds 32. The shared reference GIO0 has number 552 at zero-based position 5, with shared level attributes. The four earlier copies of 240 describe a separate numerical agreement with the single TLMM summary interrupt SPI 208. Preserve those repeated positions.

This does **not** identify the [audio wake pin](audio-wake.md). Under the [conditional bank layouts](gpio-banks.md), ACPI pin 320 could be in slot 5 or 6. Slot 6 has number 273, absent from the projections. No evidence requires a GIO0 controller interrupt to be a per-line PDC route. Neither layout is eliminated. The [GPIO namespace](gpio-domain.md) remains unresolved.

Of the 17 raw GIO0 GpioInt occurrences none names 169. In each pinned tree the replay checks two narrow byte patterns in property values. Neither the null-terminated gpio169 marker nor the TLMM phandle immediately followed by a big-endian 169 cell occurs. These negative searches miss implicit parents, alternate encodings and firmware assignments. They establish no ownership or absence of wiring. Obtain installed resources, actual controller bank dimensions, active pin translation, verified power-state routing and trigger semantics before binding. No routing change, wake enable, interrupt handling or power operation is implemented.

## Source trace

* [MiCode Venus pinctrl-lahaina.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-lahaina.c#L1934-L1990), blob ca7b3e63c14532014977068913cb2765218f311d. [pinctrl-msm.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-msm.c#L1062-L1081), blob 788e3781a93667ec4704502c6e80e19f52329003. The child lookup selects the wake parent input by GPIO. Lines 55, 56 and 59 occur in the table despite the separate reserved mask covering 52 through 59. Exclude the special UFS reset group 203.
* [Linux pinctrl-sm8350.c](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/drivers/pinctrl/qcom/pinctrl-sm8350.c#L1595-L1624), blob 8bd278c97171bf31aa9c6e37353ea4d810f0ea96. Same ordered pairs. This is a SoC comparison. The [Makefile](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/arch/arm64/boot/dts/qcom/Makefile) at this revision has no explicit sm8350 Xiaomi Venus target. All three pinctrl sources carry GPL-2.0-only notices. This project distributes original tests without those source files or the extracted pair list.
* [PDC evidence](thermal-routing.md) supplies the 13 ranges and mapping contract. The private replay resolves each TLMM wakeup-parent to that controller and checks its parent, ranges and the earlier thermal inventory. The [GIO0 template](gpio-banks.md) comes from the pinned reference DSDT at offset 60297. No AML is evaluated.

## Reproduce

Run `python3 -B -m integration.wake` using the [pinned tools](arm64-layout.md). The public fixture pairs increasing lines with descending PDC inputs. For the private run append `--private SAMPLES MERGED VENDOR UPSTREAM` using the [four trees](thermal-routing.md), venus-dsdt.aml in SAMPLES and the two map files by basename in VENDOR and UPSTREAM respectively. Only the private run checks the board results. Source parsing is for these exact Git blobs. Only parsed integers enter the private fixture.

The [C comparator](../../integration/wake.c) checks GSI 32–1019, 1–168 unique pairs with line 0–202 and input 0–167, and the PDC helper's range contract. It rejects malformed maps even after a match. Return -1 for invalid, -2 for no match, -3 for a reserved match, otherwise the corresponding numeric line. No polarity comparison. The Python oracle expands the ranges in reverse lookup order. Both modes test all 988 numbers and all 203 individual lines, including the reserved interval, nulls, invalid limits, collisions and a parent missing after an earlier hit.

Test-first compilation stopped at the absent header. The first Python draft contained a stray fixture fragment and failed parsing. Removing it allowed both baselines to run. GCC 14.2.0 Linux x64 with undefined, bounds-strict and object-size sanitizers and Clang 19.1.7 Linux AArch64 under QEMU user 10.0.13 detected all 14 mutations per mode at expected exits and repeated the baseline after restoration. The separate Windows ARM64 object defines venus_wake_line and references venus_pdc_spi. No WDK link, Windows execution or physical validation.

| Subject | SHA-256 |
| --- | --- |
| wake.c | ca489eb5a6a1c669a696842c9cf065faa025e6e35a054d40e587a189a84802b4 |
| test_wake.c | 02c6cdc6bfb9910c8ee25ae4e6148b18a83b593507c524a9bc54a15806c66cc2 |
| Public ARM64 ELF | 89d177faace1133a42705f1921941b26caec642e15f030d29b3491bdc8aa24e7 |
| Private ARM64 ELF | c48f49b39010f7c2e57617925cdee4f39f489c7c2dbf085205ca54e3cab6b4f7 |
| ARM64 COFF | 447ef47559aed2925ff6dce265e5e538efb6127c5c6d887f51ca494a52a8dc81 |
| Public stdout | 957f26b5e9ecdd68650e7537d4e2766937d5878d730e0394bb1f3d97a64b0ae6 |
| Private stdout | b73e3e5ae202cc678d90816720af86b263062bb32928d95854e14c46d8f8fdcf |
