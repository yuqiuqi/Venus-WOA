# V05 and S06 | What SEN2 placement describes

The shared [Aloha Venus DSDT](https://github.com/Project-Aloha/mu_aloha_platforms/blob/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e/Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/ACPI/DSDT.aml) declares SEN2 with the **laptop lid bit set**, top panel and zero shape rotation. Do not transfer that placement into a Mi 11 driver. The same DSDT blob e7c630f0f708d5905a49ab98d46fd7ce0f438fc0 appears under Haydn. The [conditional model match](sensor-models.md) supplies no installation evidence.

## Physical location versus motion

[ACPI 6.6 section 6.1.8](https://uefi.org/specs/ACPI/6.6/06_Device_Configuration.html) defines Lid for a laptop lid, distinguishes a handheld's display-bearing front from its top and describes Rotation as a clockwise shape rotation in 45 degree steps. [ACPICA field definitions](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/include/acpi/acbuffer.h#L121-L207) (blob cbc9aeabcd997a6103fd09c05d84a6a03e9a228c, BSD-3-Clause OR GPL-2.0) independently locate the fields. The ACPI table describes 16-bit offsets but prints a 32-bit absence value. We compare the raw halves without assigning distances.

The [C comparator](../../integration/location.c) accepts a detached 20-byte revision 2 buffer. Its nonnegative result sets these bits on differences from the reference.

| Result bit | ACPI bit offset | Field | SEN2 observation |
| ---: | ---: | --- | --- |
| 0 | 64 | Visible | 0 |
| 1 | 66 | Lid | 1 |
| 2 | 67 | Panel | 0, top |
| 3 | 74 | Shape | 7, unknown |
| 4 | 115 | Rotation | 0 |
| 5 | 128 | Vertical offset | 0xffff |
| 6 | 144 | Horizontal offset | 0xffff |

Null, wrong length, wrong revision, panel above 6, shape above 8, rotation above 7 or nonzero reserved bits 124–127 return −1. Other fields are outside this projection. Zero means only agreement on the selected fields. Never feed AML to this function.

The [private replay](../../integration/location.py) verifies the [pinned inputs](ufs-storage.md), the sensor alias and IDs and iASL's named fields before comparing the reference buffer at byte 81260 by its absolute bit positions. This offset is specific to the pinned file. It also looks for the exact property name mount-matrix in the Aloha Android tree and all three stock-derived trees. None contains it. That narrow negative does not rule out placement in another registry, firmware or service.

[Microsoft's sensor axes](https://learn.microsoft.com/en-us/windows/uwp/devices-sensors/sensor-orientation) depend on the device reference frame. [SensorExplorer](https://learn.microsoft.com/en-us/windows-hardware/drivers/sensors/testing-sensor-explorer) treats orientation testing and display rotation lock separately. The [Linux mounting matrix discussion](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/Documentation/devicetree/bindings/iio/mount-matrix.txt#L1-L30) illustrates sensor and device frames and explicitly raises convention questions. None establishes a Venus transform. Require authorized axis order, handedness, sign and calibration evidence for the installed component and independent observations in known poses.

## Grip and motion leads

[Xiaomi's global Mi 11 specifications](https://www.mi.com/global/product/mi-11/specs/) mention accelerometer, gyroscope and hardware mistouch sensing. This does not identify a grip event source. The [LineageOS Venus inventory](https://github.com/LineageOS/android_device_xiaomi_venus/blob/de881b6a9800baea0853464854ab8cd7bb6a950e/proprietary-files.txt#L572-L637) (blob e0a03480313065a203edaec702bb820fd0189229) names LSM6DSO, device orientation, rotation vector, hand detection, SAR algorithms and both SX932x and SX933x configurations. Its [source note](https://github.com/LineageOS/android_device_xiaomi_venus/blob/de881b6a9800baea0853464854ab8cd7bb6a950e/proprietary-files.txt#L1) says OS2.0.3.0.UKBMIXM for unpinned items. The stock trees here derive from OS2.0.6.0.UKBCNXM. Filenames cannot select a chip, establish which configurations load, or equate SAR proximity to grip.

Even the upstream Linux [SX9324 identity callback](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/iio/proximity/sx9324.c#L1038-L1047) (blob c7b2d03c23bced8539f0014c48e9ce6c426a2b96, GPL-2.0) assumes the device tree identification. It does not read back a chip ID there. Require exact controller and firmware identity, channel semantics and a documented grip event transport before decoding. All new code is original. Only factual leads from the inventory are used. No redistribution grant is assumed for the inventory or its payloads. No vendor configuration was fetched or applied.

## Replay

Run `python3 -B -m integration.location` in the [Linux environment](arm64-layout.md). With private inputs and iASL 20250404 also run `python3 -B -m integration.location --private SAMPLES MERGED` as in the [finger audit](finger.md). The first compile stopped at the missing header. Public tests use 3,233 synthetic rows including 160 single-bit changes, the panel, shape and rotation Cartesian product, and 1,024 seeded cases. The oracle rejects 2,309 rows. The private test adds one matching row from the disassembly input. The [fixture](../../integration/test_location.c) also checks null and length boundaries.

Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Clang 19.1.7 Linux AArch64 under QEMU user 10.0.13 each caught all 17 temporary mutations and passed after restoration. The freestanding Windows ARM64 object defines venus_location with no undefined symbols. This separate check leaves the [fixed archive](library.md), WDK, Windows runtime and physical ledger gates unchanged.

| Subject | SHA-256 |
| --- | --- |
| C | fab5bc4acdf111edfd6ebb74c6621b4c122646dd018be0e4db98b1ed8ad4c21c |
| Reference buffer | 9b672188fec14f2d495572c4aa78a158174f6e99031ff3374e5682b41c47ce06 |
| Public Linux AArch64 ELF | 66d3bc61797eee3d2aff9792009a3775e1880aacab833b207b6f4fa0432fc2aa |
| ARM64 COFF | bad883d076e73281e62663d21129234c58457a44341f4883f663aabf60641788 |
| Public stdout | 023de1886921b5cc8e3db42fa616b3b66897c2661aa2b8714e92abf167ed623c |
| Private stdout | b93e6f139d199160abc822cc38c77c8a9d9c9d71352fce0bb8abae394b6128a8 |
