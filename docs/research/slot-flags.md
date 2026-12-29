# A04 and A12 | Two active flags can give different answers

A synthetic boot_a attribute byte of 0x05 and boot_b byte of 0x07 both have the active bit set. With successful lookups, the public QTI first-active scan sees A first. A separate Qualcomm-derived ABL scan starting with an empty result gives B the higher priority (3 versus 1). These are intermediate scan outcomes. No actual boot or recovery path follows from them.

The [offline comparison](../../validation/catalog/flags/flags.go) keeps the two bytes separate and exposes this conflict. The available Venus [group 4 template](template-inventory.md) has both [boot labels](slot-projection.md) but lacks a primary copy here. There is no matching Windows response. No installed Venus attributes or bootloader implementation were established.

## What the references say

- [Community Venus and SM8350 context](misc-projection.md) motivates examining the QTI HAL. The [library dependency](https://github.com/sonyxperiadev/vendor-qcom-opensource-bootctrl/blob/c423b932f817e4657375b609321322c8d960279c/1.1/libboot_control_qti/Android.bp#L1-L26) names librecovery_updater. A [public module of that name](https://github.com/sonyxperiadev/vendor-qcom-opensource-recovery-ext/blob/49a626713c6e28dc2812b1fdb8066bc1b901b5f9/oem-recovery/Android.bp#L25-L52) exports [attribute definitions](https://github.com/sonyxperiadev/vendor-qcom-opensource-recovery-ext/blob/49a626713c6e28dc2812b1fdb8066bc1b901b5f9/oem-recovery/gpt-utils.h#L61-L80). These separate pins are a conditional comparison. Their presence in a common build is unverified.
- [Primary entry lookup](https://github.com/sonyxperiadev/vendor-qcom-opensource-bootctrl/blob/c423b932f817e4657375b609321322c8d960279c/1.1/libboot_control_qti/libboot_control_qti.cpp#L89-L129) examines byte 54 (attribute offset 48 plus 6). [Bootable and successful queries](https://github.com/sonyxperiadev/vendor-qcom-opensource-bootctrl/blob/c423b932f817e4657375b609321322c8d960279c/1.1/libboot_control_qti/libboot_control_qti.cpp#L664-L700) test absence of bit 55 and presence of bit 54 respectively. [The active scan](https://github.com/sonyxperiadev/vendor-qcom-opensource-bootctrl/blob/c423b932f817e4657375b609321322c8d960279c/1.1/libboot_control_qti/libboot_control_qti.cpp#L729-L751) checks bit 50, starts at zero and stops at the first hit. No hits can still yield zero if the slot sanity check passes. [AOSP's different backend](https://github.com/aosp-mirror-neo/platform_hardware_interfaces/blob/40e9f1537e308ed49e3b561ce333e3f2bb64f31e/boot/1.1/default/boot_control/libboot_control.cpp#L332-L353) uses tries remaining and a success field.
- The [lookup](https://github.com/sonyxperiadev/vendor-qcom-opensource-recovery-ext/blob/49a626713c6e28dc2812b1fdb8066bc1b901b5f9/oem-recovery/gpt-utils.cpp#L188-L212) also accepts the [literal suffix bak](https://github.com/sonyxperiadev/vendor-qcom-opensource-recovery-ext/blob/49a626713c6e28dc2812b1fdb8066bc1b901b5f9/oem-recovery/gpt-utils.cpp#L70). [Disk setup](https://github.com/sonyxperiadev/vendor-qcom-opensource-recovery-ext/blob/49a626713c6e28dc2812b1fdb8066bc1b901b5f9/oem-recovery/gpt-utils.cpp#L1378-L1434) requests read/write access. Do not invoke it.
- [Reference ABL masks](https://github.com/SHIFTPHONES/android_bootable_bootloader_edk2/blob/7d391d8b1059ed48259728cab004ca6f16ee3de2/QcomModulePkg/Include/Library/PartitionTableUpdate.h#L101-L119) place priority in bits 48–49. [Its scan](https://github.com/SHIFTPHONES/android_bootable_bootloader_edk2/blob/7d391d8b1059ed48259728cab004ca6f16ee3de2/QcomModulePkg/Library/BootLib/PartitionTableUpdate.c#L1287-L1362) tracks a strict maximum starting at zero and can initialize attributes in another branch. [Retry accounting](https://github.com/SHIFTPHONES/android_bootable_bootloader_edk2/blob/7d391d8b1059ed48259728cab004ca6f16ee3de2/QcomModulePkg/Library/BootLib/PartitionTableUpdate.c#L1657-L1688) can persist changes before [GUID and UFS selector validation](https://github.com/SHIFTPHONES/android_bootable_bootloader_edk2/blob/7d391d8b1059ed48259728cab004ca6f16ee3de2/QcomModulePkg/Library/BootLib/PartitionTableUpdate.c#L1562-L1618). A failed attempt cannot be assumed write-free.

Linux Foundation BSD-3-Clause C/C++ and header references, Apache-2.0 AOSP. Build descriptions used only for module names and dependencies. Original arithmetic and fixtures only. Related code may share ancestry. No binary reuse or independent board confirmation.

## Strict local profile

Require independently verified common generation, identity, complete observations and actual source positions as in [CompareLayout](layout-pair.md). No ticket can authenticate itself. Require Agreement, including both detached GPT copies and exact Windows layout rows, before reading the [Windows GPT attributes](https://learn.microsoft.com/windows/win32/api/winioctl/ns-winioctl-partition_information_gpt). Within each 144-byte row the 64-bit field starts at 64, so the corresponding little-endian byte is 70. These [type-specific bits](https://uefi.org/specs/UEFI/2.11/05_GUID_Partition_Table_Format.html) only support a hypothetical QTI interpretation. The caller must independently establish type semantics, unique device-wide routing and the two-slot profile. Labels alone cannot establish them.

Require both exact names on that unit. Reject boot_abak and boot_bbak even alongside valid entries. Reject unused-entry residue. On rejection the entire result is zero. Only inspect A and B when Compared is true. Retain successful and unbootable flags even together. PriorityConflict identifies both active with B strictly higher. False includes neither active, ties and zero priorities. It cannot prove agreement. No API selects a slot, determines actual bootability or establishes current slot, UFS boot selector, rollback, snapshot state or recovery readiness.

## Replay

From the root in the [isolated catalog environment](template-inventory.md) with Go 1.27.5, Python 3.12.16, QEMU user mode 10.0.13 and LLVM 19.1.7.

```sh
set -eu
grep -E '^[a-f0-9]{64}  validation/catalog/' docs/research/slot-flags.md | sha256sum -c -
python3 -B -m validation.catalog.bootflags
```

[Tests](../../validation/catalog/flags/flags_test.go) use detached synthetic fragments. An arithmetic oracle varies all 256 byte values on both sides with equal and complementary pairs. Independent first-hit and running-maximum scans cover all 64 active and priority combinations. Tests permute all three Windows rows and reject alias, missing-name, stale, failed, corrupted and incomplete observations. The new flags package reached 100% Go statement coverage. All 17 disposable mutants produced expected assertion failures on both Linux x64 and QEMU ARM64. Zero survived. Restored hashes matched. Windows ARM64 test PE cross-build only. Private stock replay and native Windows execution NOT_RUN. Physical acceptance NOT_TESTED.

```text
7ad6cd928d14d4d376f4baeb10e1579c9b565e03e6700634bea075f1c67688d3  validation/catalog/flags/flags.go
26a49b5bf3d330ac08b69a6c963dfe4e3d4226606a65e08886220edca1428956  validation/catalog/flags/flags_test.go
1fc75b82d70a0b16967b0c6ec75002a2f1f5ead0ac917b2805215f42c814c309  validation/catalog/bootflags.py
80baef57051b9c7bfd856bbb321c1f7c7ea15dcdb3d2c01d0846e1738e1efe94  Linux amd64
9bc431c3fad3b8ebac5c9f0ed377f80bc6715e71849332f0dab4028133d24829  Linux arm64
791939dd3b330b3d53ca338f1eab48fad80349a44cdfbb69126c83c65996ffe2  Windows arm64
```
