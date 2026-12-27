# P06 | Comparing battery temperature arithmetic

A synthetic raw word of `0xFFFFFFFF` yields zero under all three arithmetic models below. In the unsigned path the rounding addition wraps before division. **Agreement alone cannot establish a usable reading.** The [comparison](../../platform_checks/temperature/temperature.c) emits discrepancy and range flags only. It cannot classify firmware, establish whether a word is a sentinel, or supply a temperature to policy.

## Evidence and assumptions

The [battery response audit](battery-response.md) found that temperature is property 13 in the MiCode Venus source and 12 in the other SM8350 profile. Use the same isolated word as a hypothetical input to each calculation. This does not associate one frame with both properties. The [capacity audit](capacity.md) explains why build configuration also matters.

| Source branch | Comparison model |
| --- | --- |
| [MiCode getter](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L1548-L1556) with CONFIG_BQ_FUEL_GAUGE defined | Assign cached word to signed int and divide by 10 toward zero |
| Same getter, other branch | Convert to signed int, then round to nearest with ties away from zero |
| [Linux SM8350 callback](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L1375-L1450) | Decode little-endian to unsigned int, then round using unsigned arithmetic |

The model assumes 32-bit int and unsigned int and a bit-preserving two's-complement conversion on assignment or cast to int. This signed conversion for high-bit words is a target assumption. The MiCode [cache](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/power/supply/qti_battery_charger.c#L344-L349) uses u32. The [Linux status field](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/power/supply/qcom_battmgr.c#L271-L280) is unsigned. Both inspected rounding macros retain operand types. A positive divisor of 10 gives an adjustment of five. No kernel macro is compiled or executed. No assertion is made about the running build, valid input range or unit.

| Bit value | Detached observation |
| ---: | --- |
| 1 | Signed nearest and signed truncation differ. Only evaluated when bit 4 is clear |
| 2 | Unsigned rounded result differs from signed truncation |
| 4 | Signed rounding adjustment would exceed the signed 32-bit range |
| 8 | Unsigned rounding adjustment exceeds the unsigned 32-bit range |
| 16 | The raw high bit is set |

The helper widens before signed adjustment. It declines to assign a signed nearest result outside the 32-bit intermediate range. The unsigned branch widens for wrap detection and explicitly narrows before division. For `0xFFFFFFF6`, signed interpretations give −1 and unsigned gives 429496729, producing mask 18. For `0xFFFFFFFF` the mask is 24. A zero mask still requires independently identified firmware, direction and freshness, calibrated units, fault conventions, sensor identity and an authorized thermal protection contract. No output authorizes control.

## Reproduce

In the [pinned Linux environment](../reverse-review.md#run), run `python3 -B -m platform_checks.temperature.replay`. Append `--private SOURCE HEADERS` for private text comparisons. SOURCE needs just qti_battery_charger.c and qcom_battmgr.c from the [wired inventory](wired.md). HEADERS needs the three unmodified text files below. Driver files and power_supply.h carry GPL-2.0-only identifiers. The two macro headers carry GPL-2.0 identifiers. Only original checks, facts and hashes are distributed.

| Local file | Git blob |
| --- | --- |
| [kernel.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/kernel.h#L142-L151) | e9c86256b8c6bf7eee8957bc4776a1318a13f8ba |
| [power_supply.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/include/linux/power_supply.h#L243-L246) | 28f503e500dd1c94657fa3469c775ad9b41ae166 |
| [math.h](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/linux/math.h#L98-L107) | 0198c92cbe3ef56ee1e3a88c3fbf8f2fa5461bf6 |

The [replay](../../platform_checks/temperature/replay.py) checks pinned identities, selected declaration and conversion markers and agreement between the normalized macro bodies. Nine altered texts must fail. The test matrix preceded the helper. The Python oracle uses decimal residues and input intervals, with 4,096 seeded words and 512 boundary words around zero, the sign transition and the unsigned limit. All 4,608 inputs were distinct. Sanitized Linux x64 and QEMU AArch64 each detected 14 mutants with zero survivors. Restoration reproduced the guest ELF. The freestanding Windows ARM64 COFF has one external definition and no undefined symbols. No Windows link, driver runtime or device test occurred.

| Subject | SHA-256 |
| --- | --- |
| matrix.c | b3cbb250fcd00569eca71ca7adebc29e8d927f329f2dd3abcd649279bba01009 |
| temperature.c | 23746354da49f7ac70ac80dee7ec55e979a3d109b27289352dc635be53cb0a97 |
| oracle | 93d95572b317638ea540ae1793fccb0e878129dcbd883aaac203598221c5d38f |
| ELF | 9bfd994bba53ba85ffbe13c4ad3d2096be939e3c2332d92d9f4a4658093dccaf |
| COFF | 7c51a3d7848d4e1b07995e732cd0d024ad11d8f6d197a0f88720e8e0fde10c22 |
| Public stdout | 692baa90251a3e8cf3ceaa27da79bf09ad69b6893df9b7229bc4947d3c4c7fad |
| Private stdout | d9d934485db820e7a9294fc33324708fa85318a0b3ed932aca275f007d6b0732 |
