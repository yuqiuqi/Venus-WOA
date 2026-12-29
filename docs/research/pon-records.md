# A01, P07 and P09 | Separate software restart intent from PMIC events

A software request for recovery cannot prove a reset occurred. A PMIC log record cannot prove which system subsequently booted. Keep the [boot return](boot-return.md), [reset provider](reset-path.md) and [APSS watchdog](watchdog-route.md) gates open.

## Two separate Venus references

The three OS2.0.6.0.UKBCNXM Lahaina base trees lack both consumer paths below. After applying entry 27, all three [hash-pinned results](dbi.md) resolve these references under PMK8350.

| Consumer under /soc | Reference | Provider | Meaning in the reference kernel |
| --- | --- | --- | --- |
| reboot_reason | restart_reason cell | SDAM 2 at 0x7100, offset 0x48, one byte, bits 1 through 7 | Software intent |
| pmic-pon-log | pon_log provider | SDAM 5 at 0x7400 | Power events and faults |

Compare the [MiCode overlay](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina-pmic-overlay.dtsi#L322-L336), [PMK8350 declarations](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/pmk8350.dtsi#L200-L215) and [Venus module configuration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/venus_GKI.config#L78-L85). Installation, module loading, accessibility, actual firmware encoding and ownership remain unknown.

The [MiCode notifier](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/reset/qcom-reboot-reason.c#L30-L108) ignores the result of the cell write. An absent or unknown request can yield the normal code. The [NVMEM core](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/nvmem/core.c#L952-L1000) already extracts the field on a cell read. The detached helper venus_restart_field accepts only a raw provider byte and drops bit zero. Never pass an already decoded cell. Numeric values cannot distinguish these two representations.

## Detached record contract

The [original helpers](../../validation/pon/records.c) use synthetic inputs only. No log acquisition, reset, PMIC interface or policy is included.

* venus_pon_record takes a complete coherent 117-byte slice in ascending offset order, its exact length, the separate push value and slot 0 through 28. It returns -1 on invalid shape or bounds. The [reference layout](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic-pon-log.c#L14-L29) spans 0x4B through 0xBF inclusive with the push field at 0x46. We require the push value itself within the ring. This stricter check rejects 0x4A, which can alias 0xBF under the [source arithmetic](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic-pon-log.c#L449-L492).
* The last 116 bytes before the exclusive push position form 29 records under a full-ring assumption. Wrap modulo 117. For push 0xBE, slot zero consumes 0xBF, 0x4B, 0x4C and 0x4D. The packed result from high to low byte is state, event, data1, data0. Preserve all slots including zero, which the kernel skips. Slot order cannot prove freshness, occupancy or boot identity.
* venus_pon_indicators returns -1 for unknown states outside 0 through 7, unsupported events or out-of-range records. For event 6 only, the [watchdog trigger code](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic-pon-log.c#L162-L170) 0x0083 yields flag 1. For event 9 only, [reason 2](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic-pon-log.c#L337-L356) is data1. Its [bits 4 and 7](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/soc/qcom/pmic-pon-log.c#L102-L110) yield flags 2 for watchdog fault and 4 for overtemperature stage 3. Zero means no selected indicator. Other faults can still exist. No flag establishes an APSS timeout, autonomous recovery or thermal safety.

## Reproduction

Run at the checkout root with the [offline compiler tools](xm-thermal.md). Private replay requires trusted fdtoverlay 1.7.2 and the two [verified stock files](../M0-offline-evidence.md) dtb.img and dtbo.img. No personal logs are needed.

    python3 -B -m validation.pon.replay
    python3 -B -m validation.pon.replay --stock PRIVATE_DIRECTORY

The [oracle](../../validation/pon/replay.py) slices a doubled synthetic buffer at each exclusive end. The [matrix](../../validation/pon/test.c) checks 3,393 valid positions, every byte-sized push value and raw restart byte, invalid sizes, empty slots, and all 65,536 payloads for each selected event. Initial test linkage failed on the missing functions. Sanitized Linux x64 and QEMU Linux ARM64 rejected all 14 mutants and passed after restoration. Private replay also rejects switched consumers, substituted provider address and altered bit layout on each merged tree. No WDK link, Windows execution or real board evidence.

| Output | SHA-256 |
| --- | --- |
| Generated cases | 2ee329ce8f12f7e5e5069d3d2c5e4ba23b8b8c5aed2bf01d0b12616d85d67b8e |
| Linux ARM64 ELF | 96ef3c344d5d4bf9d4ccdcda93272c7d625044764d3772a413f02a2c3a9e38aa |
| ARM64 COFF | b129fdd1a6e34bba0698d60ea28b33fd0348256b52482f200e4477e56aa2b90b |

English PMK8350 PON and Chinese Mi 11 watchdog searches yielded no independent Venus firmware decoder. [Qualcomm guidance](https://docs.qualcomm.com/doc/80-70014-4/topic/pmic-developer-touchpoints.html) gives general context. [Linux](https://github.com/torvalds/linux/blob/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7/arch/arm64/boot/dts/qcom/pmk8350.dtsi#L100-L106) corroborates the provider address only. The [LineageOS source](https://github.com/LineageOS/android_kernel_xiaomi_sm8350/blob/931363f3efd2d583aa1efbfd391b3eb95bf00edd/drivers/soc/qcom/pmic-pon-log.c) shares MiCode blob 3a66d913de2f219edff3db8433dc65662bf94db4. Treat it as one lineage. Kernel parser and notifier are GPL-2.0-only, NVMEM core GPL-2.0, upstream DTS BSD-3-Clause. MiCode DTS redistribution terms remain unconfirmed. No upstream code or firmware is bundled.
