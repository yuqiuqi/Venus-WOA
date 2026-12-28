# P06 and P07 | Thermal zone identity and PM01 resources

**Only four of 32 thermal zone bodies contain _CRS in the reference
disassembly.** Those four describe edge-triggered GPIO interrupts.
A driver still needs an independent source of temperature readings.
The [table](ufs-storage.md) is shared with Haydn. The installed namespace,
sensor channels and calibrated physical locations remain unknown.

## Resource comparison

Each of the four zones declares UID zero and dependencies on PEP0 and
PMIC. All four GpioInt descriptors name PM01 with active-high polarity,
pull-up and zero debounce. PM01 itself declares QCOM1A2D, UID one,
a PMIC dependency and a shared level interrupt numbered 0x201.
These are separate numbering domains. Do not use a pin as a GIC ID or
infer a physical PMIC line from its numeric value.

| Zone | Hardware ID | PM01 pin | Sharing | DSDT file offset |
| --- | --- | ---: | --- | --- |
| TZ15 | QCOM1AC8 | 192 | Exclusive | 0x16069 |
| TZ16 | QCOM1AC9 | 256 | Shared | 0x162BA |
| TZ17 | QCOM1ACA | 320 | Shared | 0x164C8 |
| TZ18 | QCOM1ACB | 384 | Shared | 0x166D6 |

[Original synthetic ASL](../../validation/thermgpio/pins.asl) compiled
with ACPICA 20250404 reproduces the four individual descriptor byte
sequences at those offsets. Only the private replay disassembles the
pinned reference and checks those spans. It also pins the normalized
four zone bodies and PM01. No AML execution is required.

The [C comparison](../../validation/thermgpio/pins.c) takes an exact
eight-byte case-sensitive HID without terminator, a 32-bit UID and one
already separated 35-byte descriptor without an end tag. Require trusted
association and stable readable spans. It checks the fixed profile
including offsets, both pin bytes, flags and terminated controller path.
It returns the matching pin or -1. No translation, interrupt setup,
temperature measurement or policy operation follows.

## Provider evidence

The disassembly has 29 distinct thermal HIDs. QCOM1A58 and QCOM1A59
each occur twice with different UIDs. [QCOM1A64](thermal-targets.md)
occurs twice with UID zero. The private check counts literal ARM64
model references in three pinned Lahaina INF files at revision
adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8, build floor 16299.

* The [PEP file](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/PowerManagement/qcpep.wp8350.inf)
  has 28 zone matches counting repeated IDs. Its model labels group
  14 as TSENS, eight as ADC, four as PMIC, one as BCL and one as MMRM.
  The four PMIC entries are the four zones above.
* The [modem file](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/Cellular/ThermalMDM/qcthermalmdm.inf)
  supplies the remaining four matches, TZ51 and TZ35 through TZ37.
* The [GPIO file](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/PMIC/GPIO/qcpmicgpio8350.inf)
  contains a PMIO_Inst model for PM01's hardware ID.

[Microsoft's ACPI guidance](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/acpi-defined-devices.md#L51-L75)
describes firmware temperature reporting via _TMP or a sensor driver
with _HID and _CRS. The normalized reference disassembly contains no
_TMP. This leaves the actual provider unresolved even on the four
resource-bearing zones. A text match cannot establish driver ranking,
live [temperature waits](wait.md) or working thermal protection. Other
tables and runtime behavior are outside the comparison. Microsoft
documentation is paraphrased under [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE).
No redistribution rights assumed for reference firmware or vendor
packages. See [rights policy](../../THIRD_PARTY.md).

## Reproduce

```sh
python3 -B -m validation.thermgpio.replay
python3 -B -m validation.thermgpio.replay --private SAMPLES PEP_INF MODEM_INF GPIO_INF
```

Use the UFS sample directory and the three exact UTF-16 files above.
The [replay](../../validation/thermgpio/replay.py) pins their Git blob
IDs. The initial standalone compile lacked generated vectors.inc.
A one-byte pin mutant failed in the byte sweep before the anticipated
length loop on the second zone. A retained case now changes 192 to
448 by setting the high byte and requires rejection at that specific
check. Both numbers have low byte 0xC0.

Each target checks 35,840 descriptor byte trials, 4,096 ASCII HID byte
trials, 152 lengths, 16 pairings and eight direct cases including the
reproducer. Python 3.12.16, Linux x64 GCC 14.2.0 with undefined behavior,
strict bounds and object-size checks, LLVM 19.1.7 and QEMU AArch64 user
10.0.13. Both caught all 12 mutants and passed again after restoration.
The freestanding ARM64 COFF object has no undefined symbols. No WDK
link, Windows execution or physical test.

SHA-256 in this environment

```text
23f754824eb8a6e3c3687e49b4eb565273aa6dec703ccadb1d7f3785a84e961e  stdout.public
47c98cb9a39c723f4663e46d42f97eccd9816eb4aafbce9f40c05192ab40416a  stdout.private
0b422a86d13c84358041b2c880386849ca60bcfd02905360ef077026ba0f8452  pins.asl
84dd2f442dd12df7e84ac881613061c13874fc4b4511f48e87e5ee5fccdb953d  pins.c
d6e2a37c5f98b4f16989fd70e97d241a9e9557d0402bb8b6bda28464d32508a5  replay.py
e5a4e62401a9ef70150db9edea835f244e949e8713277dbe70ac88f9bb486143  test_pins.c
e7a83da35cd2008e704985cfbacc9d6d9ce40a152079688534e14cb816678839  pins.aml
d2fc3933b8b9deaa064fd19749093e156b08ff07bfc171fa8da9ae9c49c1431e  vectors.inc
087553a32d2c8ec090a03a31c3cbdd15abf4dcbb25f713c384aed1498e66081e  ARM64 ELF
0a902e89b574948f5c28409430c4997c093c970f77468d2d4a7db3873dd8a013  ARM64 COFF
```
