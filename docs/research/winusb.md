# U01 | What would a host see?

A phone-side USB controller match cannot establish what a Windows host would enumerate. The passive [profile check](../../platform_checks/winusb/winusb.c) compares a detached synthetic descriptor against an independently specified set of function starts. No Venus descriptor capture is available.

## Phone-side gap

The [two competing function models](urs-models.md) have different service dependencies. Manual inspection of the pinned qcusbfn8350.inf shows an associated controller service and a LowerFilters reference to QcUsbFnSsFilter. That INF has no AddService for the filter. QcUsbFnSsFilter8350.inf declares the corresponding service (case-insensitive comparison) alongside the inbox path. A competing model in the source tree does not prove joint provisioning. Check the selected stack and filter service availability independently. See Microsoft's [service](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/inf-addservice-directive.md#L42-L45) and [filter](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/install/installing-a-filter-driver.md#L20-L29) documentation.

Two more reference text files contain neither MTP nor WINUSB as a case-insensitive literal. This narrow search cannot exclude other compositions, indirect settings or other packages. These are restricted references only under the [third-party rules](../../THIRD_PARTY.md).

* [Defaults](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Settings/USBFn/Interfaces/qcusbfndefaults8350.inf) Git blob fc6efc64ea0bde3f1f0a820fc58e84edc6e52e8f
* [Serial composite](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/Drivers/USBFn/Interfaces/ufnserialcomposite.inf) Git blob c1e76df7f1752309edd39e99a6fd4c1815f2b12b

## Host-side contract

Microsoft's [WinUSB device guidance](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/usbcon/automatic-installation-of-winusb.md#L101-L113) (e524563e2e633b2d67aac7a1ed9aef4ca9078cba, [CC BY 4.0](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/LICENSE)) describes WINUSB in each function section for this profile and separately describes interface GUID registration.

The Xiaomi kernel's generic [section builder](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/gadget/composite.c#L1515-L1572) and [header builder](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/gadget/composite.c#L1941-L1970) (bb47d39aa0ff216467a21b7c27739004f16b9984, GPL-2.0-or-later) supply layout evidence only. The builder counts entries with IDs but also has an empty-entry emission path. Neither a complete transfer nor a particular composition follows from that source.

Our original local OS 1.0 profile requires a complete readable span of 16 + 24 × count bytes. Little-endian length, version 0x0100, index 4, one count byte and seven zeros precede the records. Each start number is followed by byte 1, WINUSB padded to eight bytes with zeros, eight zero sub-ID bytes and six zeros. Require strictly increasing starts within 0–7 and exact equality with the caller's nonempty bitmap. The eight-start limit, strict ordering and empty sub-ID are local restrictions. One means exact match. Zero includes unsupported profiles as well as malformed data. Do not derive the expected bitmap from the bytes under test.

## Repeatable synthetic test

Run `python3 -B -m platform_checks.winusb.replay` from the root. The initial test stopped at the absent helper. The [Python generator](../../platform_checks/winusb/replay.py) packs canonical bytes independently of the C field checks. The [matrix](../../platform_checks/winusb/matrix.c) checks 255 positive sets, 510 changed expectations, 208 truncated lengths, 1,664 single-bit changes 24 out-of-range starts paired with their own bits and eight directed cases plus null and SIZE_MAX guards. All 2,669 rows matched on Linux x64 GCC 14.2.0 with undefined, bounds-strict and object-size sanitizers and Linux AArch64 Clang 19.1.7 under QEMU user 10.0.13. Review exposed a surviving mutant on x64. Allowing equal consecutive starts still rejected [0, 0] because its expected bitmap was 3. Replacing that expectation with 1 isolates the ordering check. The next review found a second survivor on x64. Allowing start 8 only becomes visible with its own expected bit 256. We added that pair and extended it through bit 31. All 14 disposable comparison and boundary mutants failed on both. Restoration reproduced the ELF. The freestanding Clang ARM64 Windows-target object has one external definition and no undefined symbols.

| Input or output | SHA-256 |
| --- | --- |
| winusb.c | 6fda0121636cbe0d048eac9c7a1fc3db82b4042d55c2cbc0ceea726c1507b711 |
| matrix.c | c9339451c61006a220796d160b94eb0471c97fdfc672a2a75176c77aa210bf4d |
| replay.py | 941817182cae362a53719cc6c86e359c9a2f6fc0e2a846396d3a66d2fc9820b2 |
| Generated oracle | 8ead09ecf26ef979b59016823e063533feeb348a7cc71663075f2c9e24b909bd |
| Linux ARM64 ELF | abf17647f8bb05250b130c7554077aea7172bb88d4bfe69685ed7c4178b97085 |
| ARM64 COFF | e5cdd2aff08d0cad7c3f1eea7a7118b03e745e29ca868e16dec869c1c40c0ff6 |

U01 stays in conflict. Still missing are authorized Venus composition and configuration evidence, role and DMA resolution, signed stack selection, OS string and property evidence, actual host binding and transfer results. No MTP validation, WDK link, Windows execution, SM8350 model, USB access or physical acceptance.
