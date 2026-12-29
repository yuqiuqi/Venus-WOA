# C01–C05 | Camera supply identity across CAMP and the stock tree

Keep the consumer path and PMIC instance in the binding key. A lookup by
supply name alone would combine the sensor and OIS on slot 0 with a
different actuator rail. The [slot audit](camera.md) ties actuator 1 to
slot 3. The numbering below describes declarations only.

| PM8008I output | Named supply | Direct consumers in the selected projection |
| --- | --- | --- |
| L1 | cam_vdig | Sensor and EEPROM 0 |
| L2 | cam_vdig | Sensors and EEPROMs 2 and 3 |
| L3 | cam_vana | Sensor and EEPROM 2 |
| L4 | cam_vaf | Actuator 1 |
| L5 | cam_vio | All four sensors, four EEPROMs, OIS 0 and both actuators |
| L6 | cam_vaf | Sensor 0 and OIS 0 |
| L7 | cam_vaf | Actuator 0 |

All three OS2.0.6.0.UKBCNXM projections with entry 27 agree on those
23 references. No direct PM8008J supply appears among these eleven nodes.
The [Venus override](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/camera/venus-sm8350-camera-sensor.dtsi#L3-L6)
matters. The shared [Lahaina declarations](https://github.com/MiCode/kernel_devicetree/blob/efa5b058d77e56dda87db6e32d6741afbc70923a/qcom/lahaina-pmic-overlay.dtsi#L56-L205)
give L2I a maximum of 1152000 microvolts. All four merged L2I consumers
declare both endpoints at 1200000, equal to the merged provider maximum.
An independent fdtget 1.7.2 read of those phandles, named array positions
and maximum reproduced this in each projection. These numbers are file
observations only. Never apply them as settings.

## Two descriptions of the bus

In the [archived DSDT](console-tables.md), CAMP (QCOM1A32) depends on
PML0 (QCOM1AD3), whose status method contains a literal 0x0B return.
Its four IC14 addresses match both declared I2C pairs at controller
0xa94000. GPIO resource numbers 33 and 35 match the two stock default mux
labels numerically. This is an ordered marker check on pinned disassembly.
It cannot assign ACPI pins to specific chips or establish that Windows
sees those resources. The archive is shared with haydn.

| Instance | Chip and provider addresses | L1/2 | L3/4 | L5 | L6 and L7 |
| --- | --- | --- | --- | --- | --- |
| I | 0x08 and 0x09 | S12B | BOB | S1C | BOB |
| J | 0x0c and 0x0d | S12B | S1C | BOB | BOB |

[MiCode's provider](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/regulator/qcom_pm8008-regulator.c#L749-L807)
uses a separate chip-enable dependency. Its [u32 read](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/regulator/qcom_pm8008-regulator.c#L601-L616)
agrees with the four-byte I rail reg properties despite a
[16-bit example](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/Documentation/devicetree/bindings/regulator/qcom%2Cpm8008-regulator.txt#L123-L135).
The [upstream MFD](https://github.com/torvalds/linux/blob/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7/drivers/mfd/qcom-pm8008.c#L180-L260)
reserves an adjacent address from a single node. Its schema cannot be
substituted directly. Both cited C drivers are GPL-2.0-only. No reuse
rights are assumed for MiCode DTS, text examples or private tables.
Only original analysis and validation code are supplied.

Searches included QCOM1AD3, pm8008_en, site:lore.kernel.org pm8008
secondary address regulator v2, site:youtube.com Xiaomi Mi 11 Windows
ARM64 camera PML0 and %E5%B0%8F%E7%B1%B311%20venus%20%E7%9B%B8%E6%9C%BA%20PM8008%20%E4%BE%9B%E7%94%B5%20QCOM1AD3.
The [product specifications](https://www.mi.com/mi11/specs) do not bind
resources. No relevant video segment or mailing list result was verified.

## Replay

Use trusted Linux Python 3.12, iASL 20250404 and fdtoverlay 1.7.2.
The last command requires the pinned DSDT.aml and [stock metadata](dbi.md)
dtb.img and dtbo.img in separate private directories. Missing inputs
leave the comparison unrun.

    python3 -B -m unittest discover -s tests -p check_camera_supply.py
    PYTHONPATH=. python3 -B tests/check_camera_supply.py
    python3 -B -m validation.camera_supply ACPI_DIRECTORY STOCK_DIRECTORY

Four synthetic tests first failed to import the absent module. An initial
reversed-range mutant also changed the upper bound and errored on valid
input. Isolating the ordering comparison yielded five killed mutants and
zero survivors. The [private replay](../../validation/camera_supply.py)
checks each merged hash, then rejects the generic L2 maximum, an overlapping-range
L6 to L3 misroute, a cross-instance enable and a short reg in separate
in-memory copies. No checks of other regulator ranges, runtime selection,
electrical safety, firmware execution, ARM model, WDK build or physical
behavior are implied. Binding still needs actual installed resources,
an authorized provider ownership and sequencing contract, sensor identities
and calibration rights. All physical rows remain NOT_TESTED.
