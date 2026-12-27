# S01–S06 and V05 | SEN2 base and extension identifiers

**The reference sensor extension has a conditional model match missed by the literal-ID inventory.** Its model uses a subsystem-qualified identifier. The [original inventory](../reference-inf-audit.csv) records no literal match for qcSensorsConfig8350.inf. Preserve that historical result and distinguish the two comparisons.

## Reconstructing the reference IDs

The [pinned reference DSDT](sensor-interrupts.md) has SEN2 with primary ID QCOM1A93, compatible ID QCOM1A67 and an alias from PSUB to _SUB. The initial PSUB value is MTP08350. The [firmware analysis](thermal-zones.md) leaves the installed value unresolved. The reference is shared with Haydn.

| Reference text | Candidate under those defaults | ARM64 10.0 build floor |
| --- | --- | ---: |
| Sensor base | `ACPI\QCOM1A67` via compatible ID | 17134 |
| Sensor extension Node1 | `ACPI\VEN_QCOM&DEV_1A93&SUBSYS_MTP08350` via hardware ID and subsystem | 16299 |

Microsoft documents the [ACPI identifier forms](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/device-management-namespace-objects.md#L15-L26), [extension selection](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/using-an-extension-inf-file.md) and [build decoration](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/inf-manufacturer-section.md). Extension and base can specify different IDs. The [host tool](../../platform_checks/sensor/audit.py) projects only these reference strings for static analysis. Never parse ID strings inside a driver.

Both simple build filters include 22000, 22621, 22631 and 26100. At 16299 only the extension floor is met. This cannot establish a working base, actual driver ranking or Windows 11 24H2 compatibility. The SEN2 dependency chain includes IPC0, SCSS and ARPC. The [interrupt discrepancy](sensor-interrupts.md) remains open.

## Package dependencies

- [Base INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/Sensors/SSC/qcSensors.inf#L33-L86), Git blob `4c535458a393c9038c11f98d7eabc9e70ddd8d6c`, version 1.0.4035.6900. The WDF section names UMDF 2.33.0, SensorsCx0102 and direct hardware access. No such access is granted here. Of 14 distinct active registration labels the audit requires accel, gyro, mag, ambient_light, proximity, rotv and hinge_angle. Commented examples are excluded. A label is no proof of hardware, service availability, placement, orientation, calibration or grip sensing.
- [Extension INF](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Extensions/Sensors/MTP/qcSensorsConfig8350.inf#L85-L207), Git blob `19772b1a0c8c94bd95918f49ce64cdb84f2dc96c`, version 1.0.3933.9300. Its 36 model entries include the Node1 candidate. The Node1 and Node2 sections assign distinct HW_ID and RIGID_BODY tags, zero and one respectively. Node1 references four copy groups containing one library, 35 configuration files, six platform entries and one path entry. These include libsdsprpc.dll and sns_device_orient.json. The tag values and files cannot identify the Venus sensor axes. Do not transfer reference settings.
- The base declares a WUDFRd service binary under [DIRID 13](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/develop/run-from-driver-store.md). Its selected copy group and source list contain only qcSensors.dll. WUDFRd.sys is absent from both the base inventory and the 43 selected extension entries. The [GPS example](gps.md) has different reflector directives. This discrepancy needs a supported Windows package-resolution check. It proves neither successful service resolution nor installation failure.

Documentation uses [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE). Follow the [third-party policy](../../THIRD_PARTY.md). Only original host checks, factual references and synthetic fixtures are included. No source INF, hardware configuration, calibration or vendor binary is distributed.

## Reproduce

Use the [trusted environment](sensor-interrupts.md) with iASL 20250404. The first command uses no vendor inputs. For the second command SAMPLES holds the pinned venus-dsdt.aml and INPUTS holds the two authorized, byte-identical UTF-16LE INF files with BOM under their original filenames.

```sh
python3 -B -m unittest platform_checks.sensor.check_audit
python3 -B -m platform_checks.sensor.audit "$SAMPLES" "$INPUTS"
```

The initial unit run lacked the audit module. Five tests now cover synthetic IDs, duplicate models, inventories, build boundaries and nine disposable code mutations. Each mutation had to fail its named test without an exception in the harness. The private replay rejects four disassembly alterations, two truncated files and twelve altered INF text observations (seven base and five extension). Matching whole-file hashes are required before the narrow parser is used. The parser deliberately supports only these files. The report is a host-side text comparison with no Windows APIs, ARM execution or hardware operations.

| Evidence | SHA-256 |
| --- | --- |
| Public mutation stdout | `78bf74f9159d5d382099fd06ab4231b334aa7b7f1fac10b6aecab58ac4184719` |
| Private stdout | `91e9f228d4ed980870bbfa5ab72c854ccb2c4171936d0fb096615e31309e4984` |
| Base input | `cc77cfd51269180d4dcf8a6cf3c0bf086de5c6758d983ccb3ca6b2e461f68374` |
| Extension input | `9deba6fe329e603f49d2b73e0064c7da6bcb74a5e7fd09916c635089f629d493` |

Actual enumeration, licensed signed package selection, SLPI service inventory, board transforms, sensor timestamps and Windows runtime tests remain required.
