# P01 | Comparing capacity readings before display

With a synthetic raw value of 9,999, one Venus source path reports 99 and the other reports 100. The [offline helper](../../platform_checks/capacity/capacity.c) returns -2 for this case. It never chooses a build variant from a sample.

## Input and result

Use the [battery response contract](battery-response.md) for one isolated MiCode-profile trace. Its caller must provide readable spans, known ABI and channel, direction, uninterrupted session and trustworthy timing. The helper requires the capacity-pending label and delegates validation to the unchanged [scalar parser](../../tools/battery.c). A matching temperature trace is still invalid here.

* -1 rejects invalid evidence or values outside the synthetic range 0 through 10,000 hundredths of a percent. This bound is test policy. No clamping or wraparound is allowed.
* -2 records disagreement between truncation and nearest rounding with ties upward.
* 0 through 100 records only a shared whole percentage before any override.

Neither agreement nor an [event](battery-events.md) proves a current reading. A replay of an otherwise valid complete trace cannot be detected here. No sample establishes firmware identity, remaining energy, battery health or a safe control threshold. Windows battery-class reporting still requires a verified gauge profile, units, service restart and response correlation evidence.

## Source evidence

The [MiCode charger](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1536-L1547) truncates when CONFIG_BQ_FUEL_GAUGE is defined and otherwise uses [nearest rounding](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/kernel.h#L142-L151). A separate fake state-of-charge override is excluded. The [Linux property callback](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L1428-L1430) truncates. Both charger sources are GPL-2.0-only and their blob IDs are in the [dispatch report](battery-events.md).

For a hypothetical Venus ARM64 configuration request, the [generator](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/gki/generate_defconfig.sh#L56-L94) uses the [fragment paths](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/gki/envsetup.sh#L19-L35). The QGKI path [converts module requests to built-ins](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/gki/fragment_allyesconfig.sh) in the GKI fragment before applying the QGKI fragment. The [merge script](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/kconfig/merge_config.sh#L128-L154) defaults to allowing later module overrides. Reading the [base](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/gki_defconfig), [GKI](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/venus_GKI.config#L71-L76), [QGKI](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/venus_QGKI.config#L281-L285) and optional [debugfs](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/arch/arm64/configs/vendor/debugfs.config) inputs gives these requests.

| Variant | QTI_PMIC_GLINK | QTI_BATTERY_CHARGER | BQ_FUEL_GAUGE |
| --- | --- | --- | --- |
| Venus GKI | m | m | Unspecified |
| Venus QGKI | y | m | y |

The [gauge option](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/Kconfig#L427-L431) is tristate and depends on PMIC GLINK. A module definition gets a [different macro suffix](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/scripts/kconfig/confdata.c#L648-L663). These fragments do not prove the generated configuration or the shipped build. Only interface facts were used from the [kernel tree](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/COPYING). No upstream script ran and no kernel source is bundled.

## Replay

Run `python3 -B -m platform_checks.capacity.replay` in the [pinned environment](aggregate.md). The initial replay stopped at the missing helper. After implementation the [matrix](../../platform_checks/capacity/matrix.c) checked all 65,536 unsigned 16-bit values through complete synthetic frames, high-bit probes, UINT32_MAX, trace substitutions, individual non-value bit flips, nulls, length and timeout boundaries. A Python decimal oracle marks 5,000 of 10,001 in-range inputs as ambiguous. Ten disposable mutations were caught on both Linux x64 with GCC sanitizers and QEMU Linux AArch64 user mode. Restored runs passed.

The Windows-target capacity object references only venus_battery_sample. The pinned parser satisfies it in a freestanding two-object diagnostic DLL with one export, no imports and no entry point. No image was loaded. This leaves the separate [eight-object link](../implementation-gates.md), WDK, Windows runtime and physical gates unchanged.

| Artifact | SHA-256 |
| --- | --- |
| capacity.c | `03131b160cb888ec4c4454aaad362123d56b0cdcddd526c19a9b58657ad200e6` |
| Linux ARM64 ELF | `06dc21c936c3ad1f44f6ce9721d50d3b2332b5170d57857b3fe2534ab270faf9` |
| Parser COFF | `ed12f811b952037a31294bf775c4345fde2a7911b82b0dbb91ea88b93e882438` |
| Capacity COFF | `206ef4befdd2a0eebaf68555e8ede4605f0e0b62d9d9e333db7d80d092530bc2` |
| ARM64 PE | `73fdfb6ae61ec656565d88d40c7c5d8582d18af4ff5429dff7c8034be0d06db2` |
| Replay stdout | `3a54ec2fb3c28aa0c3306dc75ab5bcdea1a57d3cf333f15f63457614d57d6069` |
