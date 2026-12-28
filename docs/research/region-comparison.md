# V04 and E01 | Comparing the two coordinate paths

**The four trees agree on one rectangle. Neither alternate overlaps it
when compared directly.** This is a test of numeric coordinates. It
cannot identify the active region, establish a physical transform or
select calibration for a Windows driver.

## What the Xiaomi source actually compares

The [long-press replay](long-press.md) pins the source and board inputs.
The following links use MiCode revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69.
The GPL version 2 source and ST notices remain upstream. Only observations,
original tests and synthetic inputs are supplied.

* The [parser](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L7232-L7276)
  reads axis maxima, reversal flags and the board rectangle. Each pinned
  touchscreen declares 1440 × 3200, support-fod and neither swap property.
  The [linked panel timings](panel-selection.md) have the same numeric
  dimensions. The simulator default still differs.
* The [pointer path](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3647-L3667)
  unpacks two 12-bit coordinates, clamps to the declared maxima and can
  reflect either axis. The [region check and save](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3724-L3732)
  use those coordinates. Our [ordinary finger subset](finger.md)
  instead rejects values at or beyond the maxima, consistent with the
  [declared position ranges](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L8092-L8097).
* The [gesture branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4212-L4237)
  checks saved coordinates when awake under additional conditions.
  When asleep it compares the gesture words directly. No rescaling
  appears in those comparisons. Firmware units and any upstream transform
  remain unknown. The raw words are insufficient for Windows positioning.
* [Two alternate assignments](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3175-L3192)
  can replace the parsed rectangle. Source presence does not prove either
  path ran on Venus. The [predicate](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L3577-L3585)
  excludes both ends on both axes.

| Declaration | Left, top | Width, height | Interior grid points |
| --- | --- | --- | ---: |
| Four tree inputs | 588, 2358 | 264, 264 | 69,169 |
| First source alternative | 342, 1742 | 396, 329 | 129,560 |
| Second source alternative | 426, 1803 | 228, 228 | 51,529 |

The second alternative lies entirely within the first. The first ends
before Y 2071 and the tree interior starts at Y 2359. No evidence here
justifies rescaling either alternative. Resolving the discrepancy needs
an authorized board-specific configuration trace and an explicit
coordinate convention for each path. No sensor data or biometric checks
are needed for this offline comparison.

## Replay

```sh
python3 -B -m validation.region.replay
python3 -B -m validation.region.replay --private SAMPLES MERGED SOURCES
```

Use the same private inputs as the long-press replay. The private pass
checks source markers, [panel references](../../platform_checks/selection.py)
and board properties. It rejects 20 synthetic property changes.
The first standalone compile lacked the generated axes.inc. The
[replay](../../validation/region/replay.py) generates independent axis
membership masks with Python ranges. The [C test](../../validation/region/grid.c)
compares strict inequalities against their intersection at every grid
point. It feeds the same numeric X and Y into two different synthetic
encodings. These are independent samples, never a claim that two events
belong to the same contact.

Across 16,777,216 pairs the raw decoder preserved both words. The
finger decoder agreed inside the 4,608,000-point grid and rejected the
remaining 12,169,216 pairs. This exhausts two 12-bit axes only. It does
not exhaust the 16-bit gesture space or other event fields.

Python 3.12.16, Linux x64 GCC 14.2.0 with undefined behavior, strict bounds
and object-size checks, LLVM 19.1.7 and QEMU AArch64 user 10.0.13.
Both executions caught all eight mutants and passed after restoration.
Test code only. No new Windows build, hardware access or ledger change.

SHA-256 in this environment

```text
6fc8e34f05b94bb3eba2b6dfd9b0986a1896b293a74b7487d2e4fd6947e48d30  stdout.public
e6897be500f54f4fa848a63e1da27dc1de62403a53f81b781fdd0ed691aa4d66  stdout.private
c194d3360d0127d78e833b0fbd311032e2825de329c70b6acc1672b7fd8a71e2  grid.c
33533542c7935f279b1c94881fc51d719506f28d6779e06f6ef7cc52378e0663  replay.py
0a365fcc9c399e37c56153c9ff84490610dc97039b736c931b0c5bf0cc8fed24  axes.inc
a548d25c3c0c41b8e5f7c8d58aaa8397ae7c64aedbd937b17b04e7289682044a  ARM64 ELF
```
