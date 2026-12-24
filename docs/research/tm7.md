# P06 | ADC TM7 thermal channel identity

**Physical placement remains unknown.** The thermal zones and ADC labels in these Android device trees use different names. Do not choose a port, wireless charging, battery or safety input by matching strings. No thresholds, temperature conversion or policy are derived here.

| Zone | Virtual ID | SID / channel | VADC label | TM child position, reference / merged |
| --- | ---: | --- | --- | --- |
| laser_therm0 | 324 | 1 / 68 | pm8350_msm_therm | 0 / 7 |
| conn_therm | 839 | 3 / 71 | pm8350_cam_flash_therm | 1 / 6 |
| cam_therm1 | 326 | 1 / 70 | pm8350_hot_pocket_therm | 2 / 5 |
| quiet_therm | 327 | 1 / 71 | pm8350_wide_rfc_therm | 3 / 4 |
| pa_therm1 | 1099 | 4 / 75 | pm8350b_rear_tof_therm | 4 / 3 |
| wireless_therm | 843 | 3 / 75 | pm8350b_usb_conn_therm | 5 / 2 |
| wifi_therm | 842 | 3 / 74 | pm8350b_wl_chg_therm | 6 / 1 |
| xo-therm-step and xo_therm | 68 | 0 / 68 | pmk8350_xo_therm | 7 / 0 |

Channels **68, 71 and 75** each occur under two different SPMI slave IDs (SIDs). ID 68 has two zone references and a monitor child named pmk8350_wl_chg_therm. The three stock-derived merges reverse the monitor child order compared with the Aloha reference. All four trees agree on the full IDs. A second reader (DTC 1.7.2 fdtget) confirmed the nine references, the eight io-channels pairs and the selected VADC labels. The three merges share overlay 27.

## Source interpretation

MiCode Xiaomi_Kernel_OpenSource revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 supplies the following independent evidence. Only original comparison code and synthetic examples are included here.

- [adc-tm.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/adc-tm.h#L32-L34), Git blob 20bdee9a58f750f3100a12e2d76f00560ac9dd4c, GPL-2.0-only, packs the SID above the channel byte.
- [adc-tm.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/adc-tm.c#L193-L199), f9dae59953ae76bad04c0461cfcac2117391ccc6, GPL-2.0-only, [splits child IDs](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/adc-tm.c#L254-L272), [assigns the enumeration index and checks both fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/adc-tm.c#L331-L373). [Kernel clients](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/adc-tm.c#L318-L319) are excluded from the [thermal registration branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/adc-tm.c#L99-L113).
- [qcom-spmi-adc5.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iio/adc/qcom-spmi-adc5.c#L520-L534), 2a809a70803b197692d2426f88a3884cf34b908a, SPDX GPL-2.0, translates the virtual ID and [exposes both fields](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/iio/adc/qcom-spmi-adc5.c#L1037-L1038).

The private reader resolves the selected TM and VADC phandles and checks direct children, labels, zone references and monitor order. The C helper accepts exactly the eight selected host-order IDs in any order. It validates the complete list before returning a zero-based position for one SID and channel. A negative result rejects the query or inventory. Positions describe input records only. Neither the installed order nor runtime registration of both aliases is established.

## Reproduction

Run `python3 -B -m tools.tm7` on Linux x64 with Python 3.12.16, GCC 14.2.0, LLVM/Clang/LLD 19.1.7 and QEMU user 10.0.13. Authorized private replay adds `--private SAMPLES MERGED` for [venus-android.dtb](../../tools/ufs.py) and the [three merged m0.dtb through m2.dtb](../../tools/boot.py) from OS2.0.6.0.UKBCNXM.

Each run checks all eight queries in all 40,320 permutations, null and invalid sizes and 3,064 generated rows against a Python dictionary oracle. Private replay adds 36 zone rows and 12 altered graphs per tree. The x64 sanitizer and Linux ARM64 user-mode runs both reject 12 of 12 disposable mutants, including lost SID bits and premature return. Restored code is retested.

| SHA-256 | Value |
| --- | --- |
| C source | d02822a37cb7e43e9de5a82a0a087c556904dc89db149f6572b0ccd226f14fef |
| Public generated rows | 6db673e36edbe1442efaf375f0e63a1a9e5630a1da2c162a9bdb790def36cda8 |
| Extended rows | a13f55ee166bc64c37332248a1c0e7ad99fde10344fb001031f4dcbba9c74a51 |
| ARM64 COFF helper | 8a5daec037563d5e748eaa3c458e0e3c3381e15d7c7d9fd36a6da92e704b751e |

No WDK link, Windows execution, sensor sampling or physical validation. Require authorized board routing, thermistor placement, calibrated transfer functions, firmware ownership and fail-safe behavior before interpreting measurements. Preserve the [ledger](../offline-ledger.tsv) and all charging and thermal protections.
