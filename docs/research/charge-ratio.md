# P01 | Why two charge replies cannot establish battery health

The [reply map](battery-shape.md) establishes which property a client requests. A successful reply can update the Linux cache and still leave the getter returning **-ENODATA**. Keep the Windows capacity binding blocked. No live transactions, gauge calibration, policy or power control are involved.

## Source trace

These are static observations of GPL-2.0-only sources. See the [original pins](wired.md#evidence) and [Venus service dependencies](battery-response.md). No upstream implementation is included.

* [MiCode Venus](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1528-L1567), blob ce0db5a32b882bf84f9e103d1d9ceacb3a189c25. Design and full charge map to 17 and 18 (100–126, 416–417). On the successful read path these two use the default integer assignment. The percentage branch is separate.
* [Linux SM8350](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L511-L576), blob 3c2837ef3461730369b52a4edb096795a531926a. Follow 243–244, 1644, 1662–1666 and 1700–1703. Allocation starts the unit field at zero (mWh enum). Follow 442–443, 454–469 and 1459–1464. Properties 16 and 17 can populate design and last-full fields. The getter takes the unit before the update and requires the mAh enum for both charge properties. Even after successful update the initial zero fails that check. The only explicit assignment to battmgr->unit at 1295 belongs to another callback. Dispatch at 1586–1592 routes non-notification SM8350 traffic away from it. A default enum value is no evidence for energy units.
* [Second Linux revision](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/drivers/power/supply/qcom_battmgr.c#L649-L658), blob 9015e735941de74702c219aa0bddfc384946ad02. The same separation appears at 245, 598–608, 649–658, 1390–1422, 1511, 1601–1606, 1733–1739 and 1807. To repeat this manual review, verify each source with git hash-object on the unchanged file, locate all occurrences of battmgr->unit, and trace both dispatch branches and the getter separately. No assertion about a running kernel or installed firmware follows.

[Microsoft BATTERY_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/power/battery-information-str) distinguishes mWh from a relative capacity scale and defines the design and full fields. A ratio eliminates a shared multiplicative scale. It cannot convert charge to energy. A real binding still needs verified profile, units, common reference point, bias, granularity, rate consistency and tag lifetime. Neither the numerical comparison nor a getter map verifies these.

## Detached comparison

[venus_ratio](../../integration/ratio.h) checks a synthetic relative representation only. Supply five words (query and current tags, relative indicator, proposed design and full) and two consecutive 24-byte inbound replies in design then full order. Profile 1 means MiCode and 2 means the pinned Linux SM8350 map. Identify it independently. Require known provenance, same battery and epoch, freshness, complete correlation and matching raw units as external preconditions. Never infer a profile by trying both. The [history limitations](battery-history.md) still apply.

Local rejection (-1) covers missing or unequal tags, an indicator other than 1, invalid reply shapes, raw values outside 1 through INT32_MAX or relative values outside 1 through UINT32_MAX minus one. These are conservative fixture restrictions. Full above design is allowed for arithmetic testing. No plausibility inference is made.

Compare proposed full with raw full times proposed design divided by raw design. Mask values 1, 2 and 4 denote exact, floor and nearest agreement (ties up). Zero means no agreement. These are diagnostic hypotheses, no Windows rounding rule is assumed. For raw design 2 and full 1 at proposed design 3, a proposed full of 1 matches only floor and 2 matches only nearest. A raw design of 1 and full of 641 at scale 6700417 gives 4294967297. Truncating that prediction to 32 bits would falsely match 1. The implementation keeps predictions wide.

## Replay

Run `python3 -B -m integration.ratio` in the [pinned environment](arm64-layout.md). Compilation initially failed at the absent header. The Fraction oracle with seed 134 generates 3790 cases including both profiles, damaged headers and statuses, swapped and repeated replies, stale tags, higher-than-design values, ties and overflow. Separate tests exercise nulls, incorrect lengths and SIZE_MAX. Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 Clang 19.1.7 under QEMU user 10.0.13 detected all 22 mutations at expected exits and passed after restoration. The freestanding Windows ARM64 object defines venus_ratio and requires venus_battery_shape. No WDK link, Windows execution or physical validation.

| Subject | SHA-256 |
| --- | --- |
| ratio.c | be157451a6f96eca3020b8759fe30a80b0b7116c1e1dd7a9bfafbc2b463afd2b |
| test_ratio.c | d612330d090e544938aa48a52f7f2b618a22c6c2b469d45ceba857ac4de49850 |
| Generated cases | c9844dbfdabf14acddc67e57dca881abc7df16b0be0de8bfbf0b83edb8721f50 |
| Linux AArch64 ELF | 83851a17d167556c711a295ff9aecf65a32c4d012e7af3f221aa0f4b32b25a24 |
| ARM64 COFF | cee116cd3fb3b5e938ba3d2d50d65ea01cc453f6fc51e02c13a7e6a3ef3a4148 |
| Standard output | 89550c70758881938a4ec87d1eb67afa06dda8d25c37fcfeaee63fe1a96ad636 |
