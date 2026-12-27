# C01–C06 | Camera slot capability comparison

**Slot IDs describe connections.** The four trees agree on four distinct projections of the Android capability record. These projections cannot identify an optical module, determine facing, certify a secure path or establish Windows capture, focus, stabilization or flash operation.

| Slot | CCI controller / master | Pitch / roll / yaw | Actuator | EEPROM | OIS | Flash | CSI PHY |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 / 1 | 0 / 90 / 180 | 0 | 0 | 0 | 0 | 2 |
| 1 | 0 / 0 | 0 / 270 / 0 | absent | 1 | absent | absent | 5 |
| 2 | 1 / 1 | 0 / 90 / 180 | absent | 2 | absent | 1 | 3 |
| 3 | 1 / 0 | 0 / 90 / 180 | 1 | 3 | absent | 2 | 4 |

## Evidence

The [earlier slot routes](platform-profile.md) and [generic ACPI camera resources](audio-radio.md) remain the baseline. The private replay resolves phandles by provider identity and cell-index, verifies CCI and CSI PHY references and enabled declarations, and compares all fields with the synthetic fixture. The table is keyed by slot, independent of device-tree traversal order.

Source interpretation from MiCode Xiaomi_Kernel_OpenSource 7db0abb6726f611eedbbe92bbf8a4291c0dcdb69. The following files are GPL-2.0-only with the Linux syscall exception on the UAPI header. The citations were checked manually. No kernel implementation, tables, captures or calibration data are distributed.

- [UAPI field order](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/include/uapi/camera/media/cam_sensor.h#L19-L44), Git blob 24006dbb16ff2179fa27004e761c8991edc2b6fd. Ten packed unsigned 32-bit words. The comparison targets little-endian ARM64.
- [SoC index](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_utils/cam_soc_util.c#L1234-L1244), db2dd9dd77f2b968e3bab8be1f784ab81d5950c8. The sensor node's cell-index supplies the slot.
- [Signed subdevice IDs](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_sensor_module/cam_sensor_utils/cam_sensor_cmn_header.h#L376-L379), 25ab72ae6069b01771725250344b24918e1d3432. [Link resolution and angles](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_sensor_module/cam_sensor/cam_sensor_soc.c#L18-L205), 2c25ee0aa6f0433ef9e2e912f31e979761f0892d. An absent optional link leaves −1, which converts to 0xffffffff in the unsigned field. ID zero is meaningful. The audit requires explicit angle and CCI values in this profile.
- [Capability population](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_sensor_module/cam_sensor/cam_sensor_core.c#L600-L619) and [query copy](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/techpack/camera/drivers/cam_sensor_module/cam_sensor/cam_sensor_core.c#L940-L949), 3aaff9ab85f69a24b540cda1e16e8a93829b29e4. The secure field is assigned zero in this source. It provides no authority to access a protected camera.

## Passive contract

`venus_camera_diff` takes a readable copy of exactly 40 bytes and a separately expected slot from 0 to 3. It returns −1 for null, invalid size or invalid expected slot. Otherwise bits 0 through 9 identify mismatches in slot, secure field, pitch, roll, yaw, actuator, EEPROM, OIS, flash and CSI PHY order. CCI is a DT cross-check outside the record. Zero means field equality only. No device calls or interpretation of camera commands. A native binding still needs authorized module identities, lens assignments, sensor and CSI lane descriptions, ISP interface, calibration rights, verified accessory ownership and a supported Windows camera stack.

## Replay

Use the [combined build environment](platform-probe.md). The final optional command uses trusted private inputs venus-android.dtb and m0.dtb through m2.dtb from the [OS2.0.6.0.UKBCNXM overlay comparison](tm7.md).

~~~sh
set -eu
python3 -B -m unittest discover -s tests -p check_camera.py
python3 -B -m tools.camera
python3 -B -m tools.camera --private SAMPLES MERGED
~~~

Two Python tests cover reversed traversal and 11 invalid graph cases. The C client checks four synthetic records and, in private replay, 16 additional DT projections. For each it checks lengths, invalid slots, all 320 single-bit flips, all 1024 field masks and all four target slots. First the stricter slot-bound mutant triggered a cross-slot failure before the direct slot test. Moving cross-slot checks after all primary checks made the failing case explicit. Sanitized Linux x64 and QEMU AArch64 user mode each detected all nine final mutants, zero survivors. Restored guest hashes matched.

| SHA-256 | Value |
| --- | --- |
| tools/camera.c | 69b306ba4e7ac4127ce4b133af170d73eea2dcc8213a1ac37d3a9c2b6ef808a7 |
| Synthetic include | 6bdf65b4d62c79c5b4b4ebe80f3510b6dffecaa71417b6f874051a7a36d382e2 |
| Synthetic Linux ARM64 ELF | 9d4520b947b265c67073c0cd5420d3a6315d7e6428f1e8b9bc26c5789b6ffee6 |
| Private include | be71a1596f53f246fc94638fe4eabfd3ca98edfdea30650f252833e51176aac5 |
| Private Linux ARM64 ELF | 2442dbcbfd26e82ea0dec010a769246ac2ba4d4a7990da734814689b93f21efb |
| Windows ARM64 freestanding COFF | d55afd0b39bffb7cf875dabb45346db55f7906b824d574755559b2d98d5f488d |

The combined Windows link remains blocked. No WDK driver, Windows execution, camera model or physical test.
