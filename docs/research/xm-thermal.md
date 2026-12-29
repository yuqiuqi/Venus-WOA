# P06 and P07 | Xiaomi thermal callback identity and cache timing

**A successful callback can return a cached value indefinitely under frequent polling.** With synthetic callback timestamps 4, 8, 12 and 16 seconds from a zero clock origin, the MiCode and AOSP-for-venus branches never reach the read helper. The LineageOS branch reaches it at 8 and 16 seconds. Neither path proves a new measurement. This is a conditional source result. It does not identify the installed HyperOS implementation.

## Different field, different clock

The [Venus overlay](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/venus-sm8350.dtsi#L6-L9) includes the [common charger declarations](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/xiaomi-sm8350-common.dtsi#L226-L229). The [ADSP client](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina.dtsi#L5380-L5411) and [PMBM dependencies](battery-response.md) cannot establish which sensor the remote service uses.

When CONFIG_BQ_FUEL_GAUGE is defined, [MiCode](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1635-L1707) requests a separate battery thermal zone. The callback uses PSY_TYPE_XM and XM_PROP_THERMAL_TEMP. Keep it separate from [battery property 13](temperature.md), QBG temperature and PMIC die temperature. Compare the [GKI and QGKI requests](capacity.md), [community defconfig](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/arch/arm64/configs/vendor/venus-qgki_defconfig#L392-L393) and [Lineage Venus fragment](https://github.com/LineageOS/android_kernel_xiaomi_sm8350/blob/931363f3efd2d583aa1efbfd391b3eb95bf00edd/arch/arm64/configs/vendor/venus_QGKI.config#L14-L17). A requested flag alone cannot select a protocol.

| Pinned source | XM index 59 | XM index 60 | Timestamp advances |
| --- | --- | --- | --- |
| [MiCode](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L159-L226) | Thermal temperature | Type-C mode | [Every callback](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1666-L1679) |
| [AOSP-for-venus](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/drivers/power/supply/qti_battery_charger.c#L159-L227) | Display blank state | Thermal temperature | [Every callback](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/drivers/power/supply/qti_battery_charger.c#L1671-L1684) |
| [LineageOS](https://github.com/LineageOS/android_kernel_xiaomi_sm8350/blob/931363f3efd2d583aa1efbfd391b3eb95bf00edd/drivers/power/supply/qti_battery_charger.h#L157-L280) | Configuration dependent | Configuration dependent | [On read attempt](https://github.com/LineageOS/android_kernel_xiaomi_sm8350/blob/931363f3efd2d583aa1efbfd391b3eb95bf00edd/drivers/power/supply/qti_battery_charger.c#L1175-L1191) |

AOSP-for-venus adds WLS_CAR_ADAPTER before these fields. Even with wireless charging optional, omitting that enum member would shift unrelated thermal IDs. The Lineage header adds conditional groups. With CONFIG_VENUS_FOR_BUILD defined and CONFIG_REDWOOD_FOR_BUILD absent, counting the retained declarations gives thermal indices 60, 70, 84 and 94 for the respective CONFIG_DUAL_FUEL_GAUGE and CONFIG_BQ2597X defined-bit pairs 00, 01, 10 and 11. These are textual alternatives only. No claim that all combinations are selectable. No Lineage wire profile is enabled here.

The [MiCode clock calculation](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/ktime.h#L181-L193) uses elapsed milliseconds. All three callbacks can use the cached property after an unsuccessful attempt and return zero. [MiCode transport](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L529-L551) can also report success while down without sending. The callbacks multiply by 1000. This cannot establish raw units, provenance, safety or the [Windows BatteryTemperature contract](https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/batclass/nc-batclass-bclass_query_information_callback.md#L103-L105) in tenths of a kelvin. Require exact build and remote ABI identification, gauge and sensor identity, calibrated units, independent sample timing, uninterrupted correlation and failure handling before binding. No protection or charging decision follows.

## Detached interfaces

The [two pure functions](../../validation/xm/xm.c) have no I/O and return no reading.

* venus_xm_shape requires a readable byte span and externally established profile 1 for MiCode or 2 for AOSP-for-venus. It checks exactly six little-endian words for owner 32778, type 1, opcode 0x50, the profile's thermal ID, opaque value and zero result. One denotes this shape alone. Zero rejects. See [MiCode constants](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L28-L37), [layout](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L255-L260), [callback](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L919-L939) and [community dispatch](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/drivers/power/supply/qti_battery_charger.c#L923-L943). Require an independently correlated inbound scalar on the verified channel. No trial identification, authentication, replay detection or special reply handling.
* venus_xm_attempts requires an aligned readable array of 1–31 nondecreasing monotonic nanosecond samples within signed 64-bit range. Use each callback’s internal ktime_get() sample. An external entry timestamp of 4,999,999,999 ns can precede an internal sample of 5,000,000,000 ns and reverse the first branch decision. Supply a complete serialized history for one source starting with zero static state. Exclude resets, concurrency, other users of that state and missing calls. Negative one rejects unsupported input. For zero-based call i, bit i indicates a gap of at least five seconds since the previous call, bit 32+i a gap of at least five seconds since the previous attempt in the alternate model. Both start at time zero. The example returns 10 shifted left 32. A truncated history cannot establish cache age.

## Reproduce

Use Python 3.12.16, GCC 14.2.0, Debian LLVM 19.1.7 and QEMU user mode 10.0.13 on Linux x64. Use the [project tools](arm64-layout.md). The first command requires no external files. For the second, supply a trusted directory containing the four original source texts named below. The [replay](../../validation/xm/replay.py) verifies exact hashes, enum positions and clock markers. Conditional counting is specific to the pinned lines. Branch analysis is manual. No upstream code is executed.

```sh
python3 -B -m validation.xm.replay
python3 -B -m validation.xm.replay --sources "$source_directory"
```

| Filename | Text | Git blob |
| --- | --- | --- |
| micode | [Charger](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c) | ce0db5a32b882bf84f9e103d1d9ceacb3a189c25 |
| community | [Charger](https://github.com/AOSP-for-venus/platform_kernel_xiaomi_venus/blob/965fd384c0ee0c0d11ec778e79b11935f9e180d7/drivers/power/supply/qti_battery_charger.c) | 20f2c59e7988810c2b5a3dcb5d1339c02674fb80 |
| lineage | [Charger](https://github.com/LineageOS/android_kernel_xiaomi_sm8350/blob/931363f3efd2d583aa1efbfd391b3eb95bf00edd/drivers/power/supply/qti_battery_charger.c) | 341421637924a812602da5c5edfc4066070f0f5d |
| header | [Conditional enum](https://github.com/LineageOS/android_kernel_xiaomi_sm8350/blob/931363f3efd2d583aa1efbfd391b3eb95bf00edd/drivers/power/supply/qti_battery_charger.h) | 1374b8c81b7f30764fea79f53109d3c3bba0d35c |

The [fixture runner](../../validation/xm/test_xm.c) covers all low-byte IDs and single-bit field changes for each supported profile. A separate Python oracle generates 665 histories including exact threshold neighbors, repeat times, reversed order and signed limits. The initial link lacked the new functions. A narrowed profile check survived with 257 and ID 59 because the subsequent branch expected 60. Adding the alternate ID exposed the defect in the mutant. All 14 mutations then produced the required silent rejection on sanitized x64 and Linux AArch64 under QEMU. The original is restored and rerun. The Windows ARM64 object is freestanding only. No WDK link, installed firmware observation, Windows execution or hardware test.

```text
dedbe5d1361895341992210977dd4b2c8dc6dded081de43799b3ac933b2d3f59  validation/xm/replay.py
9b7736f82b66aa7b5480b13da8c5dc0f516f830a4d4b124158ac76dae6f4bf04  validation/xm/test_xm.c
5e55342952224797b5cca4f5295c00b7fad61453b67dd3c0f3272141df8fff79  validation/xm/xm.c
16e939dba2310b14fba38198887c2e743c359d54da3cd549a117a4d5370f7aa3  micode
8bdf8ccbbccdaa3bdf66cac54172a1d60d17d24fca66ee953452bc82691c5ac6  community
703050400054431da7b069b5a19b656e638865066c7ba6c4c5e83194b29658f7  lineage
d0630c836dc4505f99112facd834c77fef499c2ad695994bf066ed851bd6cf1a  header
77b9c25d4e335bbc8f96bf6174a41f1305b53cdb97c2fab56a8d468369e76212  histories
085c921c1cb6eafd2f8bf1987df802e2a6ad39bac0a2b187c540c2c8403b758d  Linux ARM64 ELF
bca0eb21faf9374f2241833109cea363cfcc16e0347afec2a0d9b1d0167f638d  Windows ARM64 COFF
```

Searches included XM_PROP_THERMAL_TEMP last_read_time, Venus SM8350 BQ gauge configuration and Chinese Xiaomi 11 battery temperature and teardown queries. [Surface temperature reporting](https://www.ithome.com/0/527/332.htm) cannot establish this ABI. Related kernels share ancestry. Four charger files GPL-2.0-only, [kernel terms](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/COPYING), DTS rights unconfirmed, [Microsoft documentation CC BY 4.0](notify.md). References only. Original code follows [project terms](../../LICENSE) and [third-party boundaries](../../THIRD_PARTY.md).
