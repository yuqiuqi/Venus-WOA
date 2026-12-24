# V04 | SPI engine identity and passive finger samples

**Binding is blocked.** A bus name, GPIO pair or controller address alone cannot select a Windows touch driver. The [board comparison](touch-panel.md) already identifies SPI versus I2C disagreement. This check adds a second I2C candidate, a clock conflict and a coordinate boundary conflict.

## Evidence chain

The [private gate](../../tools/finger.py) verifies the pinned Aloha Android DTB and DSDT and three stock-derived Venus trees using the [UFS](../../tools/ufs.py) and [merged tree](../../tools/boot.py) hashes. The DSDT check uses the existing static TSC5 and I2C5 markers. This is a selected path comparison. It cannot establish the installed namespace, prove absence of other devices or identify a live controller.

- All four trees enable SPI at 0xA8C000, length 0x4000. Disabled I2C at **the same base** shares its raw interrupt tuple (0, 356, 4) and the same three GCC clock references (106, 128, 129). The engine interrupt inherits the root GIC reference. The touchscreen separately uses GPIO 23 with flags 0x2008 and reset GPIO 22. ACPI TSC5 instead references I2C5 at 0x990000 with address 0x38. The two disabled DT I2C candidates must remain distinct.
- The SPI first pin state resolves to QUP11 on GPIO 48 through 51. MiCode lists these [mux choices](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-lahaina.c#L1678-L1685). This confirms a possible function, without establishing pin ownership or active state.
- The [GENI driver matching qcom,spi-geni](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/spi-msm-geni.c#L2106) reads the [controller maximum](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/spi-msm-geni.c#L1869-L1876), here 50 MHz. The [SPI core](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/spi.c#L1800-L1807) reads the child maximum, here **7 MHz** at chip select zero. The [st,spi match](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L8565) has an [SPI probe branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7944-L7952) assigning mode 0, eight-bit words and a new speed before setup. The [header defaults](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L35-L43) select four wires and **12 MHz** in the SPI branch. These are conflicting declarations. No actual clock, compiled branch, controller revision or safe setting follows from them.

Source references pin MiCode/Xiaomi_Kernel_OpenSource 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69. The pinctrl and GENI sources identify GPL-2.0-only, the SPI core GPL-2.0-or-later and fts.c and fts.h GPL version 2. The ST hardware and software headers have no separate license grant identified here. Only numeric interface facts were inspected. No vendor implementation, header, firmware, capture or configuration file is included. See [rights policy](../../THIRD_PARTY.md).

## Narrow synthetic contract

[Event size](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L109), [event codes](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsSoftware.h#L275-L277), [finger type](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsSoftware.h#L365), [slot count](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.h#L127), [dispatch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4671-L4676), [registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L5013-L5015) and [motion alias](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3890) define the projection. The [helper](../../tools/finger.c) takes one already separated eight-byte sample. It accepts high-nibble classes 1 and 2 and type 1 with slot 0–9. It returns four packed 16-bit fields for class, slot, X and Y. Other classes and types are outside scope. The low nibble of byte zero and last three bytes are opaque to this projection. Matching does not establish event authenticity, FIFO validity or contact continuity.

The [parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7232-L7250) reads the axis declarations. Both swap flags are absent. The [handler](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3646-L3667) clamps excursions to the configured maxima, but the [advertised input ranges](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L8089-L8096) end one lower. The validator rejects raw X ≥ 1440 or Y ≥ 3200 before any clamping. This conservative subset excludes ambiguous endpoints. It does not emulate Linux reporting, leave processing, gestures, fingerprint interaction or HID reports.

## Reverse review

Use the [reverse-review environment](../reverse-review.md#run), with iASL 20250404 and trusted [input directories](ufs-storage.md) for the private command.

~~~sh
set -eu
python3 -B -m tools.reverse_review
python3 -B -m tools.finger
python3 -B -m tools.finger --private SAMPLES MERGED
~~~

Python uses a class table, allowed ID list and a little-endian 24-bit value split by division. C uses masks and individual byte weights. The [matrix](../../tests/finger_matrix.c) covers every byte substitution at each position of three seeds and additional boundary cases. Of 6,150 samples, 6,125 are distinct and 2,157 are rejected counting repetitions. Null and invalid lengths are tested separately. Private data never enters the generated samples.

The initial inclusive helper failed with exit 3. For example, bytes 13 01 A0 05 00 00 00 00 in hex encode X = 1440 and Y = 0. Changing both bounds to reject equality fixed the case. A no-op mutation also stopped an intermediate run. The runner now rejects identical replacements explicitly. Final Linux x64 GCC 14.2 sanitizer and QEMU 10.0.13 user-mode AArch64 runs each killed all 14 mutants with required failure codes, then passed after restoration. All 13 resource faults per tree failed. Two private logs matched and their synthetic results reproduced the public run. The baseline log matched the panel checkpoint.

| SHA-256 subject | Digest |
|---|---|
| C source | 7fbec4b768e332857178d32141148000196e790309044ad2cd307ada2b21ea40 |
| Matrix | 8e4533e7414e43519dcc08b553f90c076a08ccbe9424c55f8656a01636bb9136 |
| Linux ARM64 ELF | 485e29c64866b2ab4fda0deb5228015d9d4e03185d7981b8b0867ddf4d4be132 |
| Windows ARM64 COFF | 10d34b13109202b815c0e751affa0b71be57906109a334ddeedab403d7a1187b |
| Public stdout | 8ab80828e782ecf90687b86b931b9007087fbc2eaef35312873324076a24c4f2 |
| Private stdout | 65a3be038e7ec31b4ac8e39ac44f06c3d4e697e4332ebf82a1ac552e22441b5f |

Clang 19.1.7 produced one freestanding 0xAA64 object with only venus_finger externally visible. A future binding needs verified installed SPB and GPIO resources, QUP ownership and signed ARM64 controller support, a firmware-specific speed and framing contract, authorized axis and slot semantics, reset and power sequencing, and independent multi-contact and cancellation fixtures. [WDK and Windows gates](preview3.md) remain open. No device, hardware support or acceptance status changed.

## V04 ownership check for TLMM 50

**Keep the SPI binding blocked.** In all four pinned trees the default QUP11 group for SPI at 0xA8C000 includes GPIO 50. A second reference points to line 50 on the same TLMM controller. The I2C child at `/soc/i2c@a94000/nq@64` declares `compatible = rtc6226`, address 0x64 and `fmint-gpio` with flags zero. Its name alone is misleading. The separate [NFC candidate](platform-profile.md) is on another bus. The FM child lacks a status property. The pinned [OF availability check](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/of/base.c#L627-L644) accepts an absent status. This neither guarantees a probe nor identifies populated hardware.

The [possible QUP11 function](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/pinctrl/qcom/pinctrl-lahaina.c#L1682-L1683) and [RTC6226 match](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/radio/rtc6226/radio-rtc6226-i2c.c#L39-L41) give the declarations independent source context. The [probe](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/radio/rtc6226/radio-rtc6226-i2c.c#L683-L756) can reach a [GPIO request and output direction](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/radio/rtc6226/radio-rtc6226-i2c.c#L585-L616). A [separate path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/radio/rtc6226/radio-rtc6226-i2c.c#L350-L377) uses input direction and interrupt translation. Treating the FM reference as a passive interrupt alone would miss that risk. The [build selector](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/radio/Makefile#L37) depends on [I2C, VIDEO_V4L2 and QGKI](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/media/radio/Kconfig#L509-L514). Neither the shipping build configuration nor successful acquisition has been established. The radio source (Git blob 58c3225af4298c52b15f596d8f6c4f38804e5bff) has a GPL v2-or-later header and GPL v2 module declaration. OF base is GPL-2.0-or-later. Build metadata was inspected only. No upstream code or DT payload is bundled.

Use a trusted Linux checkout with Python 3.12 and DTC 1.7.2 fdtget. Only the last command needs the private board and merged inputs described above.

```sh
set -eu
python3 -B -m unittest discover -s tests -p check_pin_claims.py
python3 -B tests/mutate_pin_claims.py
python3 -B -m tools.pin_claims "$SAMPLES" "$MERGED"
```

The [reader](../../tools/pin_claims.py) checks the two selected paths, resolves both phandles and compares exact pin names. A separate libfdt decode checks the references, mux function and overlap. Success means the expected **conflict** was reproduced. The synthetic tests cover 256 candidate line numbers as set arithmetic, 10 paths with six explicit status values each and 18 malformed or conflicting fixtures. Six disposable mutants were killed, none survived. This Python audit has no compiled or emulated driver target. It does not scan every potential owner or prove simultaneous use.

Before assigning this line, require the exact board revision and routing, authorized shipping module selection and pin arbitration evidence across boot, active and sleep states, and installed Windows SPB and GPIO ownership. Do not enable either function to resolve the ambiguity.
