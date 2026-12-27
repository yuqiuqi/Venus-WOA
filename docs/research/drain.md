# P01 | Compare time-to-empty interpretations

A synthetic 1,000 mWh remaining at a present rate of −500 mW gives 7,200 seconds under a constant drain. At a requested −1,000 mW the same calculation gives 3,600 seconds. A 3,600 second observation matches only the second projection. An average is not necessarily a prediction at either rate.

The [offline comparison](../../integration/drain.c) returns agreement bits only. It cannot supply a Windows battery estimate. It sends no request and has no charging or thermal control.

## Evidence

* The [inbound shape analysis](battery-shape.md) and [four pinned source identities](wired.md#evidence) distinguish the two profiles. In the same reply layout property **20** means average time to full in MiCode and average time to empty in the Linux SM8350 profile. Time to empty is **21** in MiCode. Use an independently known profile, never agreement or trial decoding to choose one.
* MiCode [power_supply.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/power_supply.h#L22-L24) (blob 28f503e500dd1c94657fa3469c775ad9b41ae166) and Linux [power_supply.h](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/linux/power_supply.h#L24-L26) (360ffdf272dab86241f1aac4650d1a91a088a84b) give seconds as the default time unit. Both are GPL-2.0-only. The [MiCode getter](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1528-L1567) has no dedicated conversion for time to empty. Linux [stores the word](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L1468-L1473) and [exposes it](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L624-L629) through an integer. These are source observations. Installed firmware units, averaging window and validity are unknown.
* The Microsoft [miniclass callback](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_query_information_callback.md#L109-L111) (78efada46c06d5e2ac56f5050e9574b156e11122) describes using the current rate for negative or zero AtRate. Its [remarks](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_query_information_callback.md#L216) describe using a negative requested rate. The [Win32 query](https://github.com/MicrosoftDocs/win32/blob/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583/desktop-src/Power/battery-query-information-str.md#L59-L79) (e6140c0493559febac00a25cb8fe7deb1d19fe71) distinguishes zero from nonzero. These different layers do not establish the actual class driver translation.
* The Win32 query shows LONG, while the pinned [WDK metadata](https://github.com/microsoft/wdkmetadata/blob/fbb3a13785073a707c6171bffbd5522438031732/generation/WDK/IdlHeaders/shared/poclass.h#L94) shows ULONG for that member. See also lines 111, 127, 324 and 330 for unknown values and discharge. [Status](https://github.com/MicrosoftDocs/win32/blob/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583/desktop-src/Power/battery-status-str.md#L64-L78) distinguishes relative units and signed rates. See [documentation and header license boundaries](notify.md#source-boundary). Only independently authored code and synthetic fixtures are included.

## Local contract

Use the [seven-word API](../../integration/drain.h) with synthetic values. The words are query tag, observed tag, power flags, relative indicator, remaining mWh, present rate bits and requested rate bits. These are separate observations, never a Windows structure. Both rates are interpreted as signed two's complement mW. Independently establish freshness, direction, one correlated reply, uninterrupted battery identity, absolute energy and consistent sampling. Matching tags alone cannot establish continuity. Never substitute percentage, charge in µAh or stale cached values.

Reject with −1 for invalid reply shape, tag zero or mismatch, anything except discharge alone, relative units, unknown energy, missing or nonnegative present drain, positive request or either rate word 0x80000000. Reject observed words above INT32_MAX as a conservative local rule. Compute both floor projections in 64 bits as mWh times 3600 divided by positive drain magnitude. Zero request selects present drain. Reject if either projection reaches or exceeds the reserved 0xffffffff time. Floor and exact equality are local tests. Windows rounding is unresolved.

Result 0 means neither match, 1 present only, 2 requested only and 3 both. Different rates can yield the same whole second. An unknown estimate must stay unknown. This comparison does not implement a callback or resolve the [property 13 conflict](battery-response.md).

## Replay

Run `python3 -B -m integration.drain` with the [Linux toolchain](arm64-layout.md). The initial fixture compile stopped at the missing header. The [Python oracle](../../integration/drain.py) unpacks signed rates and uses exact rational arithmetic. The [C test](../../integration/test_drain.c) checks nulls, wrong lengths and SIZE_MAX separately. Of 2,436 matrix rows, 241 reject, 126 match neither, 558 match only present, 537 match only requested and 974 match both. The identical property-20 example returns −1 under profile 1 and 2 under profile 2.

Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Clang 19.1.7 Linux AArch64 under QEMU user 10.0.13 each caught 18 disposable mutations at expected exits and passed after restoration. The private [shape replay](battery-shape.md) rechecked four source pins and rejected eleven altered inputs. The separate freestanding Windows ARM64 object defines venus_drain and requires venus_battery_shape. No WDK link, Windows execution, physical test or ledger change. Require a verified firmware contract and target class-to-miniclass rate behavior before any native mapping.

| Subject | SHA-256 |
| --- | --- |
| C | 6f03b8ac88a829d1581b809c86731961806331333158d583085f36e0e7d5b059 |
| Generated cases | 26b119ff2476fbab675eb437dd342c981fb214323a638b88f030db1c463c3887 |
| Linux AArch64 ELF | 04e50ca8a0ffe52aba0c7373fc5480a40d9f08d47f1c401605a98f3a2fabfbd8 |
| ARM64 COFF | 59e236f2be88f5922133a137481d2d69918905c2ff55bf1824a3f30d44956850 |
| Standard output | e88fd8d44326f457294dfb4bcabc9f9d45beea5d5ab0c897a86e109bc5b9e3bd |
