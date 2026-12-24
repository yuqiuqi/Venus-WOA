# M0: offline evidence (2026-12-24)

Only static review of public upstream samples was performed. Nothing was executed on a device. There is no tested installable driver package.

## Reproducibility
- Project Aloha UEFI backup revision [b603f9b](https://github.com/Project-Aloha/UEFIFirmwareBackup/tree/b603f9b535325a7ec6b6562f265aa003202aec21): Venus XBL sample, 3,689,800 bytes, SHA-256 `ca4a7571fb6d62e68c4fbf7776104563f78f2bd054cca2f521e9dd7e0e2a7cda`; ELF64 AArch64, 15 program headers. Public backup comparison: 313 component paths, 201 identical Git blobs and 112 different. EFI components are not Windows kernel drivers.
- [Aloha platform b0dbf0c](https://github.com/Project-Aloha/mu_aloha_platforms/tree/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e): Venus DSDT AML 96,824 bytes, SHA-256 `e474748af8de9acbe3a58d9d472241a9bcec936e39bd777fd7349f894df56266`; valid length/checksum, QCOMM SDM8350. Same Git blob as Haydn: `e7c630f0f708d5905a49ab98d46fd7ce0f438fc0`. Board-specific semantic correctness is not established.
- Same Aloha revision: android-venus DTB 803,755 bytes, SHA-256 `b6c2841a535004b11437eff288864cd0c68b893a3cab1b2273da7df9826cdc40`, FDT v17, 4033 nodes, Venus/SM8350 model.

## Stock OS2.0.6.0.UKBCNXM
Public [firmware listing](https://xiaomirom.com/download/mi-11-venus-stable-OS2.0.6.0.UKBCNXM/#china-fastboot) links to the official Xiaomi CDN; 6,809,037,964-byte archive, HTTP range read of only the first 32 MiB. Three complete stock members were read by an allowlisted streaming extraction. Full archive hash not verified. No binary is included here.

| Member | Bytes | SHA-256 |
|---|---:|---|
| dtb.img | 4223378 | d2311178f27ef6d66a69009cb68221d7498015b27da8b0e7bb2c40d9394a53f0 |
| dtbo.img | 16777216 | 12f72124d481c8dbe520fd141901932d4828be01ec0168ed0b41e1182ea82ef9 |
| vbmeta.img | 8192 | bc68dc1d522fc4070f0e51307a8bb6dbb3b513b9a0d24147ad8988bb5d9e7520 |

Ten valid base FDTs; 37 valid overlay entries. Index 27 identifies Venus/SM8350 with 1663 nodes (Xiaomi touch, Goodix fingerprint, WCD938x, primary display; secondary marked disabled). No real board revision was obtained, so no overlay selection is authorized. Other observed device identifiers: UFS, QCA6490, KGSL/GMU, DSI, battery charger, audio codec. These are observations, not compatible Windows drivers.

## Reference INF inventory
[WOA platform 01b85b8](https://github.com/WOA-Project/windows_qcom_platforms/tree/01b85b88908fe50bf01153e108858f79ab800ae1) pins [Lahaina adcb75a](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/tree/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8). Across 159 INF files, Git blob SHA-1 was checked for each. 96/159 (60.4%) contain at least one QCOM identifier also present as text in the Aloha AML bytes; 132/145 distinct AML identifiers match. No driver load, signature, ACPI binding or physical functionality was established. [Reference license](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/LICENSE.md) restricts Surface Duo firmware to Surface Duo. Do not use or redistribute it on Venus.

Historical [Venus status](https://github.com/woa-venus/Xiaomi11-Guides/blob/master/Status.md) indicates base UFS, battery, buttons and basic USB, with slow charging and many missing capabilities. [Older installation guide](https://github.com/woa-venus/Xiaomi11-Guides/blob/master/en/3-install.md) warns about 24H2; this is historical, not current verified OS support. [Same-SoC Duo 2 status](https://github.com/WOA-Project/SurfaceDuo-Guides/blob/main/Status-SurfaceDuo2.md) is reference evidence, not Venus support. [Official Mi 11 specifications](https://www.mi.com/global/product/mi-11/specs/) establish the original capability targets.

## Feasibility scoring
90: direct historical Venus result; 75: same-SoC strong reference or plausible clear candidate; 55: plausible reference with substantial board work; 30: key dependencies, licensing or hardware integration unknown; 15: major platform or proprietary blocker. Scores are expert feasibility categories, not measured probabilities or implemented percentages. Counts: 5/15/21/22/5 respectively; total 68. All target 100%, physical-device acceptance 0/68 (not tested, not a finding that all fail).
