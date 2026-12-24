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
