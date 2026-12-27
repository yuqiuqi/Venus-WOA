# P07 | Thermal map identity and registration order

Across the pinned Aloha Android reference and all three OS2.0.6.0.UKBCNXM overlay 27 merges, **98 maps connect 32 zones to 30 distinct cooling targets**. Their resolved relationships match. The order of two zones that share one sensor differs.

## Why registration is unresolved

[TM7 channel 68](tm7.md) appears first under xo-therm-step in the reference and under xo_therm in each merge. Ten maps belong to xo-therm-step and none to xo_therm. In the pinned Linux [generic path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/of-thermal.c#L1129-L1165), registration exits after the first matching provider and ID. The [CONFIG_QTI_THERMAL path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/of-thermal.c#L899-L980) can consider multiple zones. This makes the build configuration and actual installed tree order essential. No runtime loss of cooling is established.

A separate battery_cdev map connects pm8350b_tz and its local trip0 to the battery charger below PMIC GLINK. Its sensor points to the [PM8350B temperature alarm](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/qcom-spmi-temp-alarm.c#L516), distinct from the ADC TM7 references. The [battery descriptor](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1615-L1624) advertises a cooling-related property. The [registration path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1693-L1698) uses the parent device. The power supply core [defers registration](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/power_supply_core.c#L141-L159), and its [thermal branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/power_supply_core.c#L1019-L1047) associates a qualifying cooler with the parent node. The deferred call does not check the cooler registration return value. A declared map or a registered power supply alone cannot prove cooler registration, event delivery or safe charging.

MiCode Xiaomi_Kernel_OpenSource revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 provides interpretive references only. Git blobs are dc7b12954cd22fddc1b9f5d4df4ea550b8766b11 for of-thermal.c (SPDX GPL-2.0), d054ac99fd1e1654d7b9a800f58fb29a90e9134c for qcom-spmi-temp-alarm.c, ce0db5a32b882bf84f9e103d1d9ceacb3a189c25 for qti_battery_charger.c and f3319567d570345b6a6b079d1011ff74731ebb50 for power_supply_core.c (last three GPL-2.0-only). No upstream code or private tables are packaged.

## Reproduce

Use Python 3.12.16 on Linux from a trusted checkout. Public fixtures cover all six assignments of three handles, reversed declaration order, unrelated providers, wrong IDs, malformed references and cross-zone trips. Six disposable mutations must each fail the intended assertion.

```sh
set -eu
python3 -B -m unittest discover -s tests -p check_cooling.py
python3 -B tests/mutate_cooling.py
```

For authorized private inputs run `python3 -B -m tools.cooling_graph SAMPLES MERGED`. Supply the [reference DTB](../../tools/ufs.py) in SAMPLES and [m0.dtb through m2.dtb](../../tools/boot.py) in MERGED. The CLI checks all file pins. Its narrow profile requires a single cooling specifier per map and checks the [local trip and provider width](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/of-thermal.c#L1324-L1364). It checks explicit status on selected nodes only. It does not model inherited availability or parse general DT bindings.

The topology digest covers sorted map paths, sensor paths and argument lists, local trip paths and target paths. It excludes thermal limits, cooling states and policy. The two alias positions are checked separately. An independent DTC 1.7.2 fdtget read of the selected properties, destination handles and zone order reproduced the same digest in each tree. Topology SHA-256 is ae39d2a024696ed68803c2e4f94ab4738686947eb94e096c1e99f194131d561a. Four-view JSON SHA-256 is e5810f33ceb20184554dcaba79e1913a2acbe8ddfc5ed756d4a6b44f23310e94.

This is a static Python check only. P07 still needs effective configuration, firmware ownership, calibrated sensor identity, a Windows notification contract and authorized fault-response evidence. All protections and physical gates remain unchanged.
