# V04 | Retain contact identity through lift

The [C frame client](../../integration/contact_frame.c) integrates the existing [isolated finger decoder](finger.md) with three logical requirements from Microsoft's [Windows Touchscreen collection](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/touchscreen-required-hid-top-level-collections) under Contact ID, Tip switch and Contact count. An ongoing contact keeps its identifier. A lift reports the last position while clearing the tip. The count includes lifts in that report.

Example with two slots, using synthetic coordinates only.

| Change | Reported IDs | Tip set | Count | Position for ID 2 |
| --- | --- | --- | ---: | --- |
| Enter 2 at (5,7) and 9 at (8,8) | 2, 9 | 2, 9 | 2 | (5,7) |
| Move 2 to (6,7) | 2, 9 | 2, 9 | 2 | (6,7) |
| Lift 2 | 2, 9 | 9 | 2 | (6,7) |
| Move 9 to (8,9) | 9 | 9 | 1 | Absent |

## Contract and limits

Use the [header](../../integration/contact_frame.h) with complete, externally delimited synthetic frames of one to ten eight-byte changes. Start from a known idle zero structure. Pass the last successful output as the previous frame. The index is the local ID. In reported slots, the upper 16 bits of xy hold X and the lower 16 hold Y. An absent slot has zero storage. Use the masks to distinguish absence from the origin. Exactly one change per affected slot is permitted per frame. Retain unchanged active slots and retire old lifts. A new lifetime can reuse a lifted ID in a later frame.

The local model rejects motion or lift without a prior tip, duplicate changes, entry over a live slot, unknown classes, other tools, malformed lengths, out-of-range entry or motion and inconsistent prior state. The previous and output objects may be identical. Rejection leaves output unchanged. Discard continuity after an error, lost frame or interruption until independently resynchronized. This function cannot detect every gap or replay. It cannot authenticate a prior state. An isolated valid motion replay could be indistinguishable from another sample.

This is a logical integration test. No HID report descriptor, byte serialization, SPI access, report submission or Windows input stack is present. No gestures, hover, pen, palm, sleep, raw mode, biometric special cases or FIFO interpretation are modeled. The batch boundary, stable slot identity, complete change delivery and one-change rule are local prerequisites. No claim is made that real transport batches satisfy them.

## Source evidence

The [board audit](finger.md) supplies the Venus SPI and axis evidence. These MiCode files are pinned to the same Venus revision. Only independently authored code and synthetic fixtures are included. See [rights boundaries](../../THIRD_PARTY.md).

* [fts.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3646-L3690) (7c663641656452300a3d153f7a502536c3038754, GPL version 2 notice) marks ordinary finger slots. [Motion shares the handler](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3890). The [leave path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3769-L3830) extracts the ordinary ID and type and clears the bit. Special fingerprint behavior has separate logic. We ignore leave coordinates entirely. [Dispatch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4641-L4686) uses the upper event nibble and synchronizes after processing. The local transition rules are stricter.
* [ftsSoftware.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsSoftware.h#L275-L277) (66d6b40ba7830284d701f66d2bc96779cf3daa33) and [ftsHardware.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L109) (2df10f7190d01cd948932b002ac2d673f450612c) supply interface facts only. Enter, motion and leave use classes 1, 2 and 3. Only type 1 and IDs 0–9 are admitted. No separate redistribution grant is assumed for these headers or ftsIO.c.
* The 7 MHz DT value cannot predict the effective speed. [SPI probe](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7944-L7952) assigns the [header frequency](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsHardware.h#L35-L43) of 12 MHz before setup in the inspected branch. A [two-transfer path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsIO.c#L223-L254) (1af5e0abff88e3a2de8c754bb8f89a5a03035bf2) leaves the individual speed fields zero. [spi.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/spi.c#L3232-L3239) (bb3066cedb7e226975a9b29fa559f1c0d2b04349, GPL-2.0-or-later) fills them from the current device maximum and caps them against the controller maximum. [spi-msm-geni.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/spi/spi-msm-geni.c#L183-L211) (9478561a04575c6245033a4c3cb32bd12da6053e, GPL-2.0-only) has further clock selection and division. The installed branch, actual clock, electrical limits and Windows transport binding remain unresolved.

## Reproduction

Run `python3 -B -m integration.contacts` from a trusted checkout using the [Linux x64 toolchain](arm64-layout.md). The [Python oracle](../../integration/contacts.py) uses dictionary transitions before wire packing. The [C test](../../integration/contact_frames.c) compares counts, masks and coordinates including in-place calls and unchanged state on rejection. The first compile stopped at the missing header. Four extra negative cases expanded the initial 5,001 rows to 5,005, including an overlong batch and a late invalid coordinate. There are 4,310 expected rejections. Null, SIZE_MAX and a chained lift and reuse case run separately.

Initial full regression failed the historical `tools.current` source inventory in three groups because the new fixture matched `tests/*.c`. Moving it alongside its integration client restored the original inventory without editing pins. The standalone output remained byte identical.

Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 Clang 19.1.7 under QEMU user 10.0.13 passed. Both caught all 17 disposable mutants at the expected exit codes and reproduced the baseline after restoration. The separate freestanding Windows ARM64 client object exports venus_contact_frame and needs venus_finger plus __security_cookie and __security_check_cookie. The provider was verified separately. This integration client sits outside the [71-provider snapshot](expanded.md). No WDK link, Windows execution, physical acceptance or ledger change.

| Subject | SHA-256 |
| --- | --- |
| Client C | 0c2241abb804ae4fdf515a701454de6e672422df36a111d6351aa889d0a74060 |
| Header | 81caa04cdf230bfcb88dc5cef03b625e56d1aaf57108fb3c6c49878c3edbc046 |
| Generated matrix | f62f1c40478f69159d3e38210e0607ed268b9bed34daf734733592cf6d0c380d |
| Linux AArch64 ELF | 61bd80406cb29990e523bd3f8b96dc16584c468fdadb546b0dd813848795e32e |
| Client ARM64 COFF | 2c75507f096a6776fd36930c490fea629ed06ebff614201c15934040145ae53e |
| Provider ARM64 COFF | 10d34b13109202b815c0e751affa0b71be57906109a334ddeedab403d7a1187b |
| Standard output | feead22e4db01b3be7703440760275d3112a59161d6d5bc681d28a22554eeb0c |
