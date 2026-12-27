# V06 | Which GPU0 revisions can reach the display models?

**Even with the updater mask effective, four revision rows lead to three different base configuration filenames.** The arithmetic cannot pick a file. Both display tables also have a generic model. Never substitute an MTP panel configuration for Venus based on these identifiers.

## Conditional projection

The [GPU0 method and updater](hrv.md) constrain the output to 0000–00FF or 1800–18FF in hexadecimal. With SJTG confined to 20 bits, bits 7–4 of the result vanish, leaving 0000–000F or 1800–180F. The [Microsoft identifier example](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/device-management-namespace-objects.md#L15-L26) supplies the REV pattern. We assume a four-digit hexadecimal projection for comparison. The shared reference DSDT declares QCOM1A36 and aliases PSUB, initially MTP08350. No installed ID list was captured.

| Display INF and AcpiBaseFile stem before .bin | Possible with mask | Possible only outside masked range | Outside method range |
| --- | --- | --- | --- |
| qcdx8350, qcdxkmbase8350 | 1800, 1807 | 1810, 1818, 1823 | — |
| qcdx8350, qcdxkmbase8350_54 | 1804 | 1825 | — |
| qcdx8350, qcdxkmbase8350_71 | 1805 | 1819, 1827 | — |
| qcdx_ffu8350, qcdxkmbase8350 | — | — | 0912, 0913, 0D13, 0D15 |

All four masked candidates require family 0x69 in this method. The raw initializers yield 00FF, absent from both revision lists. Each generic VEN_QCOM&DEV_1A36 model points to its unsuffixed file. Both display tables specify FeatureScore D1 in the checked install sections. The extension adds SUBSYS_MTP08350 to that identifier and references qcdxkmext8350_mtp.bin and a panel override section. All three texts declare ARM64 build floor 16299 and DriverVer 11/23/2021, 29.0.3360.7700. These observations establish neither ranking nor interchangeability. File contents, signatures, installed firmware updates, actual subsystem and [silicon patch](revision.md) remain unresolved.

## Private inputs and reproduction

Read only the following authorized INF texts under [this reference commit](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/tree/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8). Keep third-party inputs private per [provenance](../../THIRD_PARTY.md). The [audit](../../platform_checks/gpu_models/audit.py) checks SHA-256 before decoding the original UTF-16 bytes. No vendor code, files or panel settings are included.

| Path and relevant lines | Git blob |
| --- | --- |
| Drivers/Graphics/DXKM/qcdx8350.inf 109–139, 288–318 | be2a654cf7cfda0ee4648274b2541eceea733dc6 |
| Drivers/Graphics/DXKM/qcdx_ffu8350.inf 52–64, 159–163 | 33e73d2dc2ca4b85344c3f4c5ddc57a613371430 |
| Extensions/Graphics/DXKM/MTP/qcdxext_mtp8350.inf 38–59 | 32a500c73c496a261c9e386a960b951461c51098 |

Run from the repository root with trusted inputs in separate directories. Use the [revision replay](hrv.md) environment and its SAMPLES and SOURCE directories. Place the three named INF files directly in INPUTS.

```
python3 -B -m unittest platform_checks.gpu_models.check_audit
python3 -B -m platform_checks.gpu_models.audit SAMPLES SOURCE INPUTS
```

The initial synthetic run failed at import before implementation. Five host tests now pass. Independent explicit ranges check every output, with malformed suffixes, duplicate or missing generic rows and partition boundaries. Eight disposable mutants covering enumeration, parsing and set operations failed the designated tests, with zero survivors and clean restoration. Private replay repeats the revision source checks and rejects three normalized DSDT changes, three truncated files and eleven INF alterations. It checks selected section links and DIRID 13 copy membership using the [restricted sensor reader](sensor-models.md). This parser only targets these pinned bytes.

Linux x64 SHA-256 for audit.py is 946e88dc5a4442f2beb643bf1f9bf8146c0b0386a98334cac0adc0b7751c2147 and private stdout is c2a145edb783eae4f89215946050b2717b537e10ee6b92946eadf6e92589629c. This new comparison is host Python only. The separate revision replay covers synthetic AML and AArch64 arithmetic. A binding requires an authorized installed table and Windows ID and selection records for the same build, plus a licensed, signed, board-appropriate package and verified display dependencies. WDK, Windows runtime and physical gates remain unchanged.
