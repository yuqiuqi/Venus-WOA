# U04 | USB-C analog switch resource comparison

**The I²C address and controller resources agree. GPIO ownership and accessory operation remain unresolved.** This check covers the analog switch. Digital USB audio, DP routing, codec behavior and a Windows driver binding remain outside the result.

## Cross-table findings

The optional audit uses the [pinned Android DTB and DSDT](ufs-storage.md) and three [merged stock trees](boot-trace.md). Each tree has the following declarations.

- The enabled shared GENI I²C bus at 0x00A94000 spans 0x4000 bytes. Its GICv3 SPI tuple (0, 358, 4) is consistent with level-high interrupt 390 after the [SPI offset](usb-irq.md). The reference IC14 device has HID QCOM1A10, dependency PEP0, this same memory range and extended interrupt. These are static declarations.
- The sound node declares USB-C audio support value 1. Its switch handle and the **disabled** DP display's AUX handle resolve to the same qcom,fsa4480-i2c child at 0x42. CFSA (FSA04480) requests seven-bit address 0x42 on IC14 at 100 kHz. The tree bus lacks clock-frequency. No speed equivalence follows.
- CFSA also describes GIO0 line 38 as shared with no pull and a one-byte vendor field, and line 26 as exclusive with pull-up. The DT switch has no GPIO properties. The enabled Goodix fingerprint node references TLMM line 38 with flags zero. That numeric overlap cannot identify a shared physical line or prove a conflict. The [controller window comparison](nfc-resource.md) does not establish per-line correspondence.
- The reference AML contains a notification from the UCSI area to CFSA. Installed tables, notification ordering, actual role detection and pin ownership require separate evidence. The [reference I²C INF](nfc-resource.md) identifies the controller only. No endpoint INF selection, signatures or installed device objects were verified.

## Primary sources

The three MiCode venus-r-oss files at 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 carry GPL-2.0-only headers. The [replay](../../audits/accessory/replay.py) verifies their Git blob identities. The following interpretations are manual source readings. No upstream source, installer, firmware or raw table is included.

- [Switch driver](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/fsa4480-i2c.c#L482-L506) takes the UCSI GLINK notifier path when qcom,use-power-supply is absent, as in all four profiles. Successful registration and event delivery remain unknown.
- [Audio machine source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/audio/asoc/lahaina.c#L8319-L8326) parses the switch handle separately from its conditional microphone callback. A handle alone cannot prove the callback is enabled.
- [DP AUX source](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/display/msm/dp/dp_aux.c#L768-L802) shows a switch consumer in the source. Nothing here establishes an active DP path on Venus.

## Reproduce

Use the [trusted Linux x64 environment](../implementation-gates.md) with GCC 14.2.0, Clang/LLVM 19.1.7, Python 3.12.16 and QEMU user 10.0.13. Run `python3 -B -m audits.accessory.replay`. Optionally append `--private SAMPLES MERGED SOURCES` for the pinned sample directories, fdtget, iASL 20250404 and a directory of the three linked source files under their original basenames. No fetching occurs.

The private check compares typed synthetic resource templates against the hash-verified DSDT at offsets 42850 and 85748, checks scoped iASL output without evaluating AML, and checks selected DT relationships with the project reader and libfdt. It rejects six in-memory changes per tree covering IRQ numbering, notifier selection, handle substitution, DP status, Goodix line and duplicate address.

The standalone C predicate expects two readable fixed-size byte ranges for IC14 and CFSA, 23 and 101 bytes respectively. Null or wrong size returns -1. Zero means exact profile agreement. Difference bits 0 through 5 identify memory, interrupt, serial, first GPIO, second GPIO and either end tag. It never follows embedded lengths or offsets. This is a pinned profile check, unsuitable as a general ACPI parser or driver match rule.

The first matrix failed to link without the predicate. Later the COFF check caught an incorrect expected name and compiler-visible string symbols. Internal arrays and an exact definition check now leave only venus_accessory_diff externally defined, with no unresolved symbols. Sanitized x64 and QEMU Linux AArch64 each checked the positive profile, null and size boundaries, all 992 one-bit differences and all 64 combinations of representative difference bits. Twelve disposable mutants failed at their intended assertions on both targets. After restoration the guest executable hash matched. This audit is separate from the [18-object snapshot](current.md). No WDK build, PE execution, Windows enumeration or physical operation occurred.

| Item | SHA-256 |
| --- | --- |
| Predicate | aadba3e5712dc2d47e461bcd8962760be62c0048c03d02d9f10832e0ebd31918 |
| Matrix | 115d13abcdf757e330b012c39258ec858e8d52320672fa9178452a27839863c2 |
| Linux ARM64 ELF | 3559f5d809c155604c1c61caaf6850a7db469b2600aade90ea38a43cf617279a |
| Windows-target ARM64 COFF | a3af2a5b1e0871c7a71eb64dcc7fe3c0355fb4f0d4043c24257629ec58994b78 |
| Public stdout | 5796ea41d61c64b358928b1536356e04fc1c56da4d8fb660ef6421b0f046aee4 |
