# U01–U03 | Parent extension and competing function models

**Two reference packages claim the same primary function child and declare the same feature component of rank.** Picking the first match, the newest version or the package with “Filter” in its name would discard evidence. The separate role extension matches a compatible ID shared by both reference parents. Its model cannot distinguish the ports.

## Reference namespace

The [checker](../../platform_checks/urs.py) reuses the [role](usb-roles.md) and [child interrupt](usb-irq.md) checks against the pinned Aloha Venus DSDT. Both parents list PNP0CA1 and QCOMFFE1 in that order in _CID. The primary _HID is QCOM1A8B and the secondary is QCOM1A8C. USB and UFN have _ADR zero and one respectively. The following are conditional text matches using the [Microsoft dual-role scheme](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/usbcon/usb-dual-role-driver-stack-architecture.md#L199-L237), Git blob 216f5c6f3d5a1be33d305221ba8f9fe72e971fb7.

| Reference parent | _STA return | Compatible extension | HOST model | FUNCTION models |
| --- | ---: | --- | --- | --- |
| URS0 | 15 | qcursext | QcXhciFilter8350 | qcusbfn8350 and QcUsbFnSsFilter8350 |
| URS1 | 0 | qcursext | QcXhciFilter8350 | QcUsbFnSsFilter8350 |

The zero status leaves the secondary device disabled. Its strings are shown for comparison only. The primary extension projection uses `ACPI\QCOMFFE1`. The child projections instead use `URS\QCOM1A8B&HOST` and `URS\QCOM1A8B&FUNCTION`. See [ACPI IDs](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/bringup/device-management-namespace-objects.md#L15-L26) and [extension matching](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/using-an-extension-inf-file.md#L44-L54). No base URS package is established by an extension match. The shared Venus/Haydn DSDT cannot establish the installed namespace.

## Why the function model stays unresolved

Both primary function install sections contain the hexadecimal byte 80. Under Microsoft's [feature calculation](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/feature-score--windows-vista-and-later-.md) it contributes 0x00800000 to each candidate. [Total rank](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/how-windows-ranks-driver-packages.md) also depends on signature and identifier scores. The Microsoft documentation is [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE). The audit predicts neither total rank nor a winning package.

Manual inspection distinguishes two paths. The controller package names its own service and a lower filter. The filter package references the inbox UfxSynopsys installation and service sections and adds a filter service. The host package refers to the inbox USBXHCI installation and service sections. The extension contains a role setting. Its presence does not prove a default role, a working data link or charging. No settings are applied. The executable checks selected model tables and primary function feature bytes. It does not interpret service or registry semantics.

All four text inputs are from the following pinned Lahaina revision. See the [third-party restrictions](../../THIRD_PARTY.md). No driver package, binary, INF text or vendor firmware is redistributed.

| Input | Git blob | Selected lines |
| --- | --- | --- |
| [qcusbfn8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBFn/SuperSpeedController/qcusbfn8350.inf) | 63b8eb3d129c78a004169667b5da9d366cbd2cdf | 33–76 |
| [QcUsbFnSsFilter8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBFn/SuperSpeedFilter/QcUsbFnSsFilter8350.inf) | b6f9624cca5818ee9eeaf8610cfe543b77355469 | 36–88 |
| [QcXhciFilter8350.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBHost/QcXhciFilter8350.inf) | 8de76fa032054200c9d226e8143b2a03eb4deacf | 36–93 |
| [qcursext.inf](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Extensions/USB/DualRoleExtension/qcursext.inf) | 059a14f5a972a8a0fab1bb3954a914b72c058853 | 1–24 |

Require authorized installed parent and child IDs, actual role and translated resources, signed applicable packages including inbox dependencies, filter availability and selection evidence for a specific Windows ARM64 build. The [historical USB summary conflicts with detailed results](display-crosscheck.md#evidence-outside-the-arithmetic). The [Venus high-speed ceiling and unresolved DMA and coherency](usb-roles.md) still apply. No USB transfer, host peripheral, UCSI or charging acceptance follows.

## Reproduce

On trusted Linux x64 with Python 3.12.16, the first command uses synthetic data only. The second uses iASL 20250404, the [private Venus samples](ufs-storage.md) directory containing venus-dsdt.aml and a separate private text folder. For each authorized input above use its exact basename plus `.txt` in UTF-8 with BOM, preserving original line endings. The checker reconstructs the UTF-16LE bytes in memory to verify the pinned Git identity. Use only the specified inputs. The readers assume these fixed disassembly and simple INF layouts. They do not implement general AML, INF or platform selection rules.

```sh
set -eu
python3 -B -m unittest platform_checks.check_urs > tests.log
python3 -B -m platform_checks.urs "$SAMPLES" "$TEXT" > private.log
sha256sum platform_checks/urs.py platform_checks/check_urs.py tests.log private.log
```

The [tests](../../platform_checks/check_urs.py) first failed to import the missing module. Five final tests cover all 16 synthetic match subsets, all 256 feature bytes, malformed scores, duplicate sections, architecture drift and nested addresses. All 13 disposable mutants failed at named assertions, followed by restored originals. Review caught source hashes from before the feature checks. A fresh replay verified both corrected source hashes and both log hashes. The private replay rejected four changed blob identities and four changed build decorations. This host-only comparison performs no target execution, PnP queries or device access.

| Subject | SHA-256 |
| --- | --- |
| urs.py | 8607a5c977174b5693e1c81f8d93ac1ea030e212f4021d620ec201eb1d147973 |
| check_urs.py | f10f64a086299ec453dfdcd54f8fb2cb7b9b5ec3029621ee5dcaed038a27b2ed |
| tests.log | a48149535c05d57b1a12f8c764c5eb2d4aeddf1b5001abe21cfb8680a015539f |
| private.log | 20772b8237c95b419c9f0836e6d1e1c0819a24cd53b38bb462c76ca8bf5e7dda |
