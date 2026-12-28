# V04 and E01 | Long-press fields across FIFO records

**A skip is insufficient evidence of a complete gesture.** With clear
history a lone 53 02 18 record (hex) arms the [palm model](palm-events.md)
to skip one record on that path. The conditional Xiaomi long-press
handler also uses bytes from the following record. This passive decoder
requires that record in the same detached batch. It never stitches two
reads from different batches.

## Source evidence

The [replay](../../validation/press/replay.py) inherits the five pinned
MiCode blobs and four board checks from the palm replay. At Xiaomi
revision 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69 the [header](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.h#L77-L97)
defines FTS_FOD_AREA_REPORT and GESTURE_MODE. The [gesture ID](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts_lib/ftsSoftware.h#L166)
is 0x18. The [user report dispatch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4415-L4440)
can reach the [long-press branch](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/input/touchscreen/fts_spi/fts.c#L4207-L4274).
The code reads little-endian X and Y at offsets 3 and 5, then area and
overlap at offsets 8 and 10 when fingerprint reporting is enabled.
The latter words can reach width major and minor. The position used
for reporting can depend on sleep state and saved coordinates.
These are selected source observations. The build flags, enablement,
controller protocol and runtime state are unknown. The C source and
fts.h carry GPL version 2 notices with ST wording. No redistribution
rights assumed for other headers or board inputs. Only original code,
synthetic data and interface facts are supplied.

## Local contract

[venus_press_decode](../../validation/press/press.h) first requires the
palm model's detached batch contract, including its restricted dispatch
classes. Supply known starting state and path, with no inherited skip
on the selected path. Before the first dispatched stop require exactly
one marker followed by a whole record. The continuation can look like
a stop, status or another marker. It is data and never dispatched.
Bytes beyond a dispatched stop are ignored. A second dispatched marker,
incomplete pair or unknown dispatched class rejects the observation.
These restrictions are conservative local choices. No continuation
signature or integrity check is known. A syntactically valid pair alone
cannot prove the records belong together.

Return zero and the four raw unsigned words on success, otherwise -1
without output changes. No history update, scaling, contact attribution,
fingerprint acquisition or authentication. Keep the [SPI conflicts](finger.md)
and [biometric stack dependency](../offline-ledger.tsv) open.

## Reproduce

```sh
python3 -B -m validation.press.replay
python3 -B -m validation.press.replay --private SAMPLES MERGED SOURCES
```

Private inputs follow the palm replay. The initial compile lacked press.h.
After implementation Python 3.12.16 seed 155 generated 11,588 cases
with 6,375 rejections. A regular expression over record kinds selects
the pair independently of C control flow. Python struct decodes the words.
Tests cover all four-token sequences of lengths one through six over the
palm alphabet, both paths across all histories on a shared fixture,
byte sweeps, all pair positions through 32 records, length faults and
random batches. Direct checks include a lone marker, invalid paths,
null pointers and SIZE_MAX.

Linux x64 GCC 14.2.0 with undefined behavior, strict bounds and object-size
checks and LLVM 19.1.7 under QEMU AArch64 user 10.0.13 agreed. Both killed
11 of 11 mutants and passed again after restoration. Freestanding Windows
ARM64 objects linked into a temporary no-entry PE with two exports and
no imports. No WDK build, Windows execution or physical acceptance.

SHA-256 in this environment

```text
ca8ec219e5f63c065cdea08b3768c2a18126ca9b17a07d2c9a876c801cbd65a2  stdout.public
7dbfd70fa6c3b14c02e96120dc9e393aa3d3363787c1a4664cce846e0eff1a67  stdout.private
9427768bdd6d09430fc8ad02c6c0b7f67a3927dfb4ed0bc0143bae30c528b67c  press.c
9e80af6cd596e86bea98f75b9dd62a80b542b19b79b8884c058ca64d621d1fcf  press.h
99e1e51f5d7538824df5f2fb60f6723ca410740e60e628070952bed6068f867a  replay.py
e0f78e75b480d8001cc04534de20f72eb34dbf45cc4aed8c0b222b895da0d382  test_press.c
a47e8dc0e28e83fa1280b40447a546f98f2ce7e2da857821cbb3fdf19d57e2a2  frames.inc
8879af4152623107122385ede4fe2a5ae18c02b1578791e041428ad4b3d5cd6f  ARM64 ELF
75d85b477b8c60fc78cf74e29c6c358e5dfad40b807fac495245d534fc63f171  palm.obj
9046930b9629e8c252e3b6b4ad4fa2647eef9617f763d321437f5b85870e2859  press.obj
a2ec98f14b7863fbf554963cf548eb097abd27d4d1a50f930a9614e9ebd68160  ARM64 PE
```
