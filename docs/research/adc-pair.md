# P06 | ADC1 vendor serial descriptors

**The pinned ACPICA resource validator would reject bus type 0xC1.** This prevents using that check as a positive oracle for these vendor descriptors. It tells us nothing about Windows acceptance. The [detached C helper](../../platform_checks/adc/adc.c) checks only the observed pair shape and values. It cannot read a temperature or establish a safe charging limit.

## How the two declarations compare

In the [shared reference DSDT](ufs-storage.md), ADC1 declares QCOM1A11 and depends on SPMI and PMIC. Its resource method appends the same ten-byte terminated SPMI path to each of VUSR and VBTM, then concatenates those results in that order before the GPIO template. Only the first 44 bytes of this reconstruction are in scope. The two PM01 wake descriptors, pins 32 and 40, are outside the helper. No translation from these pins to SPMI interrupt cells is assumed.

Each 22-byte record contains a three-byte large header, nine fixed body bytes, zero type-data bytes and the source path. The little-endian type-specific field occupies bytes 7 and 8 relative to each record. In the [four trees](tm7.md), the two PMK8350 nodes have reg values numerically equal to those fields.

| Buffer | Type-specific field | DT node | Raw interrupt cells | Interrupt name |
| --- | --- | --- | --- | --- |
| VUSR | 0x3100 | vadc@3100 | 0, 0x31, 0, 1 | eoc-int-en-set |
| VBTM | 0x3400 | adc_tm@3400 | 0, 0x34, 0, 1 | threshold |

The match does not define the vendor field semantics. The [thermal zones](thermal-zones.md) reference ADC1 in dependencies, which does not assign either descriptor to a physical thermistor. Require the installed resource list, vendor type definition, PM01 translation, board-specific resource data and channel calibration before proposing a binding.

## Provenance

- Linux ACPICA [packed common fields and vendor range](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/acpi/acpica/amlresrc.h#L312-L331), blob 54d6e51e0b9a98d3cf1050241adc367c6efa8c5a, and [resource validation](https://github.com/torvalds/linux/blob/7d0a66e4bb9081d75c82ec4957c50034cb0ea449/drivers/acpi/acpica/utresrc.c#L362-L376), blob e1cc3d3487508ccc82dec447b58aa0631a24d736. Both carry BSD-3-Clause OR GPL-2.0. The upper bound of four applies on the serial-bus validation path. This is a source comparison only.
- The [ARM64 reference INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/SOC/VoltageCurrentMonitoring/qcadc8350.inf#L26-L58), blob 4e22b564bf4517dff859a01617d114004e251cda, lists QCOM1A11 and a DIRID 13 dependency on ADC1.bin. Only authorized text was inspected. The resource binary was neither retrieved nor examined. Keep all [third-party](../../THIRD_PARTY.md) inputs private.

## Reproduction

Use the [Linux setup](aggregate.md) from the repository root. The private command needs the pinned venus-dsdt.aml and venus-android.dtb under SAMPLES, m0.dtb through m2.dtb in MERGED and the three named source files under INPUTS. It verifies raw digests before use. Only the reference disassembly is read. No firmware method runs.

```
python3 -B -m platform_checks.adc.replay
python3 -B -m platform_checks.adc.audit SAMPLES MERGED INPUTS
```

The caller supplies a readable span. Zero means exact pair equality and −1 means null, wrong length or mismatch. The synthetic matrix compiled alone before the missing helper stopped the first build. A separate field constructor tests all 256 replacements at each byte position, lengths 0–45, null, SIZE_MAX and all four order and duplication combinations. GCC 14.2.0 on x64 with undefined behavior, strict bounds and object-size instrumentation and Clang 19.1.7 under QEMU AArch64 user mode 10.0.13 each rejected 15 of 15 disposable mutants and passed the restored original. Private replay rejects one low-bit flip per byte and three truncated inputs. Two runs produced identical outputs.

| Item | SHA-256 |
| --- | --- |
| adc.c | aba3b6019270a5a1543ebc1139f7bda59d16799d10bc21a87b3766fafb45ae78 |
| Linux AArch64 test ELF | c77229347dd83d05611cb20eb56ba35f409533106fa8e70e2235dbd14ef451b7 |
| Freestanding ARM64 COFF | 8135a39d96f379f59f44479d6bf45e9baf17bd15fb3d1e7f3ed3aa317e79dfc5 |
| Public stdout | ec39cd8b7754814741dcf2c3f6072f057ff8df6572b445fd2059cc3ac207ccf4 |
| Private stdout | 56593245f15afeba726f98e6d8ccf46e233d59577575b1859c4b02192c6832bb |

The Windows-target object has a single external definition, venus_adc_pair, and no undefined symbols. No WDK link, driver load, native Windows test, physical measurement or protection test was performed.
