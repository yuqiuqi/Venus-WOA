# P06 and P07 | Ambiguous PMIC alarm readings

A report of 37000 millidegrees Celsius can match an initialization default, a processed ADC sample and a cached stage estimate simultaneously. For example, the [offline comparator](../../validation/alarm/alarm.c) returns 27 (1 + 2 + 8 + 16) for arguments (37000, 37000, 37000, 0, 0, 0, 39000). Reject temperature alone as proof of sensor readiness. No output authorizes power, cooling or charging decisions.

## Evidence

The [Venus cooling map audit](cooling-graph.md) traces pm8350b_tz to a temperature alarm. This is separate from [battery GLINK arithmetic](temperature.md). No private inventory was replayed here. The following GPL-2.0-only Linux sources provide behavioral references for original code. They share lineage. Neither identifies the deployed OS2 implementation.

- [MiCode Venus Android R](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/thermal/qcom/qcom-spmi-temp-alarm.c#L155-L238), Git blob d054ac99fd1e1654d7b9a800f58fb29a90e9134c. See also lines 66–69 and 119–125. With an ADC, a positive decoded floor above the processed sample replaces the sample.
- [Upstream Linux](https://github.com/torvalds/linux/blob/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7/drivers/thermal/qcom/qcom-spmi-temp-alarm.c#L249-L307), Git blob 9fb63fa36fa7309dd722f5a9d9a985a589c10e89. See also lines 86, 121 and 181–187. The processed sample passes through directly. Both profiles can return 37000 before initialization. Without an ADC, both use stage transitions and stored history.

## Detached comparison

Supply alternative hypotheses for a single report, with signed 32-bit millidegree quantities. The caller must independently establish sensor identity, capture epoch, freshness, successful calls, initialization, ADC presence and path-specific state before attributing any match. Missing evidence stays unknown. Use synthetic alternatives for exploration only. Never fill gaps with assumed device values. The local arithmetic profile assumes serialized observations without competing updates or failed reads.

Arguments in order are the report, hypothetical processed ADC value, previous stored no-ADC temperature, current stage boundary, previous and current unsigned logical stages (0 through 3), and next stage boundary. Use decoded logical stages after any subtype mapping. Stage zero requires a zero current boundary, other stages a positive one. Stage three requires a zero next boundary, otherwise the next boundary must exceed the current one. The boundaries must come from the specific profile under comparison. No threshold table, raw register decoding, calibration or control is provided.

Return -1 for malformed stage or boundary inputs or an unrepresentable rising estimate. Check this before inspecting bits. Zero means no modeled match. Positive results retain every matching alternative.

| Bit value | Hypothesis |
|---|---|
| 1 | Pre-initialization default |
| 2 | Upstream ADC sample |
| 4 | MiCode replacement by the positive current boundary |
| 8 | MiCode ADC sample unchanged, including equality |
| 16 | No ADC, unchanged stage and cached value |
| 32 | No ADC, rising stage and current boundary plus 2000 |
| 64 | No ADC, falling stage and next boundary minus 2000 |

## Public replay

Run from the root in the [trusted Linux environment](../reverse-review.md) with Python 3.12.16, GCC and gcov 14.2.0, LLVM 19.1.7 and QEMU user mode 10.0.13.

```sh
set -eu
grep -E '^[a-f0-9]{64}  validation/alarm/' docs/research/alarm-origin.md | sha256sum -c -
python3 -B -m validation.alarm.replay
```

The [Python oracle](../../validation/alarm/replay.py) enumerates collisions, the 16 transition pairs, invalid shapes and signed limits, then varies alternatives with seed 8350. The [client](../../validation/alarm/test_alarm.c) compares 3197 rows per target. GCC sanitizer x64 and Linux ARM64 under QEMU agreed. All 16 disposable mutants produced the intended mismatch (exit 73) on each target. Zero survived. Restored guest hash matched. Separate native gcov measured 21/21 executable lines and 42/42 branches taken in alarm.c. The freestanding Windows ARM64 COFF has the expected symbol and no undefined symbols. WDK linking, Windows execution, installed calibration, actual protection and physical acceptance remain unverified.

```text
dfd252196b90d6239dafa178e27d61115384dd51b22ea3dbe09998265f6fef2f  validation/alarm/alarm.c
171dd6139568932e9775219a1f3558ee59aa9301a0aaae50ed670383939a2ae7  validation/alarm/replay.py
c3256d80962883055432226c6d89f311c670fbbe09b99e53f581925c09b170a7  validation/alarm/test_alarm.c
d626585660d1fae7da4b072d02df147d3998d825a6f11ee03ba795a9ddee0684  cases.inc
21c8c1ce6dad1f250f57bf3e185c7e6d8d6d10fac18915e31da8b8e09225a39e  Linux ARM64 ELF
45da157fb43e613e647e86b7ab0fe4d96edb4fec689f760593ba120d8ad93e01  Windows ARM64 COFF
```
